#!/usr/bin/env python3
"""Download the models for one hardware profile (run on a machine with Internet).

  pip install huggingface_hub
  python scripts/download_models.py --profile lite       # 4-6 GB RAM, no reranker
  python scripts/download_models.py --profile standard   # 8 GB RAM
  python scripts/download_models.py --profile compare    # extra models for eval_context.py

Copy ``models/`` to the offline machine afterwards. Only the one ONNX build that
the app would load is fetched, not every variant in the repo.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, NamedTuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class Model(NamedTuple):
    kind: str  # model | embedding | reranker (folder under models/)
    repo: str
    note: str


LLM = Model("model", "unsloth/Qwen3.5-2B-GGUF", "LLM, Q4_K_M")
EMB = Model("embedding", "hotchpotch/bekko-embedding-v1-a25m", "123M tham số, MIT")
RERANK = Model("reranker", "onnx-community/gte-multilingual-reranker-base", "306M tham số, Apache-2.0")
PROFILES = {
    "lite": [LLM, EMB],
    "standard": [LLM, EMB, RERANK],
    "compare": [
        EMB,
        RERANK,
        Model("embedding", "Xenova/bge-m3", "568M tham số, nặng hơn, làm mốc so sánh"),
        Model("embedding", "onnx-community/embeddinggemma-300m-ONNX", "308M tham số, giấy phép Gemma"),
    ],
}
_SIDE_FILES = (
    "config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json",
    "config_sentence_transformers.json", "sentence_bert_config.json", "1_Pooling/config.json",
)


def pick_files(kind: str, files: List[str]) -> List[str]:
    """Choose the minimal set of repo files the app needs."""
    if kind == "model":
        gguf = sorted(f for f in files if f.lower().endswith("q4_k_m.gguf"))
        if not gguf:
            raise RuntimeError("không có file Q4_K_M.gguf")
        return gguf[:1]
    from core.onnx_model_files import _model_rank

    onnx = [f for f in files if f.lower().endswith(".onnx") and f.count("/") <= 1]
    if not onnx or "tokenizer.json" not in files:
        raise RuntimeError("thiếu .onnx hoặc tokenizer.json, app không nạp được")
    best = min(onnx, key=lambda f: (_model_rank(f.rsplit("/", 1)[-1], "int8"), f))
    external = [f for f in files if f.startswith(best) and f != best]
    return [best, *external, *(f for f in _SIDE_FILES if f in files)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--profile", choices=PROFILES, default="standard")
    parser.add_argument("--models-dir", type=Path, default=ROOT / "models")
    args = parser.parse_args()
    try:
        from huggingface_hub import HfApi, hf_hub_download
    except ImportError:
        print("Cần cài trước: pip install huggingface_hub", file=sys.stderr)
        return 2

    failed = 0
    for model in PROFILES[args.profile]:
        target = args.models_dir / model.kind
        if model.kind != "model":
            target /= model.repo.split("/")[-1]
        print(f"\n{model.repo} ({model.note}) -> {target}")
        try:
            for name in pick_files(model.kind, HfApi().list_repo_files(model.repo)):
                print(f"  {name}")
                hf_hub_download(model.repo, name, local_dir=str(target))
        except Exception as exc:
            failed += 1
            print(f"  LỖI: {exc}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
