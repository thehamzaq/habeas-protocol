#!/usr/bin/env python3
"""Run each rule twice, in Catala and in Python, on the same inputs.

The conformance scripts check each implementation against hand-written
expectations, and property_tests.py checks Catala alone. Nothing compared
the two directly until this file. For all 16 scopes it draws random
inputs, runs both, and requires:

  * every shared output field to be equal (decimals to within 0.001,
    because Catala's JSON output is a double); and
  * inputs that one side rejects to be rejected by the other.

Where the two take different input shapes (Ladd, RDC 38.19) the case
function translates, and only the shared meaning is compared.

    python3 tests/differential_tests.py          # HABEAS_DIFF_TRIALS=12
"""

import os
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "rules"
sys.path.insert(0, str(RULES))

from _catala import find_catala, run_scope  # noqa: E402
from adgm_arbitration_regulations_2015_eval import (  # noqa: E402
    adgm_recognition, adgm_s62_2_adjournment)
from adgm_cpr_admissions_eval import admissions_and_set_off  # noqa: E402
from adgm_cpr_summary_judgment_eval import summary_judgment_test  # noqa: E402
from caparo_three_stage_test_eval import caparo_test  # noqa: E402
from difc_practice_direction_4_2017_eval import outstanding_arbitration_costs  # noqa: E402
from difc_rdc_38_19_indemnity_eval import indemnity_basis_review  # noqa: E402
from difc_rdc_part_38_eval import assess_standard_basis  # noqa: E402
from difc_third_party_disclosure_eval import (  # noqa: E402
    BT_REQUIRED_ELEMENTS, NPH_REQUIRED_ELEMENTS, RDC_REQUIRED_CONDITIONS,
    third_party_disclosure_gates)
from english_contract_interpretation_eval import wood_v_capita  # noqa: E402
from ladd_v_marshall_eval import ladd_marshall_test  # noqa: E402
from sg_iaa_s_31_eval import (  # noqa: E402
    dkt_v_dku_challenge, iaa_s31_2_c_infra_petita, iaa_s31_5_adjournment,
    iaa_s31_disposition)
from uae_civil_code_art_390_eval import article_390_cap  # noqa: E402

rng = random.Random(20261223)
TRIALS = max(4, int(os.environ.get("HABEAS_DIFF_TRIALS", "12")))
OUTCOMES = ["Dismissed", "AllowedInPart", "AllowedInFull"]


def money(top=1_000_000):
    # One draw in eight is negative: both sides must refuse it.
    value = round(rng.uniform(0, top), 2)
    return str(-value) if value and rng.random() < 0.125 else str(value)


def rate():
    return str(rng.choice([0, 1, 1.2, round(rng.random(), 4), round(rng.random(), 4)]))


def flag():
    return rng.random() < 0.5


def adjournment():
    return {k: flag() for k in (
        "setting_aside_pending_at_seat", "adjournment_ordered", "security_ordered")}


def dkt():
    # Biased to true, or the all-four case would almost never be drawn.
    return {k: rng.random() < 0.8 for k in (
        "point_properly_before_tribunal", "point_essential_to_dispute",
        "tribunal_completely_failed_to_consider", "prejudice_demonstrated")}


def grounds(names):
    return [{"ground": rng.choice(names), "court_outcome": rng.choice(OUTCOMES),
             "is_severable": flag()} for _ in range(rng.randint(0, 4))]


# Each case function returns (catala_inputs, python_thunk). The thunk's
# result is compared field by field with the scope's single output.

def c_part_38():
    c = {"hours_worked": money(200), "hourly_rate_aed": money(5000),
         "reasonable_disbursements_aed": money()}
    return {"claim": c}, lambda: assess_standard_basis(c)


def c_pd4():
    c = {"reasonable_costs_aed": money(), "discount_rate": rate(),
         "deadline_days": "14", "days_paid_after_order": str(rng.choice([0, 13, 14, 15, 61, 400])),
         "simple_interest_rate": rate()}
    return {"claim": c}, lambda: outstanding_arbitration_costs(c)


def c_38_19():
    claimed = money()
    buckets = {"Mechanically_disposed": (False, "rejected_unspecific"),
               "Held_to_zero": (True, "rejected_on_evidence"),
               "Deterministic_reduction": (True, "accepted_with_named_amount"),
               "Requires_human_judgment": (True, "requires_human_judgment")}
    catala, python = [], []
    for i in range(rng.randint(0, 4)):
        bucket = rng.choice(list(buckets))
        amount = str(round(rng.uniform(0, 300_000), 2))
        catala.append({"objection_no": i, "bucket": bucket, "named_amount_aed": amount})
        specific, finding = buckets[bucket]
        python.append({"label": str(i), "names_specific_line_item": specific,
                       "factual_finding": finding, "named_amount_aed": amount})

    def run():
        out = indemnity_basis_review({"claimed_aed": claimed, "objections": python})
        shared = {k: out[k] for k in (
            "deterministic_reductions_aed", "requires_human_judgment")}
        shared["residual_upper_aed"] = Decimal(claimed) - out["deterministic_reductions_aed"]
        if out["deterministic_award_aed"] is not None:
            shared["residual_lower_aed"] = out["deterministic_award_aed"]
        return shared
    return {"claim_aed": claimed, "objections": catala}, run


def c_disclosure():
    def found(names, key):
        rows = [{key: n, "made_out": rng.random() < 0.85} for n in names]
        if rng.random() < 0.2:
            rows.pop()                       # an element never addressed
        return rows
    nph = found(NPH_REQUIRED_ELEMENTS, "element")
    bt = found(BT_REQUIRED_ELEMENTS, "element")
    rdc = found(RDC_REQUIRED_CONDITIONS, "rdc_condition")
    return ({"nph_findings": nph, "bt_findings": bt, "rdc_findings": rdc},
            lambda: third_party_disclosure_gates(nph, bt, rdc))


def c_admissions():
    adm = [{"item_no": i, "admitted_aed": money()} for i in range(rng.randint(0, 3))]
    ctr = [{"item_no": i, "proven_aed": money()} for i in range(rng.randint(0, 3))]
    return ({"admitted_items": adm, "counterclaim_items": ctr},
            lambda: admissions_and_set_off(adm, ctr))


def c_summary():
    a = {"no_realistic_prospect": flag(), "no_compelling_reason": flag()}
    return {"application": a}, lambda: summary_judgment_test(a)


def c_adgm():
    g = grounds(["S62_a_iii_NaturalJustice", "S62_a_iv_OutsideScope", "S62_b_ii_PublicPolicy"])
    barred = rng.random() < 0.25
    return ({"grounds": g, "s58_was_or_could_have_been_available": barred},
            lambda: adgm_recognition(g, barred))


def c_adgm_adjourn():
    i = adjournment()
    return {"inputs": i}, lambda: adgm_s62_2_adjournment(i)


def c_wood():
    e = {"clauses_unambiguously_aligned": rng.random() < 0.3,
         "common_sense_supports_one_reading": flag(),
         "factual_matrix_signal": rng.choice(["Supports", "Silent", "Contradicts"])}
    return {"evidence": e}, lambda: wood_v_capita(e)


def c_ladd():
    names = ["ReasonableDiligence", "ImportantInfluence", "PresumablyCredible"]
    if rng.random() < 0.2:
        names[rng.randrange(3)] = rng.choice(names)   # maybe a repeated limb
    if rng.random() < 0.1:
        names.pop()
    rows = [(n, rng.random() < 0.75) for n in names]

    def run():
        out = ladd_marshall_test([{"label": n, "satisfied": s} for n, s in rows])
        shared = {"evidence_admissible": out["new_evidence_admissible"],
                  "n_prongs_satisfied": sum(s for _, s in rows)}
        if out["first_failing_prong"]:      # meaningless when admissible
            shared["first_failing_prong"] = out["first_failing_prong"]
        return shared
    return {"prongs": [{"prong": n, "satisfied": s} for n, s in rows]}, run


def c_iaa():
    g = grounds(["S31_2_c_NaturalJustice", "S31_2_d_OutsideScope", "S31_4_b_PublicPolicy"])

    def run():
        out = iaa_s31_disposition(g)
        return {k: v for k, v in out.items() if "paragraphs" not in k and k != "n_paras_excised"}
    return {"grounds": g}, run


def c_dkt():
    d = dkt()
    return {"conditions": d}, lambda: {"challenge_succeeds": dkt_v_dku_challenge(d)}


def c_infra():
    d, outcome = dkt(), rng.choice(OUTCOMES)
    return ({"conditions": d, "court_outcome_on_31_2_c": outcome},
            lambda: iaa_s31_2_c_infra_petita(d, outcome))


def c_iaa_adjourn():
    i = adjournment()
    return {"inputs": i}, lambda: iaa_s31_5_adjournment(i)


def c_caparo():
    f = {"is_established_category": rng.random() < 0.3}
    f.update({k: rng.random() < 0.75 for k in (
        "harm_reasonably_foreseeable", "sufficient_proximity",
        "fair_just_reasonable_to_impose")})
    return {"facts": f}, lambda: caparo_test(f)


def c_art_390():
    c = {"uncapped_amount_aed": money(), "contract_value_aed": money(), "contract_cap_rate": rate(),
         "contract_caps_ld": flag(), "court_asked_to_vary_under_390_2": flag(),
         "court_finds_grossly_disproportionate": flag()}
    return {"claim": c}, lambda: article_390_cap(c)


CASES = {
    ("difc_rdc_part_38", "StandardBasisAssessment"): c_part_38,
    ("difc_practice_direction_4_2017", "OutstandingArbitrationCosts"): c_pd4,
    ("difc_rdc_38_19_indemnity", "IndemnityBasisReview"): c_38_19,
    ("difc_third_party_disclosure", "ThirdPartyDisclosureGates"): c_disclosure,
    ("adgm_cpr_admissions", "AdmissionsAndSetOff"): c_admissions,
    ("adgm_cpr_summary_judgment", "SummaryJudgmentTest"): c_summary,
    ("adgm_arbitration_regulations_2015", "ADGMRecognition"): c_adgm,
    ("adgm_arbitration_regulations_2015", "ADGM_S62_2_Adjournment"): c_adgm_adjourn,
    ("english_contract_interpretation", "WoodVCapita"): c_wood,
    ("ladd_v_marshall", "LaddMarshallTest"): c_ladd,
    ("sg_iaa_s_31", "IAA_S31_Refusal"): c_iaa,
    ("sg_iaa_s_31", "DKTvDKUChallenge"): c_dkt,
    ("sg_iaa_s_31", "IAA_S31_2_c_InfraPetita"): c_infra,
    ("sg_iaa_s_31", "IAA_S31_5_Adjournment"): c_iaa_adjourn,
    ("caparo_three_stage_test", "CaparoTest"): c_caparo,
    ("uae_civil_code_art_390", "Article390Cap"): c_art_390,
}


def same(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float, Decimal)) and isinstance(b, (int, float, Decimal)):
        return abs(Decimal(str(a)) - Decimal(str(b))) <= Decimal("0.001")
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    return a == b


def compare(catala, python):
    """Problems between two results; a result is a dict or an exception."""
    c_bad, p_bad = isinstance(catala, Exception), isinstance(python, Exception)
    if c_bad and p_bad:
        return []
    if c_bad or p_bad:
        who, err = ("Catala", catala) if c_bad else ("Python", python)
        return [f"only {who} rejects: {str(err)[-300:]}"]
    unknown = sorted(set(python) - set(catala))
    if unknown:
        return [f"Python returns fields Catala does not: {unknown}"]
    return [f"{k}: Catala {catala[k]!r}, Python {python[k]!r}"
            for k in python if not same(catala[k], python[k])]


def run_case(job):
    (module, scope), inputs, thunk = job
    try:
        out = run_scope(RULES / f"{module}.catala_en", scope, inputs)
        value = next(iter(out.values()))
        catala = value if isinstance(value, dict) else out
    except ValueError as e:
        if "ssertion" not in str(e):        # a crash is not a refusal
            return job, "error", [f"Catala failed without an assertion: {str(e)[-300:]}"]
        catala = e
    try:
        python = thunk()
    except ValueError as e:
        python = e
    kind = "rejected" if isinstance(catala, Exception) else "computed"
    return job, kind, compare(catala, python)


def self_test():
    """The comparison must be able to fail, or a green run means nothing."""
    base = {"x": 1.0, "ok": True}
    assert compare(base, {"x": Decimal("1.0"), "ok": True}) == []
    assert compare(base, {"x": Decimal("1.01"), "ok": True})
    assert compare(base, {"x": Decimal("1.0"), "ok": False})
    assert compare({"n": 1}, {"n": True})
    assert compare(base, {"y": 1})
    assert compare(ValueError("a"), base) and compare(base, ValueError("a"))


def main():
    self_test()
    if not find_catala():
        sys.exit("catala not found; see rules/_catala.py")
    declared = {(p.stem, s) for p in RULES.glob("*.catala_en")
                for s in re.findall(r"^declaration scope (\w+)", p.read_text(), re.M)}
    if declared != set(CASES):
        sys.exit(f"scopes without a differential case: {sorted(declared - set(CASES))}; "
                 f"cases without a scope: {sorted(set(CASES) - declared)}")

    jobs = [(key, *make()) for key, make in CASES.items() for _ in range(TRIALS)]
    with ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
        results = list(pool.map(run_case, jobs))

    failures = 0
    for key in CASES:
        mine = [r for r in results if r[0][0] == key]
        computed = sum(1 for r in mine if r[1] == "computed")
        bad = [r for r in mine if r[2]]
        if not computed:
            bad.append((mine[0][0], "none", ["no input was accepted, so nothing was compared"]))
        print(f"  {'FAIL' if bad else 'ok  '} {key[0]}/{key[1]}: "
              f"{computed} computed, {len(mine) - computed} rejected by both")
        for job, _, problems in bad[:3]:
            print(f"       inputs {job[1]}\n       " + "\n       ".join(problems))
        failures += len(bad)
    if failures:
        sys.exit(f"\nFAIL: Catala and Python disagree on {failures} case(s)")
    print(f"\ndifferential tests: Catala and Python agree on {len(results)} cases")


if __name__ == "__main__":
    main()
