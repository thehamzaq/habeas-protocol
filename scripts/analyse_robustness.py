#!/usr/bin/env python3
"""Static robustness analyses on data/judgments.json + data/falsification_set.json.

Produces:
  - data/robustness/lopo.json          (leave-one-primitive-out)
  - data/robustness/loto.json          (leave-one-tribunal-out, falsification disc.)
  - data/robustness/threshold.json     (1->0 / 1->2 score-collapse sensitivity)
  - data/robustness/grader_comparison.json (same judgments, two graders: stop rule S1)
  - data/robustness/primitive_means.json   (mean per primitive, per tribunal)
  - data/robustness/ordering.json          (tribunal order per variant: stop rule S6)
  - data/robustness/per_ruling_only.json   (means on the six per-ruling primitives)
  - data/robustness/adversarial_sample.json (lowest-scoring rulings per tribunal)
  - data/robustness/SUMMARY.md         (human-readable summary table)

All numbers come from the scored corpus. No API calls are made.
"""
import json
import statistics
from pathlib import Path
from collections import defaultdict

from _files import write_json_atomic, write_text_atomic
from perturbation_test_retest import cohens_kappa_weighted

ROOT = Path(__file__).resolve().parent.parent
JUDGMENTS = ROOT / "data" / "judgments.json"
FALSIFICATION = ROOT / "data" / "falsification_set.json"
PRIMITIVES = ROOT / "data" / "primitives.json"
OUT_DIR = ROOT / "data" / "robustness"
OUT_DIR.mkdir(exist_ok=True)

PRIM_KEYS = ["PR1", "PR2", "PR3", "PR4", "PR5", "PR6"]
TRIBUNALS = ["DIFC Courts", "ADGM Courts", "Singapore International Commercial Court"]
TRIB_SHORT = {
    "DIFC Courts": "DIFC",
    "ADGM Courts": "ADGM",
    "Singapore International Commercial Court": "SICC",
}


def load_judgments():
    return json.loads(JUDGMENTS.read_text())


def load_falsification():
    raw = json.loads(FALSIFICATION.read_text())
    # The file has a wrapper { ..., "entries": [...] }; we want the entries list.
    if isinstance(raw, dict) and "entries" in raw:
        return raw["entries"]
    return raw


def per_judgment_mean(j, prims=PRIM_KEYS):
    s = j.get("primitive_scores_v02") or {}
    vals = [s[k] for k in prims if k in s and s[k] is not None]
    return statistics.mean(vals) if vals else None


def per_judgment_mean_collapsed(j, mode, prims=PRIM_KEYS):
    """mode: 'down' collapses 1->0; 'up' collapses 1->2; 'identity' is original."""
    s = j.get("primitive_scores_v02") or {}
    out = []
    for k in prims:
        v = s.get(k)
        if v is None:
            continue
        if mode == "down":
            v = 0 if v == 1 else v
        elif mode == "up":
            v = 2 if v == 1 else v
        out.append(v)
    return statistics.mean(out) if out else None


# ---------- 1. LOPO (leave-one-primitive-out) ----------
def lopo(judgments):
    out = {"description": "Leave-one-primitive-out: tribunal means with each PR dropped",
           "tribunals": {}}
    for trib in TRIBUNALS:
        rows = [j for j in judgments if j.get("tribunal") == trib]
        per_tribunal = {"all_six": None, "drop_each": {}}
        per_tribunal["n"] = len(rows)
        # All six
        means = [per_judgment_mean(j, PRIM_KEYS) for j in rows]
        means = [m for m in means if m is not None]
        per_tribunal["all_six"] = round(statistics.mean(means), 4) if means else None
        # Drop each
        for k in PRIM_KEYS:
            other = [p for p in PRIM_KEYS if p != k]
            ms = [per_judgment_mean(j, other) for j in rows]
            ms = [m for m in ms if m is not None]
            per_tribunal["drop_each"][f"drop_{k}"] = (
                round(statistics.mean(ms), 4) if ms else None
            )
        # Headline: which primitive is most load-bearing for the saturation?
        # Compare each drop_X mean to all_six and report deltas.
        per_tribunal["delta_from_all_six"] = {
            k: round(per_tribunal["drop_each"][f"drop_{k}"] - per_tribunal["all_six"], 4)
            for k in PRIM_KEYS
            if per_tribunal["drop_each"][f"drop_{k}"] is not None
        }
        out["tribunals"][TRIB_SHORT[trib]] = per_tribunal
    return out


# ---------- 2. LOTO (leave-one-tribunal-out) on falsification discrimination ----------
def loto_falsification(judgments, falsif):
    """For each tribunal-only baseline, recompute the falsification gap."""
    out = {
        "description": "Leave-one-tribunal-out: falsification discrimination using each "
                       "tribunal as the sole 'court' baseline",
        "tribunals": {},
        "falsification_classes": {},
    }
    # Falsification class means
    fclass_scores = defaultdict(list)
    for entry in falsif:
        cls = entry.get("class") or entry.get("instrument_class") or "unknown"
        m = per_judgment_mean(entry, PRIM_KEYS)
        if m is not None:
            fclass_scores[cls].append(m)
    fclass_means = {k: round(statistics.mean(v), 4) for k, v in fclass_scores.items()}
    out["falsification_classes"] = fclass_means

    # Per-tribunal court-baseline + per-class gaps
    for trib in TRIBUNALS:
        rows = [j for j in judgments if j.get("tribunal") == trib]
        means = [per_judgment_mean(j, PRIM_KEYS) for j in rows]
        means = [m for m in means if m is not None]
        court_baseline = round(statistics.mean(means), 4) if means else None
        gaps = {cls: round(court_baseline - m, 4) for cls, m in fclass_means.items()
                if court_baseline is not None}
        out["tribunals"][TRIB_SHORT[trib]] = {
            "n": len(rows),
            "court_baseline_mean": court_baseline,
            "gap_vs_class": gaps,
        }
    return out


# ---------- 3. Threshold sensitivity ----------
def threshold_sensitivity(judgments):
    out = {"description": "Per-tribunal mean under three score-collapse rules: "
                          "identity (0/1/2), 1→0, 1→2",
           "tribunals": {}}
    for trib in TRIBUNALS:
        rows = [j for j in judgments if j.get("tribunal") == trib]
        rec = {"n": len(rows)}
        for mode in ("identity", "down", "up"):
            ms = [per_judgment_mean_collapsed(j, mode, PRIM_KEYS) for j in rows]
            ms = [m for m in ms if m is not None]
            rec[mode] = round(statistics.mean(ms), 4) if ms else None
        rec["delta_down_minus_identity"] = round(rec["down"] - rec["identity"], 4)
        rec["delta_up_minus_identity"] = round(rec["up"] - rec["identity"], 4)
        out["tribunals"][TRIB_SHORT[trib]] = rec
    return out


# ---------- 4. Two graders on the same judgments ----------
S1_OVERALL, S1_PRIMITIVE = 0.20, 0.30


def grader_comparison(judgments):
    """Logged model score against the score it replaced, on the same judgments.

    The first group decides stop rule S1. The others are descriptive.
    """
    def group(coder, *tribunals):
        return [j for j in judgments
                if j["coding"]["superseded_scores"]["coder"] == coder
                and j["tribunal"] in (tribunals or TRIBUNALS)]
    graded, triage = "MaximLabs (heuristic-graded)", "MaximLabs (heuristic-triage)"
    adgm, sicc = "ADGM Courts", "Singapore International Commercial Court"
    groups = {
        "ADGM, regex-graded (S1)": group(graded, adgm),
        "ADGM, regex-triage": group(triage, adgm),
        "SICC, regex-graded": group(graded, sicc),
        "All regex-scored": group(graded) + group(triage),
        "First 39: earlier unlogged model pass": group("MaximLabs (first-pass-claude)"),
    }
    out = {"description": "Logged model scores against the scores they replaced, "
                          "same judgments. 'before' is the replaced score.",
           "s1_limits": {"overall": S1_OVERALL, "any_primitive": S1_PRIMITIVE},
           "groups": {}}
    for name, rows in groups.items():
        pairs = {k: [(j["coding"]["superseded_scores"]["scores"][k],
                      j["primitive_scores_v02"][k]) for j in rows] for k in PRIM_KEYS}
        cells = [p for v in pairs.values() for p in v]
        before, now = zip(*cells)
        shift = {k: statistics.mean(b - a for a, b in v) for k, v in pairs.items()}
        overall = statistics.mean(now) - statistics.mean(before)
        out["groups"][name] = {
            "n": len(rows),
            "before_mean": round(statistics.mean(before), 4),
            "model_mean": round(statistics.mean(now), 4),
            "shift": round(overall, 4),
            "shift_per_primitive": {k: round(v, 4) for k, v in shift.items()},
            "before_per_primitive": {k: round(statistics.mean(a for a, _ in v), 4) for k, v in pairs.items()},
            "exact_agreement": round(sum(a == b for a, b in cells) / len(cells), 4),
            "quadratic_kappa": cohens_kappa_weighted(before, now, power=2),
            "beyond_s1_limits": abs(overall) > S1_OVERALL
                                or any(abs(v) > S1_PRIMITIVE for v in shift.values()),
        }
    return out


# ---------- 5. Per-primitive means ----------
def primitive_means(judgments):
    """Mean of each primitive per court, and how often the text was silent."""
    out = {"description": "Per-court mean of each primitive, and the number of "
                          "rulings the grader called silent (stored as 0)",
           "tribunals": {}}
    for trib in TRIBUNALS:
        rows = [j for j in judgments if j["tribunal"] == trib]
        out["tribunals"][TRIB_SHORT[trib]] = {
            "n": len(rows),
            "mean": {k: round(statistics.mean(j["primitive_scores_v02"][k] for j in rows), 4)
                     for k in PRIM_KEYS},
            "silent": {k: sum(k in j["coding"]["silent_primitives"] for j in rows)
                       for k in PRIM_KEYS},
        }
    return out


# ---------- 6. Does the order of the courts survive? (stop rule S6) ----------
def ordering(results):
    """Order of the three court means under every variant above."""
    def order(means):
        ranked = sorted(means, key=lambda c: round(means[c], 2))
        tied = len({round(m, 2) for m in means.values()}) < len(means)
        return " < ".join(ranked) + (" (tie at 2 dp)" if tied else "")
    lo = results["lopo.json"]["tribunals"]
    th = results["threshold.json"]["tribunals"]
    out = {"headline": order({c: r["all_six"] for c, r in lo.items()})}
    for k in PRIM_KEYS:
        out[f"drop {k}"] = order({c: r["drop_each"][f"drop_{k}"] for c, r in lo.items()})
    out["1 counted as 0"] = order({c: r["down"] for c, r in th.items()})
    out["1 counted as 2"] = order({c: r["up"] for c, r in th.items()})
    return out


# ---------- 7. Adversarial self-sample ----------
def adversarial_sample(judgments, k=3):
    """Find lowest-scoring real ruling per tribunal."""
    out = {"description": "Lowest-scoring rulings per tribunal under v0.2 rubric",
           "tribunals": {}}
    for trib in TRIBUNALS:
        rows = [j for j in judgments if j.get("tribunal") == trib]
        scored = []
        for j in rows:
            m = per_judgment_mean(j, PRIM_KEYS)
            if m is not None:
                scored.append((m, j))
        scored.sort(key=lambda x: x[0])
        bottom = scored[:k]
        out["tribunals"][TRIB_SHORT[trib]] = [
            {
                "case_no": j.get("case_no"),
                "neutral_citation": j.get("neutral_citation"),
                "tribunal": trib,
                "claim_type": j.get("claim_type"),
                "outcome": j.get("outcome"),
                "url": j.get("url"),
                "primitive_scores_v02": j.get("primitive_scores_v02"),
                "mean": round(m, 4),
                "coder": (j.get("coding") or {}).get("coder"),
                "rationale": (j.get("coding") or {}).get("rationale")
                              or (j.get("coding") or {}).get("notes"),
            }
            for m, j in bottom
        ]
    return out


# ---------- 8. Headline saturation under SP1/SP2-excluded mean ----------
def per_ruling_only(judgments):
    """Confirm that the headline saturation finding doesn't depend on SP1/SP2.
    The headline is per-ruling-only by construction (SP1/SP2 are tribunal-level,
    not per-ruling), but we explicitly state this and report the per-ruling mean
    here for clarity."""
    out = {"description": "Per-ruling-only (PR1-PR6) means — SP1/SP2 are architectural "
                          "pre-conditions, scored once per tribunal, not blended into "
                          "the per-ruling mean. This is the headline statistic.",
           "tribunals": {}}
    for trib in TRIBUNALS:
        rows = [j for j in judgments if j.get("tribunal") == trib]
        ms = [per_judgment_mean(j, PRIM_KEYS) for j in rows]
        ms = [m for m in ms if m is not None]
        out["tribunals"][TRIB_SHORT[trib]] = {
            "n": len(rows),
            "per_ruling_mean": round(statistics.mean(ms), 4) if ms else None,
        }
    return out


def main():
    judgments = load_judgments()
    falsif = load_falsification()
    print(f"Loaded {len(judgments)} judgments, {len(falsif)} falsification entries")

    results = {
        "lopo.json": lopo(judgments),
        "loto.json": loto_falsification(judgments, falsif),
        "threshold.json": threshold_sensitivity(judgments),
        "grader_comparison.json": grader_comparison(judgments),
        "primitive_means.json": primitive_means(judgments),
        "adversarial_sample.json": adversarial_sample(judgments, k=3),
        "per_ruling_only.json": per_ruling_only(judgments),
    }

    results["ordering.json"] = ordering(results)

    for name, data in results.items():
        path = OUT_DIR / name
        write_json_atomic(path, data)
        print(f"  wrote {path}")

    # Generate human-readable summary
    md = ["# Static robustness analyses\n",
          f"Generated by `scripts/analyse_robustness.py`. All numbers derived from "
          f"the {len(judgments)} model-scored entries; no API calls.\n"]

    md.append("## 1. Per-ruling-only mean (headline statistic)\n")
    md.append("SP1 and SP2 are architectural pre-conditions, scored once per tribunal. "
              "They do not enter the per-ruling mean; the headline is PR1–PR6 only.\n")
    md.append("| Tribunal | n | Per-ruling mean (PR1–PR6) |")
    md.append("|---|---:|---:|")
    for trib_short, row in results["per_ruling_only.json"]["tribunals"].items():
        md.append(f"| {trib_short} | {row['n']} | {row['per_ruling_mean']:.4f} |")
    md.append("")

    md.append("## 2. Per-primitive means\n")
    md.append("Silent counts are rulings where the grader found nothing on the point; "
              "they are stored as 0.\n")
    md.append("| Tribunal | " + " | ".join(PRIM_KEYS) + " | silent |")
    md.append("|---|" + "---:|" * 6 + "---|")
    for court, row in results["primitive_means.json"]["tribunals"].items():
        silent = ", ".join(f"{k} {n}" for k, n in row["silent"].items() if n) or "none"
        md.append(f"| {court} | " + " | ".join(f"{row['mean'][k]:.2f}" for k in PRIM_KEYS)
                  + f" | {silent} |")
    md.append("")

    md.append("## 3. Two graders on the same judgments (stop rule S1)\n")
    md.append(f"Limits: {S1_OVERALL:.2f} on the overall mean, {S1_PRIMITIVE:.2f} on any primitive. "
              "S1 is decided on the first row; the others are descriptive.\n")
    md.append("| Group | n | before | model | shift | " + " | ".join(PRIM_KEYS)
              + " | exact | quadratic κ | beyond limits |")
    md.append("|---|" + "---:|" * 12 + "---|")
    for name, g in results["grader_comparison.json"]["groups"].items():
        cells = " | ".join(f"{g['shift_per_primitive'][k]:+.2f}" for k in PRIM_KEYS)
        md.append(f"| {name} | {g['n']} | {g['before_mean']:.2f} | {g['model_mean']:.2f} | "
                  f"{g['shift']:+.2f} | {cells} | {g['exact_agreement']:.0%} | "
                  f"{g['quadratic_kappa']:.2f} | {'yes' if g['beyond_s1_limits'] else 'no'} |")
    md.append("")

    md.append("## 4. Leave-one-primitive-out\n")
    md.append("Per-tribunal mean with each primitive dropped. The smallest-magnitude "
              "delta indicates the primitive least load-bearing for the headline.\n")
    md.append("| Tribunal | All six | drop PR1 | drop PR2 | drop PR3 | drop PR4 | drop PR5 | drop PR6 |")
    md.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for trib_short, row in results["lopo.json"]["tribunals"].items():
        d = row["drop_each"]
        cells = " | ".join(f"{d[f'drop_{k}']:.4f}" for k in PRIM_KEYS)
        md.append(f"| {trib_short} | {row['all_six']:.4f} | {cells} |")
    md.append("")

    md.append("## 5. Threshold sensitivity\n")
    md.append("Mean under three score-collapse rules.\n")
    md.append("| Tribunal | identity (0/1/2) | 1→0 | 1→2 |")
    md.append("|---|---:|---:|---:|")
    for trib_short, row in results["threshold.json"]["tribunals"].items():
        md.append(f"| {trib_short} | {row['identity']:.4f} | {row['down']:.4f} | {row['up']:.4f} |")
    md.append("")

    md.append("## 6. Leave-one-tribunal-out (LOTO): falsification discrimination per court baseline\n")
    md.append("For each tribunal alone, the gap from court mean to each falsification class.\n")
    fclasses = list(results["loto.json"]["falsification_classes"].keys())
    md.append("Falsification class means: " +
              ", ".join(f"{c}={v:.4f}" for c, v in results["loto.json"]["falsification_classes"].items()))
    md.append("")
    md.append("| Tribunal | court baseline | " + " | ".join(f"gap vs {c}" for c in fclasses) + " |")
    md.append("|---|---:|" + "|".join(["---:"] * len(fclasses)) + "|")
    for trib_short, row in results["loto.json"]["tribunals"].items():
        cells = " | ".join(f"{row['gap_vs_class'].get(c, 0):.4f}" for c in fclasses)
        md.append(f"| {trib_short} | {row['court_baseline_mean']:.4f} | {cells} |")
    md.append("")

    md.append("## 7. Order of the courts under each variant (stop rule S6)\n")
    md.append("| Variant | Order, lowest first |")
    md.append("|---|---|")
    md += [f"| {k} | {v} |" for k, v in results["ordering.json"].items()]
    md.append("")

    md.append("## 8. Adversarial self-sample (3 lowest-scoring rulings per tribunal)\n")
    for trib_short, items in results["adversarial_sample.json"]["tribunals"].items():
        md.append(f"### {trib_short}")
        md.append("")
        for it in items:
            md.append(f"- **{it.get('case_no') or it.get('neutral_citation') or '(no id)'}**: "
                      f"mean {it['mean']:.4f}, claim_type={it.get('claim_type')}, "
                      f"outcome={it.get('outcome')}, scores={it.get('primitive_scores_v02')}")
        md.append("")

    write_text_atomic(OUT_DIR / "SUMMARY.md", "\n".join(md))
    print(f"  wrote {OUT_DIR / 'SUMMARY.md'}")
    print()
    print("Done.")


if __name__ == "__main__":
    main()
