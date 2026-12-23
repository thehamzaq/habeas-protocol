"""
Select a 20-judgment subsample of the corpus for inter-rater-reliability
(IRR) re-coding by a human.

Stratification: 7 DIFC, 7 ADGM and 6 SICC. Inside a court, claim types are
taken in turn, largest first, so the sample covers as many as it can.

Outputs:
  - data/irr/sample.json         : the 20 selected judgments (ordered)
  - data/irr/coder_a.json        : Coder A scores (lifted from judgments.json)
  - data/irr/coder_b.template.json: blank coding sheet for Coder B (human)

Coder A is the logged model run (see GRADING_SPEC.md). Coder B MUST be an
independent human reviewer (UAE/SG-licensed counsel, common-law academic).
The κ exercise compares A and B.

Use of an LLM as Coder B is INVALID for IRR. The script never fills in
Coder B; it writes a blank template.

The script refuses to replace existing sample files unless --force is
given, because Coder B may already be working from them.

Run:
    python3 scripts/select_irr_sample.py [--force]
"""

import json
import random
import sys
from collections import defaultdict
from itertools import zip_longest
from pathlib import Path

from _files import write_json_atomic


HERE = Path(__file__).resolve().parent.parent
JUDGMENTS = HERE / "data" / "judgments.json"
OUT_DIR = HERE / "data" / "irr"

QUOTA = {"DIFC Courts": 7, "ADGM Courts": 7,
         "Singapore International Commercial Court": 6}
SEED = 42  # reproducible


def main():
    OUT_DIR.mkdir(exist_ok=True)
    existing = [n for n in ("sample.json", "coder_a.json", "coder_b.template.json")
                if (OUT_DIR / n).exists()]
    if existing and "--force" not in sys.argv[1:]:
        raise SystemExit(f"{', '.join(existing)} already in {OUT_DIR}; "
                         "pass --force to replace them")
    judgments = json.loads(JUDGMENTS.read_text())
    rng = random.Random(SEED)
    sample = []
    for court, quota in QUOTA.items():
        by_type = defaultdict(list)
        for j in judgments:
            if j["tribunal"] == court:
                by_type[j["claim_type"]].append(j)
        queues = [by_type[t] for t in sorted(by_type, key=lambda t: (-len(by_type[t]), t))]
        for queue in queues:
            rng.shuffle(queue)
        in_turn = [e for rank in zip_longest(*queues) for e in rank if e]
        sample += in_turn[:quota]

    sample.sort(key=lambda j: (j["tribunal"], j.get("claim_type", ""),
                               j["case_no"]))

    sample_path = OUT_DIR / "sample.json"
    write_json_atomic(sample_path, {
        "n": len(sample),
        "selection_seed": SEED,
        "stratification": "7 DIFC, 7 ADGM, 6 SICC; claim types in turn, largest first",
        "judgments": [{"case_no": j["case_no"], "url": j["url"]} for j in sample],
    })

    coder_a = {
        "coder": "Coder A: LLM scores of the logged run of 2026-12-23, "
                 "Claude Sonnet 5.6 (grader_type llm), lifted from "
                 "data/judgments.json without re-reading. Not a human coder.",
        "coding_method": "lifted-from-master",
        "rubric_version": "v0.2",
        "entries": [
            {
                "case_no": j["case_no"],
                "tribunal": j["tribunal"],
                "claim_type": j.get("claim_type"),
                "url": j.get("url"),
                "scores": j["primitive_scores_v02"],
            }
            for j in sample
        ],
    }
    write_json_atomic(OUT_DIR / "coder_a.json", coder_a)

    coder_b_template = {
        "coder": "Coder B: INDEPENDENT HUMAN REVIEWER (e.g. UAE/SG-licensed "
                 "counsel or common-law academic). Populate by re-reading "
                 "each judgment in full against the rubric in "
                 "data/primitives.json. DO NOT use an LLM.",
        "coding_method": "blind-second-coder",
        "rubric_version": "v0.2",
        "entries": [
            {
                "case_no": j["case_no"],
                "tribunal": j["tribunal"],
                "claim_type": j.get("claim_type"),
                "url": j.get("url"),
                "scores": {
                    "PR1": None, "PR2": None, "PR3": None,
                    "PR4": None, "PR5": None, "PR6": None,
                },
                "rationale": {
                    "PR1": "", "PR2": "", "PR3": "",
                    "PR4": "", "PR5": "", "PR6": "",
                },
            }
            for j in sample
        ],
    }
    write_json_atomic(OUT_DIR / "coder_b.template.json", coder_b_template)

    print(f"selected n={len(sample)} judgments")
    print(f"  → {sample_path}")
    print(f"  → {OUT_DIR / 'coder_a.json'}")
    print(f"  → {OUT_DIR / 'coder_b.template.json'}")
    print()
    print("Coder B template is blank. Provide to an independent human reviewer.")
    print("Then run: python3 scripts/score_irr.py")


if __name__ == "__main__":
    main()
