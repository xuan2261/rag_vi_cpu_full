"""HTTP client and CLI builder for external ``llama-server`` (llama.cpp).

Zero ``llama_cpp`` / ``torch`` imports — enables Zero-PyTorch Windows LAN
deployments using ``httpx`` against a standalone ``llama-server`` process.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, Iterator, List, Optional
from urllib.parse import urlsplit

import httpx

__all__ = [
    "LlamaServerClient",
    "build_llama_server_command",
    "is_server_url",
    "validate_llama_server_url",
]

_DEFAULT_ALLOWED_HOSTS = "127.0.0.1,localhost,::1"
_SAFE_EXTRA_KWARGS = frozenset({
    "stop",
    "seed",
    "presence_penalty",
    "frequency_penalty",
    "min_p",
    "response_format",
    "grammar",
    "cache_prompt",
    "n_predict",
    "logit_bias",
    "top_a",
    "typical_p",
    "tfs_z",
    "mirostat",
    "mirostat_tau",
    "mirostat_eta",
    "chat_template_kwargs",
})


def is_server_url(value: str) -> bool:
    """Return True when the stripped string starts with http:// or https://."""
    if not isinstance(value, str):
        return False
    stripped = value.strip().lower()
    return stripped.startswith(("http://", "https://"))


def validate_llama_server_url(url: str) -> str:
    """Validate llama-server URL scheme and hostname against allowlist (SSRF guard)."""
    if not isinstance(url, str):
        raise ValueError("llama-server URL must be a string")
    cleaned = url.strip().rstrip("/")
    parsed = urlsplit(cleaned)
    if parsed.scheme.lower() not in ("http", "https"):
        raise ValueError(f"Invalid llama-server URL scheme: {url!r}")
    hostname = (parsed.hostname or "").strip().strip("[]").lower()
    if not hostname:
        raise ValueError(f"Missing hostname in llama-server URL: {url!r}")
    raw_allowed = os.environ.get("LLAMA_SERVER_ALLOWED_HOSTS", _DEFAULT_ALLOWED_HOSTS)
    allowed = {
        h.strip().strip("[]").lower()
        for h in raw_allowed.split(",")
        if h.strip()
    }
    if hostname not in allowed:
        raise ValueError(f"Disallowed llama-server host: {hostname!r}")
    return cleaned


def build_llama_server_command(
    binary_path: Any,
    model_path: Any,
    *,
    host: str = "127.0.0.1",
    port: int = 8081,
    ctx_len: int = 4096,
    n_batch: int = 512,
    n_threads: int = 4,
    kv_cache_type: str = "q8_0",
    use_mlock: bool = False,
    cache_ram_mib: int = 256,
    ctx_checkpoints: int = 4,
    n_gpu_layers: int = 0,
) -> List[str]:
    """Build a ``llama-server`` argv list for an 8 GB CPU machine.

    llama-server defaults are sized for servers: 4 slots, 32 context checkpoints
    per slot and an 8192 MiB prompt cache in RAM. This app serialises generation,
    so one slot and a small cache lose nothing. ``--mlock``/``--no-mlock`` were
    removed upstream (llama.cpp 1.x) and make the server exit at startup.
    """
    cmd = [
        str(binary_path),
        "-m", str(model_path),
        "--host", str(host),
        "--port", str(port),
        "-c", str(ctx_len),
        "-b", str(n_batch),
        "-t", str(n_threads),
        "-ngl", str(n_gpu_layers),
        "-ctk", str(kv_cache_type),
        "-ctv", str(kv_cache_type),
        "--parallel", "1",
        "--cache-ram", str(cache_ram_mib),
        "--ctx-checkpoints", str(ctx_checkpoints),
        "--no-chat-input-special",
    ]
    if use_mlock:
        cmd += ["--load-mode", "mmap+mlock"]
    return cmd


class LlamaServerClient:
    """OpenAI-compatible synchronous/SSE client for ``llama-server``."""

    def __init__(
        self,
        base_url: str,
        model_name: str = "local",
        timeout: float = 120.0,
        api_key: Optional[str] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        self.base_url = validate_llama_server_url(base_url)
        self.model_name = model_name
        self.timeout = timeout
        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        self._client = httpx.Client(
            base_url=self.base_url,
            timeout=httpx.Timeout(connect=5.0, read=float(timeout), write=10.0, pool=5.0),
            limits=httpx.Limits(max_connections=8, max_keepalive_connections=4),
            headers=headers,
            transport=transport,
        )

    def _build_payload(
        self,
        messages: List[Dict[str, Any]],
        *,
        temperature: float,
        max_tokens: int,
        top_p: float,
        repeat_penalty: float,
        stream: bool,
        top_k: Optional[int],
        extra_kwargs: Dict[str, Any],
    ) -> Dict[str, Any]:
        cache_prompt = extra_kwargs.get("cache_prompt")
        payload: Dict[str, Any] = {
            "model": self.model_name,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "top_p": top_p,
            "repeat_penalty": repeat_penalty,
            "stream": bool(stream),
            "cache_prompt": True if cache_prompt is None else bool(cache_prompt),
        }
        if top_k is not None:
            payload["top_k"] = top_k
        # Reasoning models open a <think> block by default and can spend the whole
        # token budget there on CPU. Only the template switch works for Qwen3.5;
        # "/no_think" in the prompt is ignored.
        thinking = os.environ.get("LLM_ENABLE_THINKING", "0").strip().lower()
        payload["chat_template_kwargs"] = {"enable_thinking": thinking in ("1", "true", "yes", "on")}
        for key, value in extra_kwargs.items():
            if key in _SAFE_EXTRA_KWARGS and key != "cache_prompt" and value is not None:
                payload[key] = value
        return payload

    def create_chat_completion(
        self,
        messages: List[Dict[str, Any]],
        temperature: float = 0.1,
        max_tokens: int = 1024,
        top_p: float = 0.9,
        repeat_penalty: float = 1.1,
        stream: bool = False,
        top_k: Optional[int] = None,
        **kwargs: Any,
    ) -> Any:
        """Call ``POST /v1/chat/completions`` in sync or SSE streaming mode."""
        payload = self._build_payload(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
            repeat_penalty=repeat_penalty,
            stream=stream,
            top_k=top_k,
            extra_kwargs=kwargs,
        )
        if stream:
            return self._stream_chat_completion(payload)

        resp = self._client.post("/v1/chat/completions", json=payload)
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, dict) and data.get("usage") is None:
            data["usage"] = {}
        return data

    def _stream_chat_completion(
        self, payload: Dict[str, Any]
    ) -> Iterator[Dict[str, Any]]:
        with self._client.stream("POST", "/v1/chat/completions", json=payload) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                stripped = line.strip()
                if not stripped or stripped.startswith(":"):
                    continue
                if not stripped.startswith("data:"):
                    continue
                raw = stripped[5:].strip()
                if not raw:
                    continue
                if raw == "[DONE]":
                    break
                try:
                    chunk = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if isinstance(chunk, dict):
                    yield chunk

    def health_check(self) -> bool:
        """Return True if ``GET /health`` responds with HTTP 200."""
        try:
            resp = self._client.get("/health")
            return resp.status_code == 200
        except httpx.HTTPError:
            return False

    def close(self) -> None:
        """Close the underlying persistent ``httpx.Client``."""
        self._client.close()

    def __enter__(self) -> "LlamaServerClient":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()
