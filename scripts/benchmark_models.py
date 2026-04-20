#!/usr/bin/env python3
"""
Model Benchmark Script for RAG Performance Optimization
Compares inference speed and response quality across models.
"""

import json
import time
from pathlib import Path

try:
    from llama_cpp import Llama
except ImportError:
    print("ERROR: llama-cpp-python not installed. Run: pip install llama-cpp-python")
    exit(1)

# Configuration
MODELS_DIR = Path("models/model")
RESULTS_FILE = Path("benchmark_results.json")

# Test queries (Vietnamese legal domain)
TEST_QUERIES = [
    "Điều kiện thăng cấp bậc hàm sĩ quan là gì?",
    "Quyền hạn của chỉ huy trưởng bao gồm những gì?",
    "Quy định về kỷ luật quân đội?",
]

# Models to benchmark (add more as available)
MODELS = [
    {"name": "Arcee-VyLinh-7B", "file": "Arcee-VyLinh.Q4_K_M.gguf"},
    {"name": "Qwen2.5-1.5B", "file": "qwen2.5-1.5b-instruct-q4_k_m.gguf"},
    {"name": "Vi-Qwen2-1.5B", "file": "vi-qwen2-1.5b-rag-q4_k_m.gguf"},
    {"name": "Gemma4-E2B", "file": "gemma-4-E2B-it-Q4_K_M.gguf"},
]

# Optimized llama.cpp settings
LLAMA_PARAMS = {
    "n_ctx": 4096,
    "n_threads": 8,
    "n_batch": 512,
    "verbose": False,
    "use_mmap": True,
}


def benchmark_model(model_path: Path) -> dict:
    """Benchmark a single model."""
    print(f"\n{'='*60}")
    print(f"Benchmarking: {model_path.name}")
    print(f"{'='*60}")

    # Load model
    load_start = time.perf_counter()
    llm = Llama(model_path=str(model_path), **LLAMA_PARAMS)
    load_time = time.perf_counter() - load_start
    print(f"Load time: {load_time:.2f}s")

    results = {
        "model": model_path.name,
        "load_time": load_time,
        "queries": [],
    }

    total_tokens = 0
    total_time = 0

    for query in TEST_QUERIES:
        print(f"\nQuery: {query[:50]}...")

        start = time.perf_counter()
        response = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": "Trả lời ngắn gọn bằng tiếng Việt."},
                {"role": "user", "content": query},
            ],
            max_tokens=300,
            temperature=0.1,
        )
        gen_time = time.perf_counter() - start

        answer = response["choices"][0]["message"]["content"]
        tokens = response.get("usage", {}).get("completion_tokens", len(answer.split()))
        tps = tokens / gen_time if gen_time > 0 else 0

        print(f"  Tokens: {tokens}, Time: {gen_time:.2f}s, TPS: {tps:.1f}")
        print(f"  Answer: {answer[:100]}...")

        results["queries"].append({
            "query": query,
            "tokens": tokens,
            "time": gen_time,
            "tps": tps,
            "answer": answer[:200],
        })

        total_tokens += tokens
        total_time += gen_time

    results["avg_tps"] = total_tokens / total_time if total_time > 0 else 0
    results["total_time"] = total_time

    print(f"\nAverage TPS: {results['avg_tps']:.1f}")

    # Cleanup
    del llm

    return results


def main():
    """Run benchmarks for all models."""
    all_results = []

    for model in MODELS:
        model_path = MODELS_DIR / model["file"]
        if not model_path.exists():
            print(f"SKIP: {model['name']} not found at {model_path}")
            continue

        result = benchmark_model(model_path)
        all_results.append(result)

    if not all_results:
        print("\nNo models found to benchmark!")
        return

    # Save results
    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)

    # Summary
    print("\n" + "="*60)
    print("BENCHMARK SUMMARY")
    print("="*60)
    print(f"{'Model':<25} {'Avg TPS':>10} {'Total Time':>12}")
    print("-"*60)
    for r in sorted(all_results, key=lambda x: x["avg_tps"], reverse=True):
        print(f"{r['model']:<25} {r['avg_tps']:>10.1f} {r['total_time']:>10.1f}s")

    print(f"\nResults saved to: {RESULTS_FILE}")


if __name__ == "__main__":
    main()
