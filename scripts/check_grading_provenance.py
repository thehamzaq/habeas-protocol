#!/usr/bin/env python3
"""Audit grading-provenance metadata across data/judgments.json,
data/falsification_set.json, data/comparison_set.json. Reports per-entry
which provenance fields are missing for each grader_type.

An LLM-graded entry also needs `run_log`, the path to a kept record of the
model call, and that file must exist. scripts/grade_first_pass.py check
compares the scores with the record.

Exits 1 when an entry lacks a required field or has an unknown grader_type.

Run: python3 scripts/check_grading_provenance.py
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_LLM = ["coder", "grader_type", "model", "temperature",
                "prompt_template_id", "system_prompt_sha256", "run_date"]
REQUIRED_REGEX = ["coder", "grader_type", "grader_script", "run_date"]
REQUIRED_CLASS_DEFAULT = ["coder", "grader_type", "scoring_basis", "run_date"]


def audit_file(path, container_key=None):
    if not path.exists():
        return f"[missing file] {path}", 1
    raw = json.loads(path.read_text())
    items = raw[container_key] if container_key and isinstance(raw, dict) else raw
    if not isinstance(items, list):
        return f"[unexpected shape] {path}", 1

    missing = defaultdict(Counter)
    n_total = 0
    n_unknown = 0
    grader_counts = Counter()
    for it in items:
        if not isinstance(it, dict):
            continue
        c = it.get("coding") or {}
        gt = c.get("grader_type", "missing")
        grader_counts[gt] += 1
        n_total += 1
        required = (REQUIRED_LLM if gt == "llm"
                    else REQUIRED_REGEX if gt == "regex_heuristic"
                    else REQUIRED_CLASS_DEFAULT if gt == "author_class_default"
                    else None)
        if required is None:
            missing[gt]["a known grader_type"] += 1
            n_unknown += 1
            continue
        if gt == "llm" and not (c.get("run_log") and (ROOT / c["run_log"]).is_file()):
            missing[gt]["run_log pointing at a file"] += 1
            n_unknown += 1
        for k in required:
            if k not in c or c[k] in (None, "", "unknown"):
                missing[gt][k] += 1
                n_unknown += 1
    out = [f"\n=== {path.name} ({n_total} entries) ==="]
    for gt, n in grader_counts.items():
        out.append(f"  grader_type='{gt}': {n} entries")
        if missing[gt]:
            for k, c in missing[gt].most_common():
                out.append(f"    missing '{k}': {c}")
    return "\n".join(out), n_unknown


def main():
    print("# Grading-provenance audit")
    problems = 0
    for name, key in (("judgments.json", None), ("falsification_set.json", "entries"),
                      ("comparison_set.json", "entries")):
        report, n = audit_file(ROOT / "data" / name, key)
        print(report)
        problems += n
    print(f"\n{problems} missing fields")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
