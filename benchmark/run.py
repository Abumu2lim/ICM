"""Offline benchmark: does the context builder keep the fact the question needs?

No LLM is called. Measures token savings, whether the key phrase survives,
whether the result fits the budget, and build time.

Usage (from the project root):  python benchmark/run.py [context_limit] [reserved] [easy|hard]
"""
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "benchmark"))

from cases import build_cases  # noqa: E402
from icm import ICM, Settings  # noqa: E402


def main() -> None:
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 4096
    reserved = int(sys.argv[2]) if len(sys.argv) > 2 else 1024
    kind = sys.argv[3] if len(sys.argv) > 3 else "hard"
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for case in build_cases(kind):
            settings = Settings.from_env(str(ROOT / ".env"))  # same embedding settings as the app
            settings.context_limit = limit
            settings.reserved_output_tokens = reserved
            icm = ICM(str(Path(tmp) / "bench.db"), settings)
            budget = limit - reserved
            start = time.perf_counter()
            result = icm.build_context(case["messages"], query=case["question"])
            elapsed_ms = (time.perf_counter() - start) * 1000
            history = result.messages[:-1]  # the question itself always survives
            rows.append({
                "id": case["id"],
                "original": result.original_tokens,
                "final": result.estimated_tokens,
                "saved_pct": round(100 * result.saved_tokens / max(1, result.original_tokens), 1),
                "compressed": result.compression_applied,
                "kept": any(case["expected"] in str(m.get("content", "")) for m in history),
                "within_budget": result.estimated_tokens <= budget,
                "ms": round(elapsed_ms, 1),
            })

    print(f"{'case':<10}{'orig':>8}{'final':>8}{'saved%':>8}{'compr':>7}{'kept':>6}{'fits':>6}{'ms':>8}")
    for r in rows:
        print(f"{r['id']:<10}{r['original']:>8}{r['final']:>8}{r['saved_pct']:>8}"
              f"{str(r['compressed']):>7}{str(r['kept']):>6}{str(r['within_budget']):>6}{r['ms']:>8}")

    compressed = [r for r in rows if r["compressed"]]
    summary = {
        "set": kind,
        "embeddings": Settings.from_env(str(ROOT / ".env")).embedding_enabled,
        "limit": limit,
        "reserved": reserved,
        "cases": len(rows),
        "compressed_cases": len(compressed),
        "kept_rate_compressed": round(sum(r["kept"] for r in compressed) / max(1, len(compressed)), 3),
        "mean_saved_pct_compressed": round(sum(r["saved_pct"] for r in compressed) / max(1, len(compressed)), 1),
        "over_budget": sum(not r["within_budget"] for r in rows),
    }
    print("\nSUMMARY", json.dumps(summary, ensure_ascii=False))

    out = ROOT / "benchmark" / "results"
    out.mkdir(exist_ok=True)
    (out / f"run_{kind}_{limit}_{reserved}{'_emb' if summary['embeddings'] else ''}.json").write_text(
        json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
