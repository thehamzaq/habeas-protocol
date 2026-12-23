#!/usr/bin/env python3
"""Test-retest stability of the LLM grader (item 10 of the soundness plan).

Re-runs the v0.2 grading prompt against a stratified 30-judgment sample
(10 per tribunal). All 186 stored scores came from this prompt and model,
through a different client (see GRADING_SPEC.md).

For each entry, compares re-run scores against the original `coding`
scores. Reports per-primitive exact-match rate, weighted Cohen's κ,
mean absolute difference, and writes raw pairs to
`data/robustness/test_retest.json` plus a summary to
`data/robustness/test_retest_summary.json`.

**This measures grader stability under repeated invocation. It does NOT
measure validity against ground truth.** If exact-match agreement is
below 80% on any primitive (the stop rule committed in
PREREGISTRATION.md), that primitive is reported as unstable.

Requires: ANTHROPIC_API_KEY, `pip install anthropic`. Reads raw judgment
text from data/raw/ (see _corpus_files.py); if the raw text is not
locally available, the script reports the entry as `skipped`.

Usage:
    export ANTHROPIC_API_KEY=...
    python3 scripts/perturbation_test_retest.py [--n-per-tribunal 10] [--seed 20260507]
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from _claude_grader import grade_judgment, per_primitive, PRIM_KEYS
from _corpus_files import find_raw_text
from _files import write_json_atomic

ROOT = Path(__file__).resolve().parent.parent
JUDGMENTS = ROOT / "data" / "judgments.json"
OUT_DIR = ROOT / "data" / "robustness"


def stratified_sample(judgments, n_per_tribunal, seed):
    rng = random.Random(seed)
    out = []
    for trib in ("DIFC Courts", "ADGM Courts",
                 "Singapore International Commercial Court"):
        rows = [j for j in judgments if j.get("tribunal") == trib]
        rng.shuffle(rows)
        out.extend(rows[:n_per_tribunal])
    return out


def print_plan(sample, calls_per_entry):
    """What a real run would grade. Writes nothing."""
    ready = 0
    for entry in sample:
        text = find_raw_text(entry)
        ready += bool(text)
        size = f"{len(text):,} chars" if text else "no raw text on disk"
        print(f"  {entry['case_no']:<34} {entry['coding']['grader_type']:<16} {size}")
    print(f"Dry run: {ready} of {len(sample)} entries, "
          f"{ready * calls_per_entry} API calls. Nothing written.")


def cohens_kappa_weighted(a, b, power=1):
    """Weighted κ on integer scores in {0,1,2}: power 1 linear, 2 quadratic."""
    pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None
             and 0 <= x <= 2 and 0 <= y <= 2]
    if not pairs:
        return None
    n = len(pairs)
    # Observed weighted agreement
    w_obs = sum(1 - (abs(x - y) / 2) ** power for x, y in pairs) / n
    # Expected weighted agreement under marginal independence
    cnts_a = [sum(1 for x, _ in pairs if x == k) / n for k in (0, 1, 2)]
    cnts_b = [sum(1 for _, y in pairs if y == k) / n for k in (0, 1, 2)]
    w_exp = sum(cnts_a[i] * cnts_b[j] * (1 - (abs(i - j) / 2) ** power)
                for i in range(3) for j in range(3))
    if w_exp >= 1.0:
        return 1.0
    return round((w_obs - w_exp) / (1 - w_exp), 4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-per-tribunal", type=int, default=10)
    ap.add_argument("--seed", type=int, default=20260507)
    ap.add_argument("--dry-run", action="store_true",
                    help="Print the sample plan; no API call, no file written")
    args = ap.parse_args()

    judgments = json.loads(JUDGMENTS.read_text())
    sample = stratified_sample(judgments, args.n_per_tribunal, args.seed)
    print(f"Sampled {len(sample)} entries for test-retest.")
    if args.dry_run:
        print_plan(sample, 1)
        return

    pairs = []
    for entry in sample:
        case = entry.get("case_no") or entry.get("neutral_citation") or "?"
        original = entry.get("primitive_scores_v02") or {}
        text = find_raw_text(entry)
        if not text:
            pairs.append({"case": case, "status": "skipped_no_raw_text"})
            print(f"  [skip-text] {case}")
            continue
        try:
            result = grade_judgment(text)
            new = per_primitive(result)
            pairs.append({
                "case": case,
                "tribunal": entry.get("tribunal"),
                "original": {k.lower(): original.get(k.upper()) for k in PRIM_KEYS},
                "rerun": {k: new.get(k) for k in PRIM_KEYS},
                "rerun_raw": result,
            })
            print(f"  [graded]  {case}")
        except Exception as e:
            pairs.append({"case": case, "status": f"error: {e}"})
            print(f"  [error]   {case}: {e}")

    raw_path = OUT_DIR / "test_retest.json"
    write_json_atomic(raw_path, pairs)
    print(f"Wrote {raw_path}")

    summary = summarise([p for p in pairs if "rerun" in p])

    sum_path = OUT_DIR / "test_retest_summary.json"
    write_json_atomic(sum_path, summary)
    print(f"Wrote {sum_path}")


def summarise(pairs):
    """Per-primitive agreement between the original scores and the re-run."""
    summary = {"n_entries": len(pairs), "primitives": {}}
    for pk in PRIM_KEYS:
        a = [p["original"].get(pk) for p in pairs]
        b = [p["rerun"].get(pk) for p in pairs]
        # Filter pairs with both scores set
        valid = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
        if not valid:
            summary["primitives"][pk] = {"status": "no_valid_pairs"}
            continue
        n = len(valid)
        exact = sum(1 for x, y in valid if x == y) / n
        mad = sum(abs(x - y) for x, y in valid) / n
        kappa = cohens_kappa_weighted([x for x, _ in valid], [y for _, y in valid])
        summary["primitives"][pk] = {
            "n_valid": n,
            "exact_match_rate": round(exact, 4),
            "mean_abs_diff": round(mad, 4),
            "weighted_kappa": kappa,
            "stop_rule_violation": exact < 0.80,
        }
        print(f"  {pk}: exact={exact:.2%} κ={kappa} mad={mad:.3f}"
              + ("  STOP RULE" if exact < 0.80 else ""))
    return summary


if __name__ == "__main__":
    main()
