#!/usr/bin/env python3
"""Append the SICC graded entries that judgments.json does not have yet.

Entries are matched on URL. The merged corpus must pass validate_corpus.py
before anything is written.
"""
import json
from collections import defaultdict
from pathlib import Path

from _files import write_json_atomic
from validate_corpus import require_valid

ROOT = Path(__file__).resolve().parent.parent
JUDGMENTS = ROOT / "data" / "judgments.json"
GRADED = ROOT / "data" / "sicc_graded.json"
PRIMITIVES = ["PR1", "PR2", "PR3", "PR4", "PR5", "PR6"]


def main():
    existing = json.loads(JUDGMENTS.read_text())
    graded = json.loads(GRADED.read_text())["entries"]

    known = {e["url"] for e in existing}
    to_add = [e for e in graded if e["url"] not in known]
    print(f"Existing entries: {len(existing)}")
    print(f"SICC entries to add: {len(to_add)} (already present: {len(graded) - len(to_add)})")
    if not to_add:
        return

    merged = existing + to_add
    require_valid(merged)
    write_json_atomic(JUDGMENTS, merged)
    print(f"Wrote {JUDGMENTS} with {len(merged)} entries.")

    by_tribunal = defaultdict(list)
    for e in merged:
        by_tribunal[e["tribunal"]].append(e["primitive_scores_v02"])
    print(f"  {'tribunal':<45} n   " + "  ".join(PRIMITIVES))
    for tribunal, rows in sorted(by_tribunal.items()):
        means = [sum(r[p] for r in rows) / len(rows) for p in PRIMITIVES]
        print(f"  {tribunal:<45} {len(rows):<3} " + "  ".join(f"{m:.2f}" for m in means))


if __name__ == "__main__":
    main()
