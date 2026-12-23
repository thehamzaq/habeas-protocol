"""
Build or check `spike/trace-*/discrepancy.json`.

Each trace's predicate either reproduces the court's stated value or
leaves something to explain. This script is the one place that record is
kept, so "3 of 7 traces are flagged" (paper.md §5.8) can be checked.

    python3 scripts/build_trace_discrepancies.py          # write the files
    python3 scripts/build_trace_discrepancies.py --check  # fail if they are stale

Schema (per trace):

  {
    "trace_id": "trace-NN",
    "case_no": "...",
    "kind": "none" | "clerical_arithmetic" | "daycount_methodology"
            | "partial_finding_beyond_submissions",
    "stance": who the gap belongs to:
        "court_clerical_error"        the order has an arithmetic or
                                      transcription error
        "predicate_scope_limit"       the court is right; the predicate did
                                      not model its convention
        "partial_finding_diagnostic"  outcome reproduced; the record notes a
                                      finding about the arbitral award
        "none"                        nothing to explain
    "quantum": {"value": <number>, "unit": "AED" | "GBP" | "USD"} | null,
    "operative_value": ... | null,
    "predicate_value": ... | null,
    "paragraph_ref": "..." | null,
    "note": "free text"
  }

These are curated records, written by hand in this file. They are not
derived from the Catala output that `build_trace_outputs.sh` produces.
"""

import argparse
import json
import sys
from pathlib import Path

from _files import write_json_atomic

HERE = Path(__file__).resolve().parent.parent
SPIKE = HERE / "spike"
EXPECTED_FLAGGED = 3  # stated in paper.md, README.md, paper/main.tex


DISCREPANCIES = {
    "trace-01": {
        "case_no": "CFI 058/2024",
        "kind": "clerical_arithmetic",
        "stance": "court_clerical_error",
        "quantum": {"value": 6.00, "unit": "AED"},
        "operative_value": 7127.75,
        "predicate_value": 7121.75,
        "paragraph_ref": "operative order vs Schedule of Reasons",
        "note": (
            "Operative order states AED 7,127.75; the components in the "
            "Schedule of Reasons sum to AED 7,121.75, though it prints "
            "the total claimed as AED 7121.5. The protocol reproduces "
            "the sum. We read the 6 AED gap as a clerical error "
            "in the operative paragraph."
        ),
    },
    "trace-02": {
        "case_no": "ARB 008/2026",
        "kind": "none",
        "stance": "none",
        "quantum": None,
        "operative_value": None,
        "predicate_value": None,
        "paragraph_ref": None,
        "note": (
            "All five scenarios (on-time, at-deadline, 1/61/92 days "
            "late) reproduce the implicit schedule exactly. No "
            "discrepancy surfaced."
        ),
    },
    "trace-03": {
        "case_no": "ENF 271/2025",
        "kind": "none",
        "stance": "none",
        "quantum": None,
        "operative_value": None,
        "predicate_value": None,
        "paragraph_ref": None,
        "note": (
            "Bounded-discretion case by design. Predicate triages "
            "objections and surfaces the AED 8,914.80 (≈6.92%) "
            "discretion residue. This is the *operating point* of the "
            "rule, not a discrepancy with the court."
        ),
    },
    "trace-04": {
        "case_no": "ADGMCFI-2024-320",
        "kind": "daycount_methodology",
        "stance": "predicate_scope_limit",
        "quantum": {"value": 1.44, "unit": "AED"},
        "operative_value": 877.48,
        "predicate_value": 876.04,
        "paragraph_ref": "pre-judgment interest computation",
        "note": (
            "Calendar daycount (609 days from 2024-02-29 to "
            "2025-10-30) yields AED 876.04. The court's stated "
            "AED 877.48 corresponds to 610 days, indicating an "
            "inclusive-endpoint convention that the predicate did not "
            "model. This is a limit of the predicate, not a court "
            "error. Net principal AED 10,500.96 reproduces exactly."
        ),
    },
    "trace-05": {
        "case_no": "ADGMCFI-2024-158",
        "kind": "none",
        "stance": "none",
        "quantum": None,
        "operative_value": None,
        "predicate_value": None,
        "paragraph_ref": None,
        "note": (
            "Boolean composition. Judgment Sum GBP 409,870, costs "
            "USD 125,483.84, counterclaim dismissed — all match "
            "exactly."
        ),
    },
    "trace-06": {
        "case_no": "SIC/OA 9/2025",
        "kind": "partial_finding_beyond_submissions",
        "stance": "partial_finding_diagnostic",
        "quantum": None,
        "operative_value": "9 paras pleaded under Order 3",
        "predicate_value": "3 paras (Order 3(d)(ii), (d)(iii), (f)) excised; 6 enforced",
        "paragraph_ref": "para 185(b)-(c)",
        "note": (
            "Partial refusal of NY Convention enforcement: the "
            "tribunal made findings on three paragraphs of Order 3 "
            "the parties had not been heard on. The protocol "
            "reproduces the court's disposition exactly (3 paras "
            "excised). The flag records the finding about the award: "
            "the tribunal exceeded the submissions on those paragraphs."
        ),
    },
    "trace-07": {
        "case_no": "DEC 001/2025",
        "kind": "none",
        "stance": "none",
        "quantum": None,
        "operative_value": None,
        "predicate_value": None,
        "paragraph_ref": None,
        "note": (
            "All three alternative routes to disclosure are made out, "
            "and the compliance windows match the operative order: "
            "confirmation within 14 days, documents within 21 days. "
            "Found by reading, not by the predicate: para 24 of the "
            "reasons gives the two periods the other way round (21 "
            "and 14)."
        ),
    },
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--check", action="store_true",
                    help="write nothing; exit 1 if a file is missing or stale")
    args = ap.parse_args()

    traces = {d.name: d for d in SPIKE.glob("trace-*") if d.is_dir()}
    if set(traces) != set(DISCREPANCIES):
        sys.exit("FAIL: traces on disk and entries in this script differ: "
                 f"{sorted(set(traces) ^ set(DISCREPANCIES))}")

    flagged = [t for t, r in DISCREPANCIES.items() if r["kind"] != "none"]
    if len(flagged) != EXPECTED_FLAGGED:
        sys.exit(f"FAIL: the paper says {EXPECTED_FLAGGED} traces are flagged, "
                 f"this script has {len(flagged)}")

    stale = []
    for tid, entry in sorted(DISCREPANCIES.items()):
        rec = {"trace_id": tid, **entry}
        out = traces[tid] / "discrepancy.json"
        if not args.check:
            write_json_atomic(out, rec, newline=True)
        elif not out.exists() or json.loads(out.read_text(encoding="utf-8")) != rec:
            stale.append(tid)
        print(f"  {tid}  {entry['kind']:<36} {entry['stance']}")

    if stale:
        sys.exit(f"FAIL: stale or missing discrepancy.json: {stale}. "
                 "Run python3 scripts/build_trace_discrepancies.py")
    print(f"OK: {len(flagged)} of {len(DISCREPANCIES)} traces flagged")


if __name__ == "__main__":
    main()
