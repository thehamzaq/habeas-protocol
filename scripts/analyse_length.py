#!/usr/bin/env python3
"""How much of the gap between the courts goes with the length of the text?

Writes data/robustness/length.json. Exploratory: decided on after the scores
were known, so it is not part of the analysis plan (PREREGISTRATION.md section 6).

Model: score = court + b * length. The fitted gap between two courts is their
raw gap minus b times the difference in mean length, where b is the pooled
slope inside courts. Length is the character count of the text the model read,
taken from the run log. No API calls.
"""
import json
import math
import random
from pathlib import Path
from statistics import mean, median

from _files import write_json_atomic
from analyse_robustness import TRIB_SHORT, load_judgments, per_judgment_mean
from external_correlate import spearman_rank_corr

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "robustness" / "length.json"
SEED = 20260505
RESAMPLES = 10_000
BANDS = [0, 9_000, 25_000, 60_000, 1_000_000]
PAIRS = [("ADGM", "DIFC"), ("SICC", "ADGM"), ("SICC", "DIFC")]


def rho(xs, ys):
    return round(spearman_rank_corr(xs, ys)[0], 4)


def bands(chars, scores):
    """Mean score per court for texts of similar length. No model involved."""
    rows = []
    for low, high in zip(BANDS, BANDS[1:]):
        row = {"from": low, "below": high}
        for c in chars:
            got = [y for x, y in zip(chars[c], scores[c]) if low <= x < high]
            row[c] = {"n": len(got), "mean": round(mean(got), 4) if got else None}
        rows.append(row)
    return rows


def adjusted_gaps(courts):
    """{court: [(length, score)]} -> (slope, {pair: gap at equal length})."""
    centre = {c: (mean([x for x, _ in rows]), mean([y for _, y in rows])) for c, rows in courts.items()}
    sxy = sum((x - centre[c][0]) * (y - centre[c][1]) for c, rows in courts.items() for x, y in rows)
    sxx = sum((x - centre[c][0]) ** 2 for c, rows in courts.items() for x, _ in rows)
    slope = sxy / sxx
    return slope, {
        f"{a}_minus_{b}": (centre[a][1] - centre[b][1]) - slope * (centre[a][0] - centre[b][0])
        for a, b in PAIRS
    }


def analyse(courts):
    slope, gaps = adjusted_gaps(courts)
    rng = random.Random(SEED)
    draws = [adjusted_gaps({c: rng.choices(rows, k=len(rows)) for c, rows in courts.items()})
             for _ in range(RESAMPLES)]

    def interval(values):
        values = sorted(values)
        return [round(values[int(0.025 * RESAMPLES)], 4), round(values[int(0.975 * RESAMPLES) - 1], 4)]

    return {
        "slope": round(slope, 4),
        "slope_ci": interval([s for s, _ in draws]),
        "gaps": {p: {"delta": round(g, 4), "ci": interval([d[p] for _, d in draws])} for p, g in gaps.items()},
    }


def main():
    chars, scores = {}, {}
    for j in load_judgments():
        court = TRIB_SHORT[j["tribunal"]]
        log = json.loads((ROOT / j["coding"]["run_log"]).read_text())
        chars.setdefault(court, []).append(log["source_chars"])
        scores.setdefault(court, []).append(per_judgment_mean(j))

    everything = sorted(x for xs in chars.values() for x in xs)
    rank = {x: i / len(everything) for i, x in enumerate(everything)}
    courts = lambda f: {c: [(f(x), y) for x, y in zip(chars[c], scores[c])] for c in chars}
    out = {
        "note": "Exploratory, chosen after the scores were known. Length may be a cause of the gaps or a sign of the kind of ruling.",
        "median_chars": {c: median(xs) for c, xs in chars.items()},
        "spearman_score_length": {
            "all": rho([x for c in chars for x in chars[c]], [y for c in chars for y in scores[c]]),
            **{c: rho(chars[c], scores[c]) for c in chars},
        },
        "unadjusted_gaps": {f"{a}_minus_{b}": round(mean(scores[a]) - mean(scores[b]), 4) for a, b in PAIRS},
        "bands": bands(chars, scores),
        "log10_length": analyse(courts(math.log10)),
        "rank_of_length": analyse(courts(rank.__getitem__)),
        "resamples": RESAMPLES,
        "seed": SEED,
    }
    write_json_atomic(OUT, out)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
