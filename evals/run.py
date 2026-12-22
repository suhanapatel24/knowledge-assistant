"""Usage: python -m evals.run dev|heldout"""
import itertools
import json
import re
import statistics
import sys
import time
from pathlib import Path

from qdrant_client import QdrantClient

from app.answer import STYLES, answer
from app.retrieval import CONFIGS, search


def is_gold(passage: dict, gold: dict | None) -> bool:
    return bool(gold) and passage["doc_id"] == gold["doc_id"] and passage["location"] == gold["location"]


def evaluate(client, cases, config, style) -> dict:
    rows = []
    for case in cases:
        started = time.perf_counter()
        passages = search(client, case["question"], case["role"], config)
        reply = answer(case["question"], passages, style=style)
        seconds = time.perf_counter() - started
        rank = next((n for n, p in enumerate(passages, 1) if is_gold(p, case["gold"])), None)
        if case["answerable"]:
            correct = reply["answerable"] and all(
                re.search(rf"\b({e})\b", reply["answer"], re.I) for e in case["expect"])
        else:
            correct = not reply["answerable"]
        rows.append({
            "id": case["id"], "type": case["type"], "answerable": case["answerable"],
            "gold_rank": rank, "correct": bool(correct),
            "cites_gold": any(is_gold(s, case["gold"]) for s in reply["sources"]),
            "answer": reply["answer"],
            "cited": [f"{s['doc_id']} / {s['location']}" for s in reply["sources"]],
            "seconds": round(seconds, 2),
        })
    yes = [r for r in rows if r["answerable"]]
    no = [r for r in rows if not r["answerable"]]
    return {
        "config": config,
        "style": style,
        "recall@1": f"{sum(r['gold_rank'] == 1 for r in yes)}/{len(yes)}",
        "recall@5": f"{sum(r['gold_rank'] is not None for r in yes)}/{len(yes)}",
        "answer_correct": f"{sum(r['correct'] for r in yes)}/{len(yes)}",
        "cites_gold": f"{sum(r['cites_gold'] for r in yes)}/{len(yes)}",
        "refused_when_missing": f"{sum(r['correct'] for r in no)}/{len(no)}",
        "median_seconds": statistics.median(r["seconds"] for r in rows),
        "rows": rows,
    }


def main(name: str) -> None:
    cases = json.loads(Path(f"evals/{name}.json").read_text(encoding="utf-8"))
    client = QdrantClient(path="index")
    Path("evals/results").mkdir(exist_ok=True)
    for config, style in itertools.product(CONFIGS, STYLES):
        report = evaluate(client, cases, config, style)
        path = Path(f"evals/results/{name}-{config}-{style}.json")
        path.write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps({k: v for k, v in report.items() if k != "rows"}))
    client.close()


if __name__ == "__main__":
    main(sys.argv[1])
