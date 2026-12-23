# Analysis plan and stop rules: Habeas Protocol v0.2 corpus analyses

> **Status, added 2026-10-05 (see §6).** This file was first titled
> "Pre-registration". That label holds for only part of it. The file
> and the first results of the static analyses (H1, H6, H8) entered the
> repository in the same commit (`8f24a0c`, 2026-05-07), so for those
> three the record cannot show that the hypotheses came first, and they
> should be read as an analysis plan published with its results. The
> API-dependent analyses (H2, H3, H4, H5, H7) had not been run when
> this file was committed and have not been run since, so for those
> five the stop rules below do precede any result. Nothing here is
> timestamped by a third party; the only evidence of ordering is the
> git history. The filename is kept so existing references resolve.

**Plan committed:** 2026-05-07
**Author:** Hamza Qureshi (Maxim Labs)
**Repository:** https://github.com/thehamzaq/habeas-protocol
**Last committed SHA before pre-registration:** `6a77bdb` (`fix CI: deterministic rule schemas + drop decks`). The commit immediately following this file's addition pins the pre-registration to a specific repo state; any subsequent changes to the analysis pipeline must be appended to §6 (Amendments) below with a date and rationale rather than edited into §1–§5 in place.

This document records the analysis pipeline and stop rules committed
*before* the §4.6–§4.12 robustness checks of `paper.md` are run.
The intent is to make the empirical claims confirmatory rather than
exploratory: any result that fails its pre-registered stop rule is
reported in `paper.md` §11 (Negative results) as a failure of that
stop rule, not omitted.

A reviewer comparing this document to the eventual results should be
able to verify that:
1. The hypotheses were stated before the data was collected.
2. The stop rules were specified with concrete numerical thresholds
   that could not be moved post-hoc.
3. Any post-pre-registration changes to the analysis are themselves
   logged in this document with a date and rationale.

## 1. Hypotheses

### H1 — Grader-type stability within ADGM
**Claim:** Within ADGM (the only tribunal where both LLM and regex
grader types are represented), the per-tribunal mean is stable across
grader types to within 0.20 on the overall mean and to within 0.30 on
any single primitive.

**Stop rule (S1):** If the LLM-graded ADGM mean (n=7) and the regex
heuristic-graded ADGM mean (n=53) differ by more than 0.20 on the
overall, or by more than 0.30 on any single primitive, the difference
is reported as a grader-type effect and the headline ADGM mean is
re-reported per grader type rather than pooled.

**Power caveat:** n=7 LLM-graded entries against n=53 regex-graded
entries is structurally underpowered to detect small grader-type
effects; the 0.30 per-primitive threshold is generous. The
comparison is reported as evidence consistent with grader-type
stability, not as proof of it. A more demanding test would re-grade
a stratified subset of the n=53 regex-graded entries with the LLM
grader (or vice versa) under matched conditions; this is open work.

### H2 — Test-retest stability of the LLM grader
**Claim:** The LLM grader produces stable scores under repeated
invocation: per-primitive exact-match agreement ≥ 80% and
weighted Cohen's κ ≥ 0.6 between original and re-run scores.

**Stop rule (S2):** If exact-match agreement is below 80% on any
primitive, that primitive is reported as unstable and excluded from
the headline mean. If weighted κ is below 0.6 on any primitive, that
primitive is flagged for additional disclosure.

### H3 — Tribunal-blind robustness
**Claim:** The LLM grader produces stable scores when tribunal
identifiers (tribunal name, neutral citation, judge, caption) are
stripped from the input.

**Stop rule (S3):** If grading with tribunal identity stripped
produces a > 0.20 mean shift on any tribunal mean, the headline is
re-reported as identity-sensitive and the tribunal-blind result
becomes the headline.

### H4 — Model-size robustness
**Claim:** Per-primitive scores are stable across Claude model sizes
(Opus, Sonnet, Haiku) under identical prompt.

**Stop rule (S4):** If model-size perturbation produces a > 0.30 mean
shift on any primitive (Opus minus Haiku), that primitive is flagged
as model-dependent.

### H5 — Prompt-rephrase robustness
**Claim:** Per-primitive scores are stable when the rubric prompt is
rewritten with different ordering and examples but the same criteria.

**Stop rule (S5):** If the rephrased prompt produces a > 0.20 mean
shift on any primitive, that primitive is flagged as
prompt-sensitive.

### H6 — Internal robustness (within-design)
**Claim:** The headline DIFC < SICC < ADGM ordering is preserved
under (a) any single-primitive drop (LOPO), (b) ordinal collapse
1→0 or 1→2 (threshold sensitivity), and (c) within-tribunal
falsification baselines (LOTO).

**Stop rule (S6):** If the ordering reverses or collapses to a tie
under any of (a), (b), (c), that result is reported in §4.7 with
the implicated robustness check named.

### H7 — Sub-rubric coherence (within-Claude)
**Claim:** A Claude-proposed alternative rubric saturates the same
three tribunals to within 0.20 on the overall mean and preserves the
DIFC < SICC < ADGM ordering.

**Stop rule (S7):** If the Claude-proposed rubric (i) produces a
different headline tribunal-mean ordering, OR (ii) shifts any
tribunal mean by more than 0.20, that divergence is reported as a
model-author rubric instability and the alternative-rubric scores
become a parallel headline rather than a coherence note.

### H8 — External correlate (single-direction)
**Claim:** The per-judgment v0.2 mean correlates positively with at
least one external metric extractable from the same court sites
(subsequent-citation count, was-appealed status, days-to-judgment).

**Stop rule (S8):** If all three external correlations are null
(|ρ| ≤ 0.10) AND none reach |ρ| ≥ 0.20 in either direction, the
rubric's external validity is reported as not established by this
analysis. A null correlate is not a refutation — the rubric measures
procedural form, not citation centrality — but the failure to find a
positive correlate is disclosed in §4.12. The bar for satisfying H8
is intentionally low: a single ρ ≥ 0.10 in the predicted direction
on any of the three metrics passes.

## 2. Sampling frame

The 188-judgment corpus is a convenience sample assembled by:
- DIFC: first 32 results returned by `scripts/fetch_difc.py` from the
  difccourts.ae listing endpoint, paginated April 2026.
- ADGM: 76 PDFs returned by `scripts/fetch_adgm_pages.py` and
  `scripts/fetch_adgm_firecrawl.py` from the adgm.com listing pages,
  April 2026.
- SICC: 80 HTML grounds-of-decision documents returned by
  `scripts/fetch_sicc_direct.py` from elitigation.sg, April–May 2026.

Bias direction: the sample is biased toward findable, recent,
well-formatted, English-language judgments. It is not a random draw
from any defined population.

The 30-judgment perturbation sample (§4.10, §4.11) is stratified
(10 per tribunal) drawn under seed `20260507`. The stratification
script is `perturbation_test_retest.stratified_sample()`; reusing
the same seed reproduces the same sample.

## 3. Pre-committed analysis pipeline

1. Run `scripts/relabel_coding_provenance.py` to ensure all entries
   have grader-type and provenance metadata pinned.
2. Run `scripts/analyse_robustness.py` to produce the static
   robustness analyses (LOPO, LOTO, threshold sensitivity, procedure
   split, adversarial sample). These tests evaluate H1, H6.
3. Run the LLM perturbation suite. Test H2 → H5:
   - `scripts/perturbation_test_retest.py`
   - `scripts/perturbation_tribunal_blind.py`
   - `scripts/perturbation_model_size.py`
   - `scripts/perturbation_prompt_rephrase.py`
4. Run `scripts/recode_sicc_pr4_claude.py` to obtain the corrected
   SICC PR4 measurement. The corrected mean enters the headline; the
   regex result remains as the known-flawed measurement.
5. Run `scripts/sub_rubric_alternative.py` to test H7.
6. Run `scripts/external_correlate.py` to test H8.

## 4. Going-forward encoding pipeline (item 17)

For each *new* rule encoded into the rule library after the
pre-registration date, the encoding pipeline is:

1. Commit the verbatim source text excerpt (statute / rule / case
   passage) into a new entry in `rules/ENCODING_DECISIONS.md`.
2. Commit the interpretive choices made and the rationale for each.
3. Commit the intended test scenarios (input vectors and expected
   dispositions).
4. Only after steps 1–3 are committed, write the Catala predicate.
5. After the predicate compiles, run the test scenarios and update
   `ENCODING_DECISIONS.md` with the actual dispositions.

Encoding-pipeline retrospective entries for the 12 existing rule
modules are in `rules/ENCODING_DECISIONS.md`.

## 5. Open audit

Anyone who wishes to re-grade the corpus under their own rubric, or
to replicate the AI-coding pipeline with a different procedure, is
invited to do so. The Docker image at the repository root runs the
full corpus through `make test` in one command; reproducibility scripts
live under `scripts/`. Open a GitHub issue tagged `replication-attempt`
to coordinate. The author will accept co-authorship offers from any
independent party who replicates the procedure end-to-end and
publishes their results.

## 6. Amendments to this pre-registration

Every change to this document after the initial commit must be
appended to this section with a date and rationale. The original
hypotheses and stop rules above must not be edited in place.

**2026-10-05. Relabelled, and H8 recomputed.**

1. *Label.* Title changed from "Pre-registration" to "Analysis plan
   and stop rules" and the status note added at the top, for the reason
   given there. Item 1 of the list in the preamble ("The hypotheses
   were stated before the data was collected") is not supportable for
   any hypothesis: the corpus was committed on 2026-04-28, before this
   file. The hypotheses and stop rules in §1 to §5 are unchanged.
2. *H8 computation.* `scripts/external_correlate.py` computed Spearman's
   ρ with the shortcut 1 − 6Σd²/(n(n²−1)), which is invalid for tied
   ranks, and its appeal flag matched filenames containing `_ca`
   (including `_Capital`) and counted appellate entries as appealed.
   Both were corrected. Result changed from ρ = +0.32 / +0.12
   ("H8 passes") to ρ = −0.26 (appeal status, n=163) and −0.04
   (citations, n=186). **H8 is not satisfied.** The stop rule S8 itself
   is unchanged. Reported in `paper.md` §4.12.
3. *H6.* Re-reading `data/robustness/lopo.json` against S6: dropping PR4
   puts SICC (1.91) above ADGM (1.90), an ordering reversal that the
   first write-up did not report. Now reported in `paper.md` §4.7.

**2026-12-23. LLM entries re-graded, S1 triggered, H8 recomputed again.**

1. *Re-grade of the 39 LLM entries.* The first scores had no log and
   their model, temperature and prompt fields were added ten days after
   the scores were made. They were replaced by a logged run (Claude
   Sonnet 5.6, one pass, responses in `data/grading_runs/`). Its rule for
   silent primitives was fixed before the run. DIFC moved from 1.72 to
   1.33 and the seven ADGM entries from 1.93 to 1.62. The two passes
   match exactly on 52.1% of 234 cells (weighted kappa 0.25).
2. *H1 fails and S1 is triggered.* LLM and heuristic-graded ADGM now
   differ by 0.29 overall (limit 0.20), 0.71 on PR2 and 0.60 on PR6
   (limit 0.30). As S1 requires, ADGM is reported per grader type and
   the difference is described as a grader effect (`paper.md` §4.1,
   §4.6). With the old scores H1 had passed.
3. *H8.* Citations had been counted by unbounded substring search, which
   counted a judgment's own second copy and its costs rulings, and 21
   corpus entries had wrong or malformed case numbers. The script now
   compares parsed numbers and excludes documents from the same matter.
   With that fix and the new scores the result is ρ = +0.19 for citations
   (n=185) and −0.08 for appeal status (n=160). **H8 passes on the letter
   of S8 (one ρ ≥ 0.10). We do not claim external validity from it:**
   shuffling within each court gives p = 0.17 and p = 0.74. The
   within-court permutation test was added after seeing the pooled value.
   Reported in `paper.md` §4.12.
4. *Days to judgment.* The third H8 metric was never implemented. The
   function always returned nothing and has been removed.
5. *S6.* Dropping PR4 still puts SICC (1.91) above ADGM (1.86). With the
   new scores that is the only reversal; the order holds under the
   alternative scoring rules in `data/robustness/threshold.json`.
6. *Duplicates removed.* Two ADGM judgments had been scored twice, once
   from the court's summary and once from the full text. The second
   copies were removed, so the corpus is 186 entries.
7. *Two test designs.* `perturbation_test_retest.py` now makes both of
   its passes fresh, and `perturbation_tribunal_blind.py` grades both the
   original and the blinded text in the same run. Before, each compared
   one fresh pass with the stored scores, which mixes the effect under
   test with whatever differs between the stored pass and a new one. The
   hypotheses and stop rules are unchanged. Neither script has been run.
8. *H2 to H5.* These assume an LLM grader at temperature 0.0. The client
   used for the logged run does not expose a temperature, so the staged
   scripts test a grader close to, but not identical with, the one that
   produced the 39 scores.
9. *Removed scripts.* `relabel_coding_provenance.py` (§3, step 1) and
   `fetch_adgm_firecrawl.py` (§2) are no longer in the repository. Their
   work is done and recorded in the data.

**2026-12-23 (22:50 PKT, 17:50 UTC). Plan for scoring the other 147 entries, written before the
first of them was scored.** Each record's `graded_at` is later than this
time. As with the rest of this file, no third party has timestamped it.

1. *What runs.* The 147 regex-scored entries are scored by the procedure
   that scored the 39: same model, prompt, rubric, client and settings,
   under the same run id. The 39 are not run again. Each entry is scored
   from the full judgment, including the 15 ADGM entries that the regex
   scored from the court's summary.
2. *What is kept.* One pass. A call is repeated only if it fails or the
   reply is malformed, never because of its scores. No entry is dropped.
   A silent primitive is stored as 0, as before.
3. *Headline.* The model scores become the scores for all 186 entries,
   whichever way they move. The regex scores stay in
   `coding.superseded_scores`.
4. *S1 again.* H1's power caveat asked for the regex-graded ADGM entries
   to be re-graded by the model. S1 (0.20 overall, 0.30 per primitive) is
   applied to the 53 heuristic-graded ADGM entries, now scored by both.
   The same figures for SICC and for all 147 are reported as description.
5. *Courts.* One grader removes the confound between grader and court. It
   does not remove differences in the kinds of judgment sampled. Court
   means are reported with bootstrap intervals, and again within costs
   rulings only (DIFC 11, SICC 17; ADGM has 2, too few to use). They are not presented as a ranking of court quality.
6. *S6 and S8* are recomputed by the existing scripts.

**2026-12-24. Results of the run planned above.**

1. *Run.* All 147 were scored, so one logged model run now covers the 186
   entries. It stopped at 115 records when the plan's five-hour usage limit
   was reached, and was resumed with the same command about four hours
   later. Records already written were kept. Every record shows one
   attempt, so no judgment was scored twice. No primitive was silent.
2. *S1 is triggered.* On the 53 heuristic-graded ADGM entries, scored by
   both, the mean falls from 1.91 (regex) to 1.50 (model), a shift of
   −0.41 against a limit of 0.20. PR1, PR2, PR5 and PR6 each move by more
   than 0.30. Exact agreement is 57% and quadratic kappa 0.15. S1 asks for
   the ADGM mean to be reported per grader. The regex mean is reported in
   `paper.md` §4.6, and the headline uses the model for every court, as
   planned. For description: SICC moves by −0.27 and all 147 by −0.34.
3. *Headline.* DIFC 1.33, ADGM 1.50, SICC 1.58, all 186 entries 1.51. All
   three pairwise bootstrap intervals exclude zero. Within costs rulings,
   DIFC is 1.32 (n=11) and SICC 1.51 (n=17). These are not a ranking of
   court quality.
4. *H6 fails and S6 is triggered.* The planned order (DIFC < SICC < ADGM)
   does not hold in the headline or in any variant. The order found is
   DIFC < ADGM < SICC. It holds under every primitive drop and under 1→0.
   Under 1→2, ADGM and SICC tie at 2.00.
5. *H8.* ρ = +0.04 for citations (n=185, within-court p = 0.73) and +0.10
   for appeal status (n=160, p = 0.44). Appeal status is 0.1006 before
   rounding, so H8 passes on the letter of S8 by 0.0006. We do not claim
   external validity from it. This is the fourth set of values, and the
   sign for appeal status has changed twice.
6. *Falsification set.* With the courts baseline now 1.47, the gap to
   on-chain tribunals is 0.92, below the 1.0 that
   `scripts/analyse_falsification.py` lists as expected. The 30 class
   scores were assigned by the author when the courts scored higher and
   have not been re-scored by the model, so these gaps now compare two
   scoring methods.
7. *§3, step 4 is superseded.* The SICC PR4 recode was never run. The full
   run scored PR4 for all 80 SICC entries from the judgment text: 1.96,
   against 1.55 from the regex. `scripts/recode_sicc_pr4_claude.py` is
   removed.
8. *Correction to item 7 of the first 2026-12-23 entry.*
   `perturbation_test_retest.py` makes one fresh pass and compares it with
   the stored scores. It does not make two fresh passes, as that item
   says. The stored scores now all come from the same model and prompt,
   through a different client. `perturbation_tribunal_blind.py` does grade
   both texts fresh. Neither has been run.
9. *Human-coder sample.* `data/irr/` was redrawn from all 186 entries (7
   DIFC, 7 ADGM, 6 SICC, same seed). No one had started on the old sample.
10. *Exploratory check, not planned.* After seeing the scores we tested
   whether text length goes with them (`scripts/analyse_length.py`). It
   does: ρ = 0.60 over all entries and 0.44 to 0.59 inside each court. With
   log length held fixed the gaps are ADGM − DIFC +0.02 [−0.05, 0.09],
   SICC − ADGM +0.01 [−0.04, 0.06] and SICC − DIFC +0.03 [−0.05, 0.10]. The
   differences in item 3 are therefore reported together with this result.
