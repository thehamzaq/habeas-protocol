#!/usr/bin/env python3
"""External correlate of rubric scores against an outside metric (item 22).

Takes the corpus and computes Spearman rank correlation between
the per-judgment v0.2 mean (PR1-PR6) and one or more external metrics
extractable from the same court sites:

  - subsequent_citations: how many distinct other matters in the scraped
    text mention this judgment by neutral citation or case number.
  - was_appealed: whether an appellate judgment in the scraped text
    mentions it.

Matches are digit-bounded, and a document whose own header carries the
judgment's number (the judgment itself, a costs ruling, a second scraped
copy) is not counted. Until December 2026 the count was an unbounded
substring match minus one, which counted a judgment's own copies and
matched "OA 1/2024" inside "OA 1/20245".

A null correlation is NOT a refutation of the rubric. The rubric
measures procedural form / computational legibility; a null vs
citation count would mean the rubric and citation-network centrality
measure different things, which is fine. A positive correlation is a
strong external-validity result. Both outcomes are reported.

Output:
  - data/robustness/external_correlate.json
"""
from __future__ import annotations

import argparse
import json
import random
import re
import statistics
from pathlib import Path

from _files import write_json_atomic

ROOT = Path(__file__).resolve().parent.parent
JUDGMENTS = ROOT / "data" / "judgments.json"
RAW_ROOT = ROOT / "data" / "raw"
OUT = ROOT / "data" / "robustness" / "external_correlate.json"


def per_judgment_mean(j):
    s = j.get("primitive_scores_v02") or {}
    vs = [v for v in s.values() if isinstance(v, int) and 0 <= v <= 2]
    return statistics.mean(vs) if vs else None


# How each court writes its numbers. Every match becomes a (kind, year, number)
# key, so formatting differences do not matter and digits are always bounded.
# Case numbers are only read in the court's own documents: DIFC and Singapore
# both use "CA n/yyyy". Neutral citations are read everywhere.
_CITATION = re.compile(
    r"\[(\d{4})\\?\]\s*(ADGMCFI|ADGMCA|SGHC\(I\)|SGCA\(I\))\s*0*(\d+)", re.I)
_CASE_NO = {
    "ADGM": [re.compile(r"(?<![A-Za-z])(ADGMCFI|ADGMCA|APP)[-\s_]?((?:PCA)?)[-\s_]?(\d{4})[-\s_]?0*(\d{1,3})(?!\d)", re.I)],
    # (?<!HC/) drops General Division applications, which reuse the numbering.
    "SICC": [re.compile(r"(?<!HC/)(?<!\w)(OA|CAS?)\s*0*(\d+)/(\d{4})(?!\d)"),
             re.compile(r"(Originating Application|Civil Appeal)s?\s*(?:Nos?\.?)?\s*0*(\d+)\s+of\s+(\d{4})", re.I)],
    "DIFC": [re.compile(r"(?<!\w)(CFI|CA|ARB|ENF|TCD|SCT|DEC)[-\s]*0*(\d{1,3})\s*[-/]?\s*(20\d{2})(?!\d)", re.I),
             re.compile(r"\[?(20\d{2})\]?[-\s]*DIFC[-\s]*(CFI|CA|ARB|ENF|TCD|SCT|DEC)[-\s]*0*(\d+)", re.I)],
}
_KIND = {"ORIGINATING APPLICATION": "OA", "CIVIL APPEAL": "CA", "CAS": "CA"}
_COURT = {"DIFC Courts": "DIFC", "ADGM Courts": "ADGM",
          "Singapore International Commercial Court": "SICC"}
_SICC_FILE = re.compile(r"(\d{4})_(SGHC|SGCA)I_(\d+)")
HEADER_CHARS = 1500


def ids_in(text, court):
    """Set of (kind, year, number) keys mentioned in text."""
    out = {(m[2].upper(), int(m[1]), int(m[3])) for m in _CITATION.finditer(text)}
    for i, pat in enumerate(_CASE_NO[court]):
        for m in pat.finditer(text):
            if court == "ADGM":
                kind, year, num = m[1] + m[2], m[3], m[4]
            elif court == "DIFC" and i == 1:
                kind, year, num = m[2], m[1], m[3]
            else:
                kind, year, num = m[1], m[3], m[2]
            kind = _KIND.get(kind.upper(), kind.upper())
            out.add((f"{court}:{kind}", int(year), int(num)))
    return out


def entry_ids(entry):
    text = f"{entry.get('case_no') or ''}\n{entry.get('neutral_citation') or ''}"
    ids = ids_in(text, _COURT[entry["tribunal"]])
    # "ADGMCFI-2024-322 + 323": the tail inherits the prefix and year.
    if m := re.search(r"(ADGM\w+)-(\d{4})-\d+ \+ (\d+)$", entry.get("case_no") or ""):
        ids.add((f"ADGM:{m[1]}", int(m[2]), int(m[3])))
    return ids


def load_documents(paths):
    """[(path, all ids, own ids)] for the raw text files."""
    docs = []
    for p in paths:
        parts = p.relative_to(RAW_ROOT).parts
        court = {"adgm": "ADGM", "sicc": "SICC"}.get(parts[0], "DIFC")
        text = p.read_text(errors="replace")
        # DIFC pages open with site navigation; the header starts at "Claim No".
        start = max(text.find("Claim No"), 0) if court == "DIFC" else 0
        own = ids_in(f"{p.stem}\n{text[start:start + HEADER_CHARS]}", court)
        if m := _SICC_FILE.search(p.stem):
            own = {k for k in own if "(" not in k[0]} | {(f"{m[2]}(I)", int(m[1]), int(m[3]))}
        docs.append((p, ids_in(text, court), own))
    return docs


def extract_subsequent_citations(entry, docs):
    """Number of distinct other matters whose documents mention this one.

    A document that carries one of the entry's numbers in its own header is
    the same matter (the judgment, a costs ruling, a second scraped copy) and
    is not counted.
    """
    ids = entry_ids(entry)
    if not ids:
        return None
    citing = [own or {p.stem} for p, mentioned, own in docs
              if mentioned & ids and not own & ids]
    # Group citing documents that share any number into one matter.
    matters = []
    for own in citing:
        merged, rest = set(own), []
        for m in matters:
            if m & merged:
                merged |= m
            else:
                rest.append(m)
        matters = rest + [merged]
    return len(matters)


# Appellate outputs, by filename. Token-anchored: a bare "_ca" substring
# also matches "_Capital" / "_case" and marked first-instance files as
# appellate.
_APPELLATE_FILE = re.compile(
    r"sgca|adgmca|court[_-]of[_-]appeal|(?:^|[_-])ca[_-]", re.I)
_APPELLATE_ENTRY = re.compile(r"SGCA|ADGMCA|Court of Appeal", re.I)


def was_appealed(entry, docs):
    """True if an appellate judgment of another matter mentions this one.

    None for entries that are themselves appellate judgments.
    """
    own = " ".join(str(entry.get(k) or "")
                   for k in ("case_no", "url", "division", "neutral_citation"))
    if _APPELLATE_ENTRY.search(own):
        return None
    ids = entry_ids(entry)
    if not ids:
        return None
    # An appeal carries the first-instance number in its header, so the
    # same-matter exclusion used for citations must not apply here.
    return any(mentioned & ids for p, mentioned, _ in docs
               if _APPELLATE_FILE.search(p.name))


def spearman_rank_corr(xs, ys):
    """Spearman rank correlation: Pearson r on average ranks.

    The 1 - 6*sum(d^2)/(n(n^2-1)) shortcut is only valid without ties.
    Both variables here are heavily tied (a boolean, and a 13-level
    score), and the shortcut reported the wrong sign.
    Returns (rho, n); rho is None if either variable is constant.
    """
    pairs = [(x, y) for x, y in zip(xs, ys)
             if x is not None and y is not None]
    n = len(pairs)
    if n < 4:
        return (None, n)
    rx = _ranks([p[0] for p in pairs])
    ry = _ranks([p[1] for p in pairs])
    mx, my = sum(rx) / n, sum(ry) / n
    sxx = sum((a - mx) ** 2 for a in rx)
    syy = sum((b - my) ** 2 for b in ry)
    if sxx == 0 or syy == 0:
        return (None, n)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    return (round(cov / (sxx * syy) ** 0.5, 4), n)


def _ranks(values):
    """Average-rank ranks."""
    indexed = sorted(enumerate(values), key=lambda p: p[1])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(indexed):
        j = i
        while j + 1 < len(indexed) and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg
        i = j + 1
    return ranks


def within_tribunal_p(rubric, xs, tribunals, trials=2000):
    """Two-sided permutation p-value, shuffling the metric inside each court.

    The courts differ in both score and citation volume, so a pooled rho can
    come from court membership alone. Shuffling within courts removes that.
    """
    pts = [(r, x, t) for r, x, t in zip(rubric, xs, tribunals)
           if r is not None and x is not None]
    scores = [p[0] for p in pts]
    observed, _ = spearman_rank_corr(scores, [p[1] for p in pts])
    if observed is None:
        return None
    groups = {}
    for i, p in enumerate(pts):
        groups.setdefault(p[2], []).append(i)
    rng, hits = random.Random(188), 0
    for _ in range(trials):
        ys = [p[1] for p in pts]
        for idx in groups.values():
            vals = [ys[i] for i in idx]
            rng.shuffle(vals)
            for i, v in zip(idx, vals):
                ys[i] = v
        rho, _ = spearman_rank_corr(scores, ys)
        hits += abs(rho) >= abs(observed)
    return round((hits + 1) / (trials + 1), 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--metrics", nargs="*",
                    default=["subsequent_citations", "was_appealed"])
    args = ap.parse_args()

    judgments = json.loads(JUDGMENTS.read_text())
    print(f"Loaded {len(judgments)} judgments")

    # Index raw text files
    text_files = sorted(RAW_ROOT.rglob("*.txt")) if RAW_ROOT.exists() else []
    if not text_files:
        raise SystemExit(
            f"No raw text under {RAW_ROOT}. This analysis needs the scraped "
            "corpus (gitignored); run scripts/fetch_*.py first. Refusing to "
            "overwrite the result file with all-zero metrics.")
    print(f"Indexed {len(text_files)} raw text files for citation/appeal scan")
    docs = load_documents(text_files)

    rows = []
    for entry in judgments:
        rec = {
            "case_no": entry.get("case_no"),
            "tribunal": entry.get("tribunal"),
            "rubric_mean": per_judgment_mean(entry),
        }
        if "subsequent_citations" in args.metrics:
            rec["subsequent_citations"] = extract_subsequent_citations(
                entry, docs)
        if "was_appealed" in args.metrics:
            rec["was_appealed"] = was_appealed(entry, docs)
        rows.append(rec)

    # Spearman rho per metric
    out = {"per_metric": {}, "n": len(rows)}
    rubric = [r["rubric_mean"] for r in rows]
    for metric in args.metrics:
        if metric == "was_appealed":
            xs = [(1 if r.get(metric) else 0) if r.get(metric) is not None else None
                  for r in rows]
        else:
            xs = [r.get(metric) for r in rows]
        rho, n = spearman_rank_corr(rubric, xs)
        out["per_metric"][metric] = {
            "n_pairs": n,
            "spearman_rho": rho,
            "p_within_tribunal": within_tribunal_p(
                rubric, xs, [r["tribunal"] for r in rows]),
        }

    out["rows"] = rows
    OUT.parent.mkdir(exist_ok=True)
    write_json_atomic(OUT, out)
    print(f"Wrote {OUT}")
    for metric, rec in out["per_metric"].items():
        print(f"  {metric}: n={rec['n_pairs']}, rho={rec['spearman_rho']}, "
              f"p (within tribunal)={rec['p_within_tribunal']}")


if __name__ == "__main__":
    main()
