# Habeas Protocol: corpus grading specification (v0.2)

This document records how the 186 judgments in the corpus were scored.
One logged run of Claude Sonnet 5.6 scored all of them. No entry has been
scored by a person.

## Two grader types

Each entry records its grader in `coding.grader_type`.

| Grader type             | Corpus | Falsification set | Peer-court set | Method |
|-------------------------|----------:|----------:|----------:|--------|
| `llm`                   |  186 |  0 |  0 | Claude Sonnet 5.6 applying the v0.2 rubric, one pass, 2026-12-23. Prompt and responses kept. |
| `author_class_default`  |    0 | 30 | 90 | One score per class of instrument, assigned by the author from the published form of that class. No specific case was graded. |

These are different instruments. The falsification set (`paper.md` §4.3)
and the peer-court set (§4.4) score classes such as "ICC sealed arbitral
awards", so a gap between them and the corpus mixes the kind of
instrument with the way it was scored. Binding each class to at least
three named instruments, with practitioner review, is open work.

A third type, `regex_heuristic`, scored 147 entries until December 2026.
Its scores are kept in `coding.superseded_scores` and described below.

## The logged run (n=186)

| Setting | Value |
|---|---|
| Run id | `2026-12-23-sonnet-5-6` |
| Model | `claude-sonnet-5-6` |
| Client | local `claude -p`, no tools, empty working directory |
| Temperature | not settable through this client |
| Prompt | `scripts/ai_grade_prompt_v0_2.txt` plus the rubric in `data/primitives.json`; SHA-256 on each entry |
| Input | full text of the judgment, SHA-256 on each entry |
| Passes | one; no entry needed a retry |
| `coding.coder` | `MaximLabs (logged model run)` |

The run had two parts. The first scored 39 entries (32 DIFC, 7 ADGM). The
second scored the other 147 (67 ADGM, 80 SICC) under a plan written before
it began (`PREREGISTRATION.md` §6). It paused for about four hours on a
usage limit and resumed; no judgment was scored twice.

Every request setting and raw response is in
`data/grading_runs/2026-12-23-sonnet-5-6/`. To check that the stored
scores match them:

```bash
python3 scripts/grade_first_pass.py check --run-id 2026-12-23-sonnet-5-6
```

**Silent primitives.** The prompt lets the model answer -1 when the text
says nothing about a primitive. The rule fixed before the run stores 0
and lists the primitive in `coding.silent_primitives`. It never applied.

**The run is logged but not exactly repeatable.** A second run of the same
prompt may give different scores. The test-retest study that would measure
this (`paper.md` §4.10) has not been run.

## How much the scores depend on the grader

Every entry now has an earlier score to compare with. The same judgments,
scored twice:

| Entries | n | Earlier grader | Earlier mean | Logged run | Shift | Exact match | Quadratic κ |
|---|---:|---|---:|---:|---:|---:|---:|
| DIFC 32 + ADGM 7 | 39 | unlogged LLM pass | 1.76 | 1.38 | −0.38 | 52% | 0.25 |
| ADGM, per-primitive regex | 53 | regex | 1.91 | 1.50 | −0.41 | 57% | 0.15 |
| ADGM, document-type defaults | 14 | regex | 1.92 | 1.48 | −0.44 | 56% | 0.15 |
| SICC, per-primitive regex | 80 | regex | 1.85 | 1.58 | −0.27 | 56% | −0.06 |

- The model scores lower everywhere. A kappa near zero means the regex
  and the model agree no more than chance would give.
- The one large rise is SICC PR4, from 1.55 to 1.96. The regex looked for
  structural markers that narrative grounds of decision often lack.
- 15 ADGM entries were first scored by regex from the court's short summary
  and are now scored from the full judgment. So were the 7 ADGM entries of
  the first part.
- The ADGM shift exceeds the 0.20 limit in `PREREGISTRATION.md` (S1). An
  absolute score therefore has no meaning apart from the grader that
  produced it.

Source: `data/robustness/grader_comparison.json`.

## The scores this run replaced

### Unlogged LLM pass (n=39)

The earlier scores have no run log. They were committed on 2026-04-28 with
`coder: "MaximLabs"`, and that version's README called them hand-coded. On
2026-05-07 a script relabelled them as LLM scores and filled in a model
(Claude Sonnet 4.5), a temperature and a prompt hash; the prompt file first
appears in the repository that same day. They are kept in
`coding.superseded_scores` for comparison only. Do not cite them.

`scripts/check_grading_provenance.py` fails if an LLM-graded entry has
neither a `run_log` nor a `provenance_note`.

### Regex heuristics (n=147)

Deterministic scripts, no LLM. Run 2026-04-28 (ADGM, and 13 SICC entries)
and 2026-05-03 (67 SICC entries). They still run, and a newly merged
judgment gets a regex score as a holding value until
`scripts/grade_first_pass.py` scores it. `make test` fails while any entry
is unscored by the model.

- **Document-type defaults (ADGM, n=14), `scripts/triage_adgm.py`.**
  Judgment Summary template: `(2, 2, 2, 2, 2, 2)`, 7 entries.
  Case-management template: `(2, 2, 2, 2, 2, 1)`, 7 entries. This is a
  document classifier and does not apply the rubric.
- **Per-primitive regex (ADGM, n=53), `scripts/grade_borderline.py`.**
  Scores each primitive by counting matches: party and judge names,
  dated references, numbered clauses, outcome phrases, enforcement terms.
- **Per-primitive regex (SICC, n=80), `scripts/triage_sicc.py`.** The same
  approach with a wider marker set. It needs three of four procedural
  markers for PR4 = 2.

## Per-entry provenance schema

Every entry in `data/judgments.json`,
`data/falsification_set.json`, and `data/comparison_set.json`
carries a `coding` object. Schema:

```json
"coding": {
  "coder": "MaximLabs (logged model run)" |
           "MaximLabs (provisional-class-default)",
  "grader_type": "llm" | "author_class_default",
  "run_date": "YYYY-MM-DD",

  // For grader_type == "llm":
  "model": "claude-sonnet-5-6",
  "temperature": "<value, or why there is none>",
  "prompt_template_id": "v0_2_grade",
  "system_prompt_sha256": "<sha>",
  "source_file": "<file scored, under data/raw/>",
  "source_sha256": "<sha of the text sent, line endings normalised to LF>",
  "silent_primitives": [],                            // scored -1, stored as 0
  "superseded_scores": { },                           // earlier scores and their grader
  "run_log": "<path to the kept response>",           // one of these two
  "provenance_note": "<why there is no run_log>",     // is required

  // For grader_type == "author_class_default":
  "scoring_basis": "<what the class score rests on>",

  "notes": "<free-form note>",
  "rationale": "<per-primitive rationale, where present>"
}
```

A field with no evidence behind it should be left as `"unknown"`.

## Training-data contamination

Claude's training data probably includes some of these judgments. Where it
does, a score may reflect recall as well as the text in front of the
model. The model also sees which court it is grading. Before December 2026
this applied to 39 entries; it now applies to all 186. The tribunal-blind
study (`scripts/perturbation_tribunal_blind.py`, `paper.md` §4.10) is
designed to test it and has not been run.

## Validation gates (open work)

1. **Inter-rater reliability (Coder B).** `data/irr/` ships a
   20-judgment stratified sample (`sample.json`), the LLM
   reference scores (`coder_a.json`), and a template for Coder B
   (`coder_b.template.json`). The Coder-B slot **requires a qualified
   independent human reviewer**; LLM-as-Coder-B is excluded by design.
   Cohen's κ per primitive will be reported once Coder B completes
   the sample, via `scripts/score_irr.py`.
2. **Practitioner review of rule modules.** All 12 modules at
   `rules/*.catala_en` ship at state `draft` per
   `rules/_certification.yaml`. The `lawyer_of_record` field is empty
   for all 12. Movement to `submitted` → `reviewed` → `certified`
   requires named admitted-lawyer review in the relevant
   jurisdiction.
3. **External replication.** No external party has re-run the
   grading run. The Docker image at
   the project root runs `make test` in one
   command; replication attempts coordinate via GitHub issue tag
   `replication-attempt`.

## Reproducibility

- **Scores.** The stored scores can be checked against the kept responses.
  A new run may differ. The raw text is not in the repository;
  `data/PROVENANCE.md` lists the fetchers.
- **Later corrections.** 303 metadata fixes (case numbers, names, dates,
  URLs) are listed row by row in `data/metadata_corrections.json` and
  applied by `scripts/apply_metadata_corrections.py`. None changes a
  score.
- **Analysis plan.** `PREREGISTRATION.md` holds the hypotheses and stop
  rules for `paper.md` §4.6 to §4.12. Read its status note on what it
  does and does not pre-register.

## Running the staged LLM analyses

Five analyses need the Anthropic API. None has been run. Install the
optional package (`requirements.txt`) and export `ANTHROPIC_API_KEY`
first. For the cost, the logged run averaged about 22,000 input and 2,500
output tokens per judgment. Multiply by the current price of the model.

| Order | Script | Tests | Calls |
|---:|---|---|---:|
| 1 | `perturbation_tribunal_blind.py` | H3: does hiding the court's name change the score? | 60 |
| 2 | `perturbation_test_retest.py` | H2: does a fresh pass reproduce the stored scores? | 30 |
| 3 | `perturbation_model_size.py` | H4: do three model sizes agree? | 45 |
| 4 | `perturbation_prompt_rephrase.py` | H5: does rewording the prompt matter? | 60 |
| 5 | `sub_rubric_alternative.py` | H7: does an alternative rubric keep the ordering? | 31 |
| | **Total** | | **226** |

The order puts the analyses that could undo the headline first. Each
script takes `--dry-run`, which samples and matches without calling the
API, and `--n-per-tribunal` bounds the cost.

Each writes a full result and a `*_summary.json` to `data/robustness/`.
The summary carries `stop_rule_violation`, checked against
`PREREGISTRATION.md` §1. After a run:

1. `make test`.
2. Replace "not run" in `paper.md` §4.10 and §4.11 with the results,
   whichever way they went.
3. If a rate limit stops a script, run it again. None of them resumes.
