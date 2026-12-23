#!/usr/bin/env python3
"""Bootstrap 95% confidence intervals on per-tribunal composite means.

Reads data/judgments.json. For each tribunal computes the per-judgment
composite mean (mean of PR1..PR6) and a 10000-resample bootstrap 95% CI
on the mean of those means. Also computes pairwise difference CIs to
support claims like "ADGM > DIFC".

Output: a markdown table on stdout + a json file at
data/bootstrap_ci.json so the dashboard / paper builds can pick it up.
"""
from __future__ import annotations
import json
import random
import statistics
from pathlib import Path

from _files import write_json_atomic

ROOT = Path(__file__).resolve().parent.parent
JUDGMENTS = ROOT / "data" / "judgments.json"
OUTPUT_JSON = ROOT / "data" / "bootstrap_ci.json"

N_RESAMPLES = 10000
ALPHA = 0.05
SEED = 20260505


def composite_mean(scores: dict) -> float:
    keys = ("PR1", "PR2", "PR3", "PR4", "PR5", "PR6")
    vals = [scores[k] for k in keys]
    return sum(vals) / len(vals)


def bootstrap_mean_ci(values, n_resamples=N_RESAMPLES, alpha=ALPHA, rng=None):
    rng = rng or random.Random(SEED)
    n = len(values)
    means = []
    for _ in range(n_resamples):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    lo = means[int((alpha / 2) * n_resamples)]
    hi = means[int((1 - alpha / 2) * n_resamples) - 1]
    return statistics.mean(values), lo, hi


def bootstrap_diff_ci(a, b, n_resamples=N_RESAMPLES, alpha=ALPHA, rng=None):
    rng = rng or random.Random(SEED + 1)
    na, nb = len(a), len(b)
    diffs = []
    for _ in range(n_resamples):
        ma = sum(a[rng.randrange(na)] for _ in range(na)) / na
        mb = sum(b[rng.randrange(nb)] for _ in range(nb)) / nb
        diffs.append(ma - mb)
    diffs.sort()
    lo = diffs[int((alpha / 2) * n_resamples)]
    hi = diffs[int((1 - alpha / 2) * n_resamples) - 1]
    point = statistics.mean(a) - statistics.mean(b)
    return point, lo, hi


INTERPRETATION = (
    "One model scored every entry, so the court means share a grader. They are still not a "
    "ranking of the courts: the mix of case types differs between courts, the grader saw which "
    "court each ruling came from, and no person has checked the scores. These are case-resampling "
    "(ordinary nonparametric bootstrap) intervals: judgments are resampled with replacement within "
    "each tribunal. They describe how much each mean moves with which cases are in the sample. "
    "They do not capture grader error, and they are not population intervals: the entries are a "
    "convenience sample assembled by the procedures documented in data/sources.md, not a random "
    "draw from a defined population of judgments."
)


def main():
    judgments = json.loads(JUDGMENTS.read_text())
    by_tribunal: dict[str, list[float]] = {}
    for j in judgments:
        scores = j.get("primitive_scores_v02")
        if not scores:
            continue
        try:
            cm = composite_mean(scores)
        except (KeyError, TypeError):
            continue
        by_tribunal.setdefault(j["tribunal"], []).append(cm)

    results = {}
    print("\n## Per-tribunal composite means with bootstrap 95% CI")
    print()
    print("| Tribunal | n | mean | 95% CI |")
    print("|---|---:|---:|:---|")
    short = {
        "DIFC Courts": "DIFC",
        "ADGM Courts": "ADGM",
        "Singapore International Commercial Court": "SICC",
    }
    for trib in ("DIFC Courts", "ADGM Courts",
                 "Singapore International Commercial Court"):
        vals = by_tribunal.get(trib, [])
        if not vals:
            continue
        m, lo, hi = bootstrap_mean_ci(vals)
        results[short[trib]] = {
            "n": len(vals),
            "mean": round(m, 4),
            "ci_lo": round(lo, 4),
            "ci_hi": round(hi, 4),
        }
        print(f"| {short[trib]} | {len(vals)} | {m:.2f} | "
              f"[{lo:.2f}, {hi:.2f}] |")

    print("\n## Pairwise difference CIs (a − b)")
    print()
    print("| Pair | Δ | 95% CI | Significant? |")
    print("|---|---:|:---|:---:|")
    pairs = [
        ("ADGM Courts", "DIFC Courts"),
        ("ADGM Courts", "Singapore International Commercial Court"),
        ("Singapore International Commercial Court", "DIFC Courts"),
    ]
    diffs_out = {}
    for a, b in pairs:
        va, vb = by_tribunal[a], by_tribunal[b]
        d, lo, hi = bootstrap_diff_ci(va, vb)
        sig = "yes" if (lo > 0 or hi < 0) else "no"
        diffs_out[f"{short[a]}_minus_{short[b]}"] = {
            "delta": round(d, 4),
            "ci_lo": round(lo, 4),
            "ci_hi": round(hi, 4),
            "significant_at_0_05": sig == "yes",
        }
        print(f"| {short[a]} − {short[b]} | {d:+.3f} | "
              f"[{lo:+.3f}, {hi:+.3f}] | {sig} |")

    # Costs rulings only: the one case type with enough entries in two courts.
    costs = {t: [composite_mean(j["primitive_scores_v02"]) for j in judgments
                 if j["tribunal"] == t and j["claim_type"] == "costs_assessment"]
             for t in short}
    costs_out = {}
    for t in ("DIFC Courts", "Singapore International Commercial Court"):
        m, lo, hi = bootstrap_mean_ci(costs[t])
        costs_out[short[t]] = {"n": len(costs[t]), "mean": round(m, 4),
                               "ci_lo": round(lo, 4), "ci_hi": round(hi, 4)}
    d, lo, hi = bootstrap_diff_ci(costs["Singapore International Commercial Court"],
                                  costs["DIFC Courts"])
    costs_out["SICC_minus_DIFC"] = {"delta": round(d, 4), "ci_lo": round(lo, 4),
                                    "ci_hi": round(hi, 4)}
    costs_out["note"] = f"ADGM has {len(costs['ADGM Courts'])} costs rulings, too few to use."
    print(f"\n## Costs rulings only\n\n{json.dumps(costs_out, indent=2)}")

    write_json_atomic(OUTPUT_JSON, {
        "interpretation": INTERPRETATION,
        "n_resamples": N_RESAMPLES,
        "alpha": ALPHA,
        "seed": SEED,
        "tribunals": results,
        "pairwise_differences": diffs_out,
        "costs_rulings_only": costs_out,
    }, newline=True)
    print(f"\nWrote {OUTPUT_JSON.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
