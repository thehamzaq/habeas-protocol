# Inter-rater reliability (IRR) exercise

A Cohen's κ check on a stratified 20-judgment subsample of the corpus,
with an independent human as the second coder. **Not yet run: there is
no Coder B.** Coder A's grades are the LLM scores in
`data/judgments.json`, from the logged run of 2026-12-23 (Claude Sonnet
5.6; see `GRADING_SPEC.md`). Coder B is a qualified independent human reviewer;
LLM-as-Coder-B is excluded by design (see "Why a second LLM is not
enough" below).

**Scope.** The sample is drawn from all 186 entries: 7 DIFC, 7 ADGM and
6 SICC, spread across claim types. It was redrawn on 2026-12-24, after one
model run had scored every entry; the earlier sample had no SICC. The κ
speaks to agreement between the model and one human. Twenty judgments are
enough to find a primitive the model misreads, and too few to compare
courts.

## Files

| File                          | Role                                                    |
|-------------------------------|---------------------------------------------------------|
| `sample.json`                 | 20 case_no's selected (stratified, seed=42)             |
| `coder_a.json`                | Coder A scores, lifted from `data/judgments.json`       |
| `coder_b.template.json`       | Blank template for Coder B (independent human reviewer) |
| `coder_b.json`                | (TO BE PROVIDED) Coder B's completed scoring            |
| `results.md`                  | (generated) per-primitive κ + 95% CI + interpretation   |

## Protocol

1. **Select.** `python3 scripts/select_irr_sample.py`, already run: 20
   judgments, stratified by tribunal and then claim type, seed=42. It
   refuses to overwrite the sample without `--force`.
2. **Brief Coder B.** Independent reviewer reads `data/primitives.json`
   (the v0.2 rubric) and the 20 judgments at the URLs in
   `coder_b.template.json`. Reviewer records scores and rationale per
   primitive. Reviewer must be:
   - independent of Maxim Labs (no involvement in v0.1 / v0.2 design)
   - qualified in the relevant law (UAE counsel or a common-law academic)
   - **NOT an LLM**: LLM-as-second-coder is not valid IRR (training-data
     overlap with Coder A's reasoning, lack of accountability).
3. **Score.** `python3 scripts/score_irr.py` reads `coder_b.json`,
   computes per-primitive Cohen's κ + bootstrap 95% CI, writes
   `results.md`.
4. **Adjudicate disagreements.** Where κ < 0.7 or specific cells differ
   by ≥ 1, hold a brief adjudication call between coders. Record the
   adjudicated resolution in `data/irr/adjudication.md`. The
   adjudication notes are themselves part of the protocol; they show
   where the rubric is ambiguous.

## Target

κ ≥ 0.7 per primitive (substantial agreement). Cells below 0.7 indicate
rubric ambiguity that must be addressed before publication. PR3
(rule-bind: specific clause + version) and PR6 (enforcement bridge) are
the cells most likely to show disagreement, given the inherent
judgement involved.

## Why a second LLM is not enough

An LLM re-scoring the sample would tend to agree with Coder A because it
shares the same training data and the same framing from the prompt. The κ would
look high but would not measure what the reviewer cares about: whether
*humans*, applying the rubric in good faith, agree.

If hiring a qualified counsel is impractical in the near term, an
acceptable (weaker) alternative is:

- a published-academic with common-law commercial-court expertise but
  no project relationship; or
- a paralegal or trainee at a DIFC/ADGM firm under named partner
  supervision.

In either case the coder's identity and credentials must appear in
`results.md` for transparency.
