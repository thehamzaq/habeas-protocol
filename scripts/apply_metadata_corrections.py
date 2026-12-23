#!/usr/bin/env python3
"""Apply data/metadata_corrections.json to data/judgments.json.

Each row names a record, a field, the value found, the value in the court
source, and a quote from that source. A row whose field already holds the
corrected value is skipped, so re-running is a no-op. A field that holds
neither value stops the run and nothing is written.

    python3 scripts/apply_metadata_corrections.py [--check]
"""
import argparse
import json
import sys
from pathlib import Path

from _files import write_json_atomic

ROOT = Path(__file__).resolve().parent.parent
JUDGMENTS = ROOT / "data" / "judgments.json"
CORRECTIONS = ROOT / "data" / "metadata_corrections.json"


def source_files(entry):
    """The file scored now, and the one scored before the logged model run."""
    coding = entry["coding"]
    return {coding.get("source_file"), (coding.get("superseded_scores") or {}).get("source_file")}


def find(judgments, row, renamed):
    (key, value), = row["match"].items()
    values = {value} | ({renamed[value]} if key == "case_no" and value in renamed else set())
    hits = [j for j in judgments
            if values & (source_files(j) if key == "source_file" else {j.get(key)})]
    if len(hits) != 1:
        raise SystemExit(f"{row['match']}: matched {len(hits)} records, expected 1")
    return hits[0]


def apply(judgments, rows):
    """Mutate judgments; return the number of fields changed."""
    renamed = {r["match"]["case_no"]: r["to"] for r in rows
               if r["field"] == "case_no" and "case_no" in r["match"]}
    changed = 0
    for row in rows:
        target = find(judgments, row, renamed)
        *parents, field = row["field"].split(".")
        for p in parents:
            target = target[p]
        current = target.get(field)
        if current == row["to"]:
            continue
        if current != row["from"]:
            raise SystemExit(f"{row['match']} {row['field']}: found {current!r}, "
                             f"expected {row['from']!r} or {row['to']!r}")
        target[field] = row["to"]
        changed += 1
    return changed


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="exit 1 if any correction is not yet applied; write nothing")
    args = ap.parse_args()
    judgments = json.loads(JUDGMENTS.read_text())
    rows = json.loads(CORRECTIONS.read_text())["rows"]
    n = apply(judgments, rows)
    print(f"{len(rows)} corrections, {n} {'pending' if args.check else 'applied'}")
    if args.check:
        sys.exit(1 if n else 0)
    if n:
        write_json_atomic(JUDGMENTS, judgments)


if __name__ == "__main__":
    main()
