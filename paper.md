# Habeas Protocol: An Empirical Analysis of DIFC, ADGM, and Singapore SICC as Working Prototypes for Constitutional Digital Tribunals

**Maxim Labs Working Paper v0.2, May 2026 (revised 24 December 2026)**

## Abstract

We score 186 published judgments from three operating commercial courts: the Dubai International Financial Centre (DIFC) Courts, the Abu Dhabi Global Market (ADGM) Courts, and the Singapore International Commercial Court (SICC). Each judgment is scored 0, 1 or 2 against six per-ruling primitives a digital tribunal must satisfy, and each court against two architectural system properties. One model, Claude Sonnet 5.6, scored every judgment from its text with one prompt, and the prompt and every raw response are kept. No entry has been scored by an independent human.

DIFC averages 1.33 out of 2.00 (95% case-resampling interval [1.28, 1.39]), ADGM 1.50 ([1.46, 1.55]) and SICC 1.58 ([1.54, 1.61]). The typical judgment satisfies each primitive in part. **These means do not rank the courts.** Longer judgments score higher (ρ = 0.60) and the DIFC sample is mostly short orders; at equal length no difference between the courts can be told from zero. The model could also see which court it was scoring. The scores also depend on the scorer. Regex scripts had earlier scored 147 of the same judgments at 1.88 on average; the model gives them 1.54, agrees exactly on 56% of cells, and fails our own stability rule (weighted κ = 0.03). All three courts score 2/2 on both system properties. A 30-instrument falsification set, scored by class default, separates sealed awards, on-chain tribunals and platform adjudicators from the courts (gaps of 0.80, 0.92 and 0.67). Regulator notices and specialised panels score above the courts. External validity is not established: the score has almost no correlation with later citations (ρ = +0.04) or with being appealed (ρ = +0.10), and neither is distinguishable from chance within courts.


We then compile **twelve reusable rule modules** into Catala[^catala] and a Python reference evaluator, checked against each other on random inputs, and run them through **seven case traces**: a static formula, a deferred conditional, bounded discretion, arithmetic composition over findings, Boolean composition over contractual interpretation, a partial refusal of enforcement under Singapore's IAA s 31, and a third-party disclosure gate in a digital-asset dispute. Six of the seven reproduce the court's principal output exactly. The seventh leaves AED 8,914.80 (6.92% of the claim) to judicial discretion by design. One trace finds a six-dirham clerical gap in a court order. §5.9 lists the classes of rule that do not compile. The contribution is the rule library and the audit; the extension to non-tribunal authorities and to substantive judgment is open work.


## 1. Introduction

The "Legal Operating System for Digital Worlds" thesis, in its widely-circulated form, asserts that digital commerce has outgrown the institutional capacity of national courts and that a new arbitration architecture is therefore necessary. The Maxim Labs brief proposes such an architecture as four layers: rules-as-code, real-time AI detection, human-in-loop review, and decentralized arbitration. The proposal is to build a tribunal from scratch.

This paper inverts that framing. The institutional substrate the brief proposes to build already exists. Three operating tribunals are studied here:

- **The DIFC Courts** (Dubai International Financial Centre), founded 2004, common-law tribunal operating its own statutes and Practice Directions, with a Digital Economy Court (DEC), announced in December 2021 with rules in force from December 2022, that hears digital-asset disputes.[^difc]
- **The ADGM Courts** (Abu Dhabi Global Market), created under 2013 legislation and fully operational since May 2016, common-law tribunal where the entire body of English law applies through a single regulation: the *Application of English Law Regulations 2015*.[^adgm-aelr] ADGM judgments routinely cite English case law (Caparo, Hedley Byrne, Arnold v Britton)[^caparo][^hedley][^arnold] alongside an internal ADGMCFI line of authority.
- **The Singapore International Commercial Court (SICC)**, founded 2015 as a division of the Singapore High Court, with International Judges drawn from common-law and civil-law jurisdictions. SICC hears cross-border commercial disputes and routinely operates in the same procedural register as DIFC and ADGM.[^sicc]

These authorities are **sovereign-adjacent**: each operates with the constitutional infrastructure of a recognized tribunal — versioned rules, dated evidence, separation of powers, defined appeal paths, and an explicit enforcement bridge beyond the tribunal (reciprocal-enforcement statutes and federal recognition for judgments; the *New York Convention on the Recognition and Enforcement of Foreign Arbitral Awards* (1958)[^nyc] for awards) — but extended into a domain national courts struggle to reach at the speed at which digital commerce moves.

The contribution of this paper is to make that argument empirically, and to bound the claim. We score 186 rulings from three tribunals against a six-primitive framework. Just over half of the 1,116 cells score full marks and almost all the rest are partial (§4.1). To check that the rubric is not a "saturate-everything" rubric, we score a 30-instrument falsification set across five classes (sealed awards, on-chain DAOs, regulator notices, platform adjudicators, UDRP panels — §4.3) and show that three classes score clearly below the courts, while a positive-control class (UDRP) does not. We test rubric-translation across legal families with a 90-slot peer-court comparison (English Commercial Court, Delaware Chancery, Cour d'appel de Paris ICCP-CA — §4.4). We then write **twelve rule modules** in compilable form, exercised end-to-end through **seven case traces** that run the modules against the case facts. Six of seven traces reproduce the court's central numerical answer (or, for Boolean rules, the court's disposition) exactly; the seventh (Trace #3) bounds a discretion residue to roughly 7% of the claim. One finds a clerical gap in a court order and one a daycount difference (§5.8). §5.9 makes explicit the boundary: which classes of rule do NOT compile under the present rubric. The seven traces span all three tribunals and three bodies of law, all of them common-law systems (DIFC's own statutes and rules, ADGM's English law by statute, and Singapore's IAA with the New York Convention).

The narrow thesis is therefore: where a tribunal already publishes dated, reasoned, rule-citing decisions, deterministic computational layering is buildable today for the arithmetic-and-Boolean parts of its decision-making, and bounded for the bounded-discretion parts. The broader rhetorical thesis — that the same protocol extends, under modified system properties, to non-tribunal authorities and to substantive-judgment regions — is open work and not the claim of this paper.

## 2. The framework: six primitives + two system properties

The protocol formulation used here is v0.2. We refactored from v0.1's seven primitives, which mixed constitutional values (separation of powers) with technical features (executable predicates) and an upstream-prevention category that does not belong on a tribunal at all. v0.2 separates per-ruling properties from architectural properties.

The six primitives are not derived from a normative legal theory; they are the minimal computational-legibility properties a tribunal's rulings must satisfy if a software layer is to replay the reasoning. That said, the rubric is *consistent with* two strands of jurisprudence that are useful as motivation rather than as derivation. Fuller's eight desiderata of legality[^fuller] articulate procedural-form criteria (generality, promulgation, prospectivity, clarity, non-contradiction, possibility, constancy, congruence) that overlap meaningfully with PR3 (rule bind), PR4 (procedure), and PR5 (ruling). Hart's distinction between primary rules and secondary rules[^hart] gives the per-ruling vs system-property split a recognisable structure: the per-ruling primitives are about whether a particular ruling exhibits the form of a rule-application, while the system properties (SP1, SP2) are about whether the institution that produced the ruling is itself constituted by secondary rules of recognition and adjudication. We cite both for context; the empirical work in §4 stands or falls on the rubric's measurement properties, not on the jurisprudential mapping.

The six **per-ruling primitives** are properties of any individual ruling:

- **PR1 — Identity.** The parties are unambiguous: legal name, capacity, jurisdiction or counsel of record. A digital implementation would attach decentralized identifiers (DIDs) or verifiable credentials at the same point.
- **PR2 — Evidence log.** The ruling refers to a dated, attributable, append-only record of submissions, statements, exhibits, and prior orders. A third party should be able to reconstruct the case file from the ruling alone.
- **PR3 — Rule bind.** The ruling cites the specific clause of the specific instrument it applies, by version. "RDC 38.7" is bind. "Pursuant to the rules" is partial. Discretion alone is absent.
- **PR4 — Procedure.** The ruling documents the procedural triplet: notice given, both sides heard, decision recorded with reasons.
- **PR5 — Ruling.** The operative outcome is unambiguous and machine-readable in principle: amounts, deadlines, interest rates, payee, payer, conditions.
- **PR6 — Enforcement bridge.** The ruling is enforceable beyond the tribunal: by New York Convention, by territorial sovereign, by reciprocal-enforcement regime, or by an explicit cross-jurisdictional bridge.

The two **system properties** are architectural facts about the tribunal as a whole, scored once per institution:

- **SP1 — Separation of powers.** The actor that *makes* the rule is structurally distinct from the actor that *applies* it.
- **SP2 — Appeal path.** Rulings are reviewable by a body other than the original decision-maker, with a defined procedure.

Each primitive is scored 0 (absent), 1 (partial), or 2 (fully implemented). Full definitions and worked examples live in `data/primitives.json`.

## 3. The corpus

The DIFC publishes its judgments and orders as HTML at `difccourts.ae/rules-and-decisions/judgements-orders` (the site was rebuilt after our pull, and the old addresses no longer lead to the individual orders). The ADGM publishes its judgments as PDFs at `assets.adgm.com`, indexed on a paginated listing. The SICC publishes through `elitigation.sg`, the Singapore courts' judgments portal.

`scripts/fetch_difc.py` pulled 294 DIFC judgment pages; one more (CFI 045/2025) was added later. A Firecrawl script (since removed; `scripts/fetch_adgm_pages.py` replaces it) pulled 174 ADGM PDFs across 15 pages spanning 2017–2026. The SICC pull was expanded in two passes: an initial Firecrawl-based pull of 13 recent judgments (August 2025 – April 2026), then a direct elitigation.sg pull (`scripts/fetch_sicc_direct.py`, no Firecrawl) of an additional 67 judgments spanning 2023–2026, taking SICC to n=80. Of 549 raw judgments pulled, 186 are in the scored corpus. Versions before 23 December 2026 reported 188: two ADGM judgments had entered twice, once from the court's summary and once from the full text, and the second copies have been removed.

**Selection.** The 32 DIFC judgments were selected to span the divisions of the court (Court of First Instance, Arbitration, Enforcement, Court of Appeal) and the principal claim types (costs, case management, interim relief, arbitration recognition and enforcement, permission to appeal, substantive breach, jurisdictional challenge, fraud, insolvency, real property). The 74 ADGM judgments are 7 available before the deeper Firecrawl pull and 67 added after it. The 80 SICC judgments are the two passes described above. None of the three is a random sample of its court's output.

**Scoring.** Claude Sonnet 5.6 scored all 186 judgments on 23 December 2026 in one logged run, from the text of each judgment, using the rubric prompt at `scripts/ai_grade_prompt_v0_2.txt`. The run scored 39 entries first (32 DIFC, 7 ADGM). The other 147 were added the same day with the same model, prompt and settings, after the results for the 39 were known. The prompt and the raw response for every entry are kept under `data/grading_runs/`, and `scripts/grade_first_pass.py check --run-id 2026-12-23-sonnet-5-6` confirms that the stored scores match them. Each judgment was scored once. The client used does not let the caller set a temperature. If the model marks a primitive as silent in the source, the rule fixed before the run stores 0 and records the fact; no entry needed it. Tagged `coding.coder = "MaximLabs (logged model run)"`, `coding.grader_type = "llm"`.

**Scores this run replaced.** Versions of this paper before 24 December 2026 mixed graders. The old scores are kept on each entry in `coding.superseded_scores` and are used only for the comparison in §4.6:

- *An unlogged model pass, n=39 (32 DIFC, 7 ADGM), 27 April 2026.* It had no log, and the model settings recorded for it were filled in afterwards.
- *Heuristic-triage, n=14 (ADGM).* `scripts/triage_adgm.py` assigned a default score to judgments published with the ADGM "Judgment Summary" template, without reading the reasons.
- *Heuristic-graded, n=133 (53 ADGM, 80 SICC).* `scripts/grade_borderline.py` and `scripts/triage_sicc.py` matched patterns in the text: named parties and judge for PR1, dated references for PR2, numbered clause citations for PR3, procedural markers for PR4, operative verbs for PR5, and enforcement terms for PR6.

Fifteen ADGM entries were first scored by regex from the court's short summary. The logged run used the full judgment for all of them.

Every entry's `coding` block carries the model, the prompt hash, the hash of the source text, the run date and the path of the kept response (`run_log`). The full schema is documented in `GRADING_SPEC.md`. No human inter-rater reliability has been performed at the time of writing; the IRR scaffolding under `data/irr/` remains open work and is the single most important next step (§9, §11).

## 4. Empirical results

### 4.1 Per-primitive means

| Primitive | DIFC (n=32) | ADGM (n=74) | SICC (n=80) | All (n=186) | What it tests |
|---|---:|---:|---:|---:|---|
| PR1 Identity | 1.00 | 1.42 | 1.54 | 1.40 | parties unambiguous, counsel of record |
| PR2 Evidence log | 1.44 | 1.27 | 1.26 | 1.30 | dated submissions, attributable record |
| PR3 Rule bind | 1.41 | 1.88 | 1.93 | 1.82 | specific clause + version cited |
| PR4 Procedure | 1.34 | 1.85 | 1.96 | 1.81 | notice + hearing + decision documented |
| PR5 Ruling | 1.72 | 1.59 | 1.69 | 1.66 | operative outcome unambiguous |
| PR6 Enforcement bridge | 1.06 | 1.01 | 1.10 | 1.06 | path to compulsion outside tribunal |
| **Overall mean** | **1.33** | **1.50** | **1.58** | **1.51** | |

All scores come from the logged model run. Of the 1,116 cells, 577 are 2, 527 are 1 and 12 are 0.

**Bootstrap 95% case-resampling intervals on the overall mean** (10000 resamples, seed `20260505`; produced by `scripts/compute_bootstrap_ci.py`; raw values at `data/bootstrap_ci.json`). Judgments are resampled with replacement within each tribunal, so the intervals describe how much each mean moves with which cases are in the sample. They do not capture grader error and are not population intervals: the 186 entries are a convenience sample, not a random draw from a defined population.

| Tribunal | n | mean | 95% CI |
|---|---:|---:|:---|
| DIFC | 32 | 1.33 | [1.28, 1.39] |
| ADGM | 74 | 1.50 | [1.46, 1.55] |
| SICC | 80 | 1.58 | [1.54, 1.61] |

Pairwise difference CIs (a − b):

| Pair | Δ | 95% CI | Excludes zero |
|---|---:|:---|:---:|
| ADGM − DIFC | +0.176 | [+0.107, +0.244] | yes |
| ADGM − SICC | −0.075 | [−0.127, −0.022] | yes |
| SICC − DIFC | +0.251 | [+0.185, +0.315] | yes |

**Why this is not a ranking of courts.** The differences are measured with one instrument and all three exclude zero, but they go with the length of the text.

| Length of text (characters) | DIFC | ADGM | SICC |
|---|---:|---:|---:|
| under 9,000 | 1.29 (n=26) | 1.38 (n=7) | |
| 9,000 to 25,000 | 1.47 (n=5) | 1.45 (n=25) | 1.46 (n=15) |
| 25,000 to 60,000 | 1.50 (n=1) | 1.54 (n=27) | 1.55 (n=25) |
| 60,000 and over | | 1.59 (n=15) | 1.64 (n=40) |

The median text is about 4,100 characters at DIFC, 27,200 at ADGM and 59,300 at SICC, and longer texts score higher (Spearman ρ = 0.60 across the corpus, 0.44 to 0.59 within each court). With log length held fixed, the gaps shrink to ADGM − DIFC +0.02 [−0.05, +0.09], SICC − ADGM +0.01 [−0.04, +0.06] and SICC − DIFC +0.03 [−0.05, +0.10]. Using the rank of the length instead leaves ADGM and SICC 0.06 above DIFC, and those intervals also include zero. The overlap is thin: 26 of the 32 DIFC texts are under 9,000 characters and no SICC text is, so the DIFC comparisons rest on few judgments and on the fitted slope. The result is a failure to find a gap and does not show that the courts are equal. A short order that is complete for its purpose has fewer places to state a party's capacity or a rule's version, so the rubric partly measures how much a court writes. This check was chosen after the scores were known (`scripts/analyse_length.py`, `data/robustness/length.json`).

Two other things limit any comparison.

- *Case mix.* Nineteen of the 32 DIFC entries are costs or case-management orders, against 29 of 80 at SICC. Comparing costs rulings alone, DIFC averages 1.32 (n=11) and SICC 1.51 (n=17), a difference of 0.19 [0.06, 0.32]. ADGM has two costs rulings, too few to compare. The costs rulings also differ in length, with a median of 3,900 characters at DIFC and 30,500 at SICC.
- *The grader.* The model saw each court's name. Whether that moves its scores is untested (§4.10, axis 2). The gaps are smaller than the shift produced by changing the grader (§4.6).

**What the model marks down.** PR6 is close to 1 everywhere: only 11 of the 186 judgments get full marks for naming a route to enforcement, and 8 of those recognise or enforce an arbitral award. The rubric gives costs and case-management orders a 1 by design. PR1 is 1 where the text names the parties but not their residence, place of incorporation or capacity, which is so for every DIFC entry. PR2 is 1 where some of the submissions or evidence are undated or unattributed. Eleven of the twelve zeros are at DIFC, six on PR3 (orders that cite no rule) and five on PR4; the other is an ADGM order on PR3.

### 4.2 System properties

| Tribunal | SP1 Separation of powers | SP2 Appeal path |
|---|---:|---:|
| DIFC Courts | 2 | 2 |
| ADGM Courts | 2 | 2 |
| Singapore International Commercial Court | 2 | 2 |
| VARA (Dubai virtual-asset regulator) | 1 | 1 |
| Próspera Arbitration Center (Honduras ZEDE) | 2 | 1 |
| ad-hoc Web3 arbitration (Kleros) | 0 | 0 |

The three operating tribunals all implement the full architectural protocol. VARA, the regulator-issued enforcement body for virtual-asset service providers in Dubai,[^vara] scores 1 on both because rule-making and rule-applying functions are partially merged in regulator practice and the appeal path runs through Dubai courts via a relatively recent administrative-law channel. Próspera scores 2/1 because the rule-making body and the arbitration center are formally distinct but the appeal path is internal. Kleros, a decentralized juror-staking arbitration platform,[^kleros] scores 0/0: there is no separation of rule-making from rule-applying actors, and no defined external appeal path.

### 4.3 Falsification cross-check (n=30, author class defaults)

A rubric on which everything scores high is not measuring anything. To
test whether v0.2 can fail, we constructed a 30-instrument falsification
set across five classes (`data/falsification_set.json` /
`data/falsification_results.md`). **Each entry is an author-assigned
class default reflecting the published structural form of the
instrument class** (`coding.grader_type = "author_class_default"`),
not a per-named-instrument grading. Binding each class default to
≥ 3 specific named instruments per class plus practitioner review is
open work before any of these numbers should be reported in
publication-grade citations. The five classes:

- **A. Sealed arbitral awards** (ICC, LCIA, SIAC, HKIAC, JAMS, AAA-ICDR).
  Confidentiality strips PR1, PR2, PR5 from external observability.
- **B. On-chain / DAO tribunals** (Kleros, Aragon, ENS, MakerDAO,
  Decentraland, Optimism Citizens House). Low across the board.
- **C. Regulator-issued enforcement** (FCA, SEC, DFSA, FSRA, VARA, MAS).
  High on per-ruling primitives by construction (regulators publish
  reasoned, rule-bound notices); SP1 marks the rulemaker/applier merger.
- **D. Platform adjudicators** (Meta Oversight Board, Apple, eBay,
  Amazon, PayPal, GitHub DMCA). Mixed: Meta OB scores high; consumer-
  protection programmes score very low.
- **E. UDRP and adjacent specialised panels** — POSITIVE CONTROL. UDRP
  decisions are reasoned, published, rule-bound. The rubric SHOULD score
  them near-ceiling. If it does, the rubric is measuring procedural form
  rather than institutional pedigree.

| Class                                | n  | Per-ruling mean | gap vs courts | SP1  | SP2  |
|--------------------------------------|----|-----------------|---------------|------|------|
| A. Sealed arbitral awards            | 6  | 0.67            | +0.80         | 2.00 | 1.00 |
| B. On-chain / DAO tribunals          | 6  | 0.56            | +0.92         | 0.33 | 0.00 |
| C. Regulator enforcement             | 6  | 1.92            | −0.45         | 1.00 | 1.17 |
| D. Platform adjudicators             | 6  | 0.81            | +0.67         | 0.33 | 0.17 |
| E. Specialised panels (positive ctl) | 6  | 1.78            | −0.31         | 2.00 | 1.17 |

(Gaps are computed against the unweighted average of the three court means, 1.47.)

- Sealed awards (gap 0.80), on-chain tribunals (0.92) and platform
  adjudicators (0.67) score clearly below the courts. The script lists a
  gap of at least 1.0 as expected for on-chain tribunals; that is not met.
- Regulator notices score 0.45 *above* the court average on per-ruling
  primitives. SP1 = 1.00 marks the merger of rule-maker and rule-applier
  that distinguishes a regulator from a court.
- UDRP and similar panels score 0.31 above it. A measure of procedural
  form should score reasoned, published, rule-bound decisions highly.

**These gaps mix two scoring methods.** The author set the class defaults
when the regex scores put the courts near 1.9, and the model has since
scored the courts lower. It might mark named instruments down in the same
way. The direction of the A, B and D gaps is more dependable than their
size, and the C and E gaps may come from the change of method alone.

The set shows that the rubric can return low scores for instruments that
lack procedural form. It does not validate the scores themselves, since
both the classes and their defaults were chosen by the author.

### 4.4 Peer-court comparison (n=90, 3 courts × 30 case-type slots)

To test whether the rubric translates beyond the DIFC/ADGM/SICC family,
we constructed a peer-court comparison set
(`data/comparison_set.json` / `data/comparison_results.md`):

- **English Commercial Court** (KBD Comm) — common-law peer, BAILII-published.
- **Delaware Court of Chancery** — US peer, courts.delaware.gov.
- **Cour d'appel de Paris — Chambre internationale commerciale (ICCP-CA)** — civil-law foil.

Each court is scored over 30 stratified case-type slots. **The peer-court rows are author-assigned class defaults** (`coding.grader_type = "author_class_default"`), reflecting the predicted structural form of each court's published output. The class-default scoring is itself the falsifiable prediction; binding to named cases + practitioner validation is the next step.

| Court                                       | n  | Per-ruling mean | PR3  | SP1 | SP2 | Grader |
|---------------------------------------------|----|-----------------|------|-----|-----|--------|
| DIFC Courts (primary, n=32 corpus)           | 32 | 1.33            | 1.41 | 2   | 2   | model  |
| ADGM Courts (primary, n=74 corpus)           | 74 | 1.50            | 1.88 | 2   | 2   | model  |
| SICC (primary, n=80 corpus)                  | 80 | 1.58            | 1.93 | 2   | 2   | model  |
| English Commercial Court (peer, predicted)   | 30 | 1.97            | 2.00 | 2   | 2   | class default |
| Delaware Court of Chancery (peer, predicted) | 30 | 1.97            | 2.00 | 2   | 2   | class default |
| ICCP-CA Paris [civil-law foil] (predicted)   | 30 | 2.00            | 2.00 | 2   | 2   | class default |

The peer rows are predictions of a near-perfect score. The three courts were predicted to score near-perfectly too, and the model put them at 1.33 to 1.58, so the peer predictions are probably too high. The table is not evidence that the peer courts do better.

The civil-law foil is the salient diagnostic. v0.2's PR3 ("specific
clause + version cited") is implicitly common-law-shaped; we predicted
PR3 = 2 for ICCP-CA Paris on the basis that French civil-law citation
("article L. XXX-Y du Code de commerce dans sa rédaction issue de
l'ordonnance n° 2019-XXX") is operationally a versioned reference. If
hand-validation against named ICCP-CA judgments reveals PR3 < 2, the
rubric requires explicit civil-law adaptation in a future revision.

### 4.5 The headline claim

Three operating courts already publish reasoned, dated, rule-citing decisions, which is the material software needs. Most of these decisions meet the rubric in part: they are strongest on the rule applied and the procedure followed, and weakest on naming a route to enforcement (§4.1). The claim is not that DIFC, ADGM, and SICC are the only candidates, or that they are optimal. The claim is that any computational-layer proposal that ignores them and proposes to build a tribunal from scratch starts without the institutions that these three have already built. The falsification cross-check (§4.3) places the three courts apart from sealed awards, on-chain tribunals and platform adjudicators. It rests on class defaults set by the author, as does the peer-court comparison (§4.4).

### 4.6 Grader-type stability: the test fails

**Model against regex.** The logged run re-scored 147 judgments that regex scripts had scored, so the two graders can be compared on the same judgments.

| Judgments scored both ways | n | Regex | Model | Shift | Exact match | Weighted κ |
|---|---:|---:|---:|---:|---:|---:|
| ADGM, heuristic-graded | 53 | 1.91 | 1.50 | −0.41 | 57% | 0.15 |
| ADGM, heuristic-triage | 14 | 1.92 | 1.48 | −0.44 | 56% | 0.15 |
| SICC, heuristic-graded | 80 | 1.85 | 1.58 | −0.27 | 56% | −0.06 |
| **All** | **147** | **1.88** | **1.54** | **−0.34** | **56%** | **0.03** |

Stop rule S1 allows a difference of 0.20 overall and 0.30 on any primitive between the model and the heuristic-graded ADGM group. The observed shift is 0.41 overall, and 0.60 on PR1, 0.70 on PR2, 0.34 on PR5 and 0.58 on PR6. **H1 fails.** S1 asks for the ADGM mean to be reported per grader: 1.91 by regex and 1.50 by the model on those 53 judgments. The headline uses the model for every court, as recorded in `PREREGISTRATION.md` §6 before the 147 were run.

A κ near zero means the two graders agree no more often than chance would give, allowing for how each spreads its scores. The model scored 130 of the 147 judgments lower, 7 the same and 10 higher, and 98.4% of cells are within one point. The regex gave full marks when a pattern appeared anywhere in the text, and the model asked whether the element was complete. The one primitive that rose is SICC's PR4, from 1.55 to 1.96: the regex looked for fixed headers that SICC's narrative grounds of decision do not use, which earlier versions of this paper had flagged as a flaw.

**Between two model passes.** The first 39 entries also have the unlogged scores of 27 April 2026. Their mean fell from 1.76 to 1.38, 52% of 234 cells match exactly, 98.7% are within one point, and weighted κ is 0.25. This is not the test-retest study of §4.10: the model differs, the settings of the first pass are unknown, and the seven ADGM entries were first scored from the court's short summary and then from the full judgment.

**What follows.** Two changes of grader each moved the average by more than any gap between the courts. The run gives every judgment the same instrument, so the comparison between courts is no longer a comparison between graders. It does not show that the instrument is right. An earlier version of this section called the measure stable across graders; that is withdrawn. A human coder is needed to say which grader is closer to right.

### 4.7 Internal robustness — leave-one-primitive-out, threshold sensitivity, leave-one-tribunal-out

Three within-design checks test how far the means depend on one primitive, on the 0/1/2 ordinal scale, or on pooling the three tribunals. The analysis plan expected the order DIFC < SICC < ADGM, which the regex scores had suggested. **That order does not hold in the headline or in any variant, so H6 fails and stop rule S6 applies.** The order found is DIFC < ADGM < SICC.

**Leave-one-primitive-out.** Per-tribunal mean recomputed with each PR1–PR6 dropped in turn (`data/robustness/lopo.json`). DIFC ranges from 1.25 (dropping PR5) to 1.39 (dropping PR1), ADGM from 1.43 (dropping PR3) to 1.60 (dropping PR6) and SICC from 1.50 (dropping PR4) to 1.68 (dropping PR6). The order found holds under every drop.

**Threshold sensitivity.** Per-tribunal mean recomputed under three score-collapse rules: identity (0/1/2), `1→0` (collapse partial to absent), `1→2` (collapse partial to full) (`data/robustness/threshold.json`). Means under `1→0`: DIFC 0.77, ADGM 1.01, SICC 1.16. Means under `1→2`: DIFC 1.89, ADGM 2.00, SICC 2.00, a tie between the last two at two decimals. Every mean moves by more than 0.8 between the two rules. The scores are mostly a count of how many elements the model called partial, so they depend on where the line between 1 and 2 is drawn.

**Leave-one-tribunal-out (LOTO) on falsification discrimination.** The gap between courts and each falsification class is recomputed using a single tribunal as the court baseline (`data/robustness/loto.json`). Classes A, B and D stay below every court: A (sealed awards) by 0.66 (DIFC) / 0.84 (ADGM) / 0.91 (SICC); B (on-chain) by 0.77 / 0.95 / 1.02; D (platform) by 0.52 / 0.70 / 0.77. Classes C (regulators) and E (specialised panels) sit above every court, C by 0.59 / 0.41 / 0.34 and E by 0.45 / 0.27 / 0.20. An earlier version predicted they would stay within 0.20 of every court; they do not. The caveat in §4.3 about two scoring methods applies to all of these.

### 4.8 Adversarial self-sample — lowest-scoring real rulings

The lowest-scoring rulings under v0.2 in each tribunal (`data/robustness/adversarial_sample.json`) test whether the rubric has within-tribunal resolution rather than only cross-tribunal resolution.

**DIFC.** Lowest is *CFI 076/2024*, a costs-assessment order, at 1.00: it cites no rule for the assessment (PR3 = 0) and scores 1 on every other primitive except the ruling itself. Ten entries follow at 1.17, most of them costs or case-management orders.

**ADGM.** Four entries score 1.17: two Court of Appeal rulings (*ADGMCA-2019-001*, *ADGMCA-2025-002*), *APP-2025-005* and *ADGMCFI-2017-004*, a short order that cites no rule.

**SICC.** Lowest is *OA 3/2025* at 1.17. Eight entries follow at 1.33, mostly costs, case-management and permission rulings. Under the regex the lowest SICC scores came from PR4 patterns that missed narrative reasons. The model scores PR4 at 1.96, so that artifact is gone.

At DIFC and ADGM the low scores fall on short procedural rulings that cite little. At SICC they include long rulings as well. The range is 1.00 to 1.67 at DIFC, 1.17 to 1.83 at ADGM and 1.17 to 2.00 at SICC. Which rulings come out weakest changed with every change of grader.

### 4.9 Superseded: the planned SICC PR4 recode

Earlier versions planned to re-grade PR4 for the 80 SICC entries with a prompt that accepts narrative procedural form, because the regex result of 1.55 was a known-flawed measurement. That recode was never run. The logged run scored all six primitives for all 80 entries from the text of each judgment and gives PR4 = 1.96, so the recode is no longer needed and its script has been removed.

### 4.10 Planned: Claude perturbation suite

A four-axis brittleness probe of the model as grader, on a 30-judgment stratified sample drawn from the corpus. The intent is *not* to substitute for human inter-rater reliability (same model family, likely same training corpus) but to bound how much of the scores depends on grading-procedure choices that could plausibly have gone differently.

- **Axis 1 — Test-retest** (`scripts/perturbation_test_retest.py`). Identical prompt, one fresh pass compared with the stored scores. Per-primitive exact-match rate, weighted κ, mean absolute difference per primitive.
- **Axis 2 — Tribunal-blind** (`scripts/perturbation_tribunal_blind.py`). Tribunal name, neutral citation, judge name, and case caption stripped from input; both the original and the blinded text are graded in the same run. Per-primitive score change. **The single highest-stakes probe in this suite.** If scores change materially when the tribunal is hidden, the LLM grader is using tribunal identity as a feature, and the headline tribunal-mean ordering is partially a model prior on tribunal name rather than a measurement of the rulings.
- **Axis 3 — Model size** (`scripts/perturbation_model_size.py`). Claude Opus, Sonnet, Haiku on identical prompt. If model size moves the score by more than the threshold, the primitive is reported as model-dependent.
- **Axis 4 — Prompt rephrase** (`scripts/perturbation_prompt_rephrase.py`). Rubric prompt rewritten with different ordering and examples; same criteria. Tests whether the grader is following the prompt or following memorised priors.

**Status: not yet run.** Each script writes `data/robustness/<axis>.json` and `<axis>_summary.json`; no such file exists yet. Stop rules (in `PREREGISTRATION.md`, committed before any of these runs): exact-match agreement < 80% on any primitive → primitive reported as unstable; tribunal-blind shift > 0.20 on any tribunal mean → headline re-reported as identity-sensitive; model-size shift > 0.30 on any primitive → primitive flagged model-dependent.

### 4.11 Sub-rubric coherence check

A coherence (not validity) check: a fresh Claude session, with no exposure to the v0.2 rubric, is asked to propose six properties a digital-first commercial tribunal should satisfy for its rulings to be re-executable by software. The corpus is then scored under the alternative rubric (Claude as grader again). The headline tribunal-mean ordering under v0.2 and under the Claude-proposed rubric is compared (`scripts/sub_rubric_alternative.py`, output `data/robustness/sub_rubric_summary.json`). **Status: not yet run.**

Same model proposing and scoring is *not* independent. This is a coherence check: if Claude's de novo rubric saturates the same three tribunals, the v0.2 rubric is at least not idiosyncratic to the human author; if the orderings diverge, that is a finding about rubric stability under model authorship.

### 4.12 External correlate

The within-rubric and within-Claude checks above (§4.6–§4.11) test internal consistency and grader stability. They do not test whether the rubric's scores correspond to anything outside the rubric. To check this, `scripts/external_correlate.py` takes two metrics per judgment from the text of the same courts' output: **subsequent citations** (how many distinct other matters mention the judgment by neutral citation or case number) and **appeal status** (whether any appellate text, DIFC CA, ADGM CA or Singapore SGCA(I), mentions it). It then computes Spearman rank correlations against the rubric score. The analysis plan named a third metric, days from filing to judgment; it was never implemented.

Results (`data/robustness/external_correlate.json`, recomputed 2026-12-23):

| External metric | n pairs | Spearman ρ | p, shuffling within each court | Reading |
|-----------------|--------:|-----------:|---:|---|
| Subsequent citations | 185 | **+0.04** | 0.73 | no relationship |
| Was appealed (boolean) | 160 | **+0.10** | 0.44 | not distinguishable from zero: first-instance judgments mentioned in appellate output average 1.56 (n=13) and the rest 1.51 (n=147) |

**H8 passes on the letter of its stop rule and we do not treat it as validation.** The rule asked for one positive ρ of at least 0.10. The appeal metric gives 0.1006, which clears the bar by 0.0006 on 13 appealed judgments. The bar was set low on purpose. Within courts the citation ρ is +0.31 for DIFC (n=31, of which only two judgments are cited at all), −0.12 for ADGM (n=74) and −0.02 for SICC (n=80), and the appeal ρ is +0.18 for ADGM and −0.12 for SICC. The rubric's external validity is not established.

Limits. Of the 13 first-instance judgments flagged as appealed, nine are SICC, four are ADGM and none is DIFC, because the scraped corpus holds no DIFC Court of Appeal text. Entries that are themselves appellate judgments are excluded. A case number shared by several judgments in one matter credits a citation to each of them.

**This is the fourth set of values published for this test.** Which metric looks promising has changed each time, which is a reason to give any one of them little weight.

| Version | Citations ρ | Appeal ρ | What changed |
|---|---:|---:|---|
| 7 May 2026 | +0.123 | +0.322 | first release |
| 5 October 2026 | −0.04 | −0.26 | rank formula and appeal flag corrected |
| 23 December 2026 | +0.19 | −0.08 | citation matching and case numbers corrected; first 39 re-scored |
| 24 December 2026 | +0.04 | +0.10 | all 186 scored by the model |

The May values used the shortcut 1 − 6Σd²/(n(n²−1)), which is valid only for untied ranks. Nearly every rank here is tied, and the shortcut returned the wrong sign. The appeal flag also matched any filename containing `_ca`, which includes `_Capital` and `_case`, and counted appellate entries as appealed on the strength of their own text. The October values counted citations by unbounded substring search, which counted a judgment's own second copy and its costs rulings, and 21 corpus entries carried wrong or malformed case numbers. `scripts/external_correlate.py` now computes Pearson's r on average ranks, compares parsed case numbers and neutral citations, and excludes documents from the same matter. The May claim that the rubric "correlates positively with an independent external property" is withdrawn.

## 5. Constructive results: seven traces

The empirical layer measures whether the rules a tribunal applies have the right shape to be compiled. The constructive layer demonstrates the compilation. Each of the seven traces lifts a rule from the corpus into Catala source plus a Python predicate evaluator and runs it against an event log of the case facts. Traces #1–#4 span the original rule-shape spectrum (formula, deferred conditional, bounded discretion, arithmetic composition); traces #5–#7 extend the spectrum into Boolean composition over contractual interpretation, partial statutory refusal of NY Convention enforcement, and a third-party-jurisdiction disclosure gate over a digital-asset dispute. All three courts are common-law courts. Each trace runs through the same predicate engine.

### 5.1 Trace #1 — Pure formula

`spike/trace-01/`. *CFI 058/2024 — Atul Dhawan v Ramzi El Jaouhari* (Roger Stewart KC, 31 March 2026). Rules of the DIFC Courts (RDC) Part 38 standard-basis costs assessment: hours × hourly rate + court filing fee. Applied to the case facts (3 hours at AED 2,000/hr + AED 1,121.75 court fee), the predicate produces **AED 7,121.75**, the sum of the components in the Schedule of Reasons (which prints the total claimed as "AED 7121.5").

The operative paragraph of the same order, however, states **AED 7,127.75** — a six-dirham gap. Recomputing the schedule brings out the clerical error.

### 5.2 Trace #2 — Deferred conditional

`spike/trace-02/`. *ARB 008/2026 — Oberlin v Ovidiu* (Shamlan Al Sawalehi, 26 March 2026). RDC 38.40 + DIFC Practice Direction No. 4 of 2017 — Interest on Judgments. The order encodes a deferred conditional: a 14-day window to pay the costs award; if missed, interest accrues at 9% per annum *from the date of the order*, not from the deadline. The deadline suppresses interest entirely; missing it activates retroactive accrual.

The predicate captures this asymmetry directly. We evaluate it against five scenarios — payment on time, at the deadline, one day late, sixty-one days unpaid, and ninety-two days late. At ninety-two days the protocol returns total owed = **AED 78,527.69** (principal AED 76,785.81 + interest AED 1,741.88 across 92 days). All five scenarios pass.

The 80% discretion + 14-day deadline + 9% interest structure encoded here recurs *verbatim* across the adjacent DIFC arbitration costs orders in the corpus.

### 5.3 Trace #3 — Bounded discretion

`spike/trace-03/`. *ENF 271/2025 — Taylor v Yao Affi* (Sir Jeremy Cooke, 1 April 2026). Indemnity-basis costs review. Cooke J. at §2 of the Schedule of Reasons: *"Where costs are ordered on the indemnity basis, there is no room for arguments of proportionality – only of reasonableness of the costs incurred."* In English costs law, the *standard basis* allows the court to disallow costs that are disproportionate even if reasonably incurred; the *indemnity basis* strips the proportionality filter and leaves only reasonableness, which is not formulaic.

In Trace #3 the rule does not fully decide, so the predicate triages instead of computing one figure. It sorts each defendant objection into one of four buckets:

1. **Mechanically disposed**: no specific element of the schedule is named (Cooke J. at §4: *"without any specific complaint about any element of them"*).
2. **Held to zero on evidence**: a specific objection rejected on the facts.
3. **Deterministic reduction**: a specific objection accepted with a named amount.
4. **Requires human judgment**: anything else.

On the facts of *Taylor v Yao Affi* the predicate disposes of one objection by structural test, holds one at zero on the evidence, and surfaces the Court's own residual concern — a general qualitative observation that *"there is some excess in the overall time spent by the senior associate"* — as the irreducible human-judgment region. The court's reduction from AED 128,914.80 to AED 120,000 — **AED 8,914.80, ≈ 6.92% of the claim** — is the structured-discretion residue.

### 5.4 Trace #4 — Composition over substantive findings

`spike/trace-04/`. *ADGMCFI-2024-320 — Projeco Contracting v Ideacrate Edutainment* (Justice Paul Heath KC, 30 October 2025). Substantive contract dispute over the turnkey fit-out of the Orange Hub Family Entertainment Centre in Khalifa City, Abu Dhabi. The applicable rule sources are UAE Civil Transactions Law Article 390 (judicial variation of agreed compensation),[^uae-civil] ADGM Court Procedure Rules 2016 Rule 42 (admissions and withdrawal),[^adgm-cpr] and ADGM Civil Evidence, Judgments, Enforcement and Judicial Appointments Regulations 2015 §§ 181–182 (set-off of claims and counterclaims).

The trace is methodologically distinct from the prior three. The rule is *doctrinal* at the input layer: the judge must decide whether the contractor caused the delay (97 days of critical delay, found), whether handover constituted *substantial completion* (yes, on 29 February 2024), whether the smoke management system was within the contractor's contractual scope (yes), whether the remediation/repair counterclaim is proven on the balance of probabilities (no), and whether to grant withdrawal of an admission under Rule 42(4) (no, refused). Once those substantive findings are fixed, the rule is *arithmetic* at the composition layer:

1. **Liquidated damages** (LDs) = min(daily_rate × days_of_critical_delay, 10% × adjusted_contract_price). On these facts the cap binds: 10% × AED 6,085,211.90 = **AED 608,521.19**.
2. **Counterclaim sum** = sum of proven counterclaim items. **AED 608,521.19 + AED 147,265.00 = AED 755,786.19**.
3. **Net principal** = withheld − counterclaim sum. **AED 766,287.15 − AED 755,786.19 = AED 10,500.96**.
4. **Pre-judgment interest** = principal × 5% × days_to_judgment / 365.

The predicate composes those steps and reproduces the court's principal of **AED 10,500.96 exactly**. On pre-judgment interest the predicate at calendar daycount (609 days from 29 February 2024 to 30 October 2025) is AED 876.04; the court's stated AED 877.48 corresponds to 610 days, indicating an inclusive-endpoint convention. This is a difference of convention and not an error by the court.

The constructive claim of Trace #4 is that even on a fully substantive contract dispute — the kind of case the original Maxim brief proposed to handle by ad-hoc arbitration — the rule decomposes cleanly into (i) substantive determinations made by a judge and (ii) arithmetic composition the protocol can verify. The human-judgment region is bounded to the inputs; the composition is deterministic and auditable.

### 5.5 Trace #5 — Boolean composition over contractual interpretation

`spike/trace-05/`. *ADGMCFI-2024-158 — Xetech v Pulsar Software Solutions* ([2026] ADGMCFI 0006, Justice Paul Heath KC). Software-development contract dispute under ADGM jurisdiction. The applicable rule is *not* arithmetic: contractual interpretation under English law (*Wood v Capita Insurance Services* [2017] UKSC 24,[^wood] applying *Rainy Sky*[^rainy]) plus the *Ladd v Marshall*[^ladd] three-prong test for the admissibility of fresh evidence, applied to clauses 2(b), 7, and 10 of the parties' Assignment Agreement.

Trace #5 is the first whose rule is *structurally Boolean*. The predicate composes three conjunctive tests: (i) clause-alignment (3 of 3 clauses point to payment-before-IP-transfer), (ii) named-witness preponderance over the disputed factual question (6:2; both dissenters lacked relevant DevOps access), and (iii) the *Ladd v Marshall* three-prong test (fails on prong (a) — the fresh evidence could have been obtained with reasonable diligence — and short-circuits). The protocol reproduces the court's disposition exactly: **Judgment Sum GBP 409,870, costs USD 125,483.84, counterclaim dismissed**.

The three clause readings are inputs taken from the judgment. The predicate checks how they combine. Each conjunctive test is named, each test's input is named, and each test's outcome is recorded — so a disagreement between a human reader and the court can be located precisely at the test that turns over.

### 5.6 Trace #6 — Partial statutory refusal

`spike/trace-06/`. *SIC/OA 9/2025 — GNC Holdings v ONI Global Pte Ltd* ([2025] SGHC(I) 25, Chua Lee Ming J, Simon Thorley IJ, James Allsop IJ). The first SICC trace and the first to express a *partial* refusal of New York Convention enforcement under Singapore International Arbitration Act s 31, read with the four-condition framework set out in *DKT v DKU*.[^dktdku]

Of four pleaded grounds for refusal, three are dismissed in full and one is allowed in part — three named sub-paragraphs of the Tribunal's Order 3 are excised because the parties were not afforded an opportunity to be heard on their specific terms. The predicate composes the four-ground gate (s 31(2)(a)–(d) + s 31(4) public-policy backstop) with the four-condition partial-refusal framework and reproduces the court's disposition at para 185(a)–(c) exactly: application allowed in part; Order 3(d)(ii), (d)(iii), and (f) not enforced; the rest enforced.

Enforcement of an award was refused in part; the award itself was not set aside, which is a matter for the courts of the seat. The same predicate engine that ran DIFC's RDC Part 38 and ADGM's CPR Rule 42 runs Singapore's IAA and the Convention grounds with new rule modules and no change to the engine.

### 5.7 Trace #7 — Third-party-jurisdiction gate over a digital-asset dispute

`spike/trace-07/`. *DEC 001/2025 — Techteryx Ltd v IG and others* (DIFC Digital Economy Court, H.E. Justice Michael Black KC, 3 April 2026). Norwich Pharmacal[^norwich] + Bankers Trust[^bankers] + DIFC RDC 28.52 third-party disclosure jurisdiction, applied in a dispute alleging the diversion of USD 456 million of stablecoin reserves. It is the only trace from DIFC's Digital Economy Court.

The rule has three independent routes, any one of which makes the order grantable: (i) does a wrong support a constructive-trust claim against the recipient of the misapplied funds (Bankers Trust threshold)? (ii) is the third party innocently mixed up in the transaction sufficient to trigger the Norwich Pharmacal duty? (iii) does RDC 28.52 supply the procedural route in DIFC? The court found all three made out. The predicate evaluates all three (nine substantive checks in total) and reproduces the operative order: disclosure granted against the named third parties. The order and the reasons do not match on the time allowed. The operative order allows 14 days for information and 21 for documents, and para 24 of the reasons gives them the other way round. The trace follows the operative order.

Stablecoin tracing often starts with this step, because the claimant needs information from an exchange or bank before it can plead against the recipient.

### 5.8 Across the seven traces

| Trace | Tribunal | Shape | Tribunal action | Protocol output |
|---|---|---|---|---|
| #1 *Dhawan v El Jaouhari* | DIFC | Pure formula | AED 7,127.75 (operative); AED 7,121.75 (sum of schedule components) | AED 7,121.75; 6 AED clerical gap |
| #2 *Oberlin v Ovidiu* | DIFC | Deferred conditional | 14-day window, 9% p.a. retroactive if missed | "What is owed today?" deterministic across any as-of date |
| #3 *Taylor v Yao Affi* | DIFC | Bounded discretion | AED 128,914.80 → AED 120,000 (–AED 8,914.80) | 1 disposed, 1 held to zero, 1 surfaced; AED 8,914.80 = structured residue |
| #4 *Projeco v Ideacrate* | ADGM | Composition over findings | Net AED 10,500.96 + interest AED 877.48 | Net AED 10,500.96 exact; interest reveals +1-day daycount convention |
| #5 *Xetech v Pulsar* | ADGM | Boolean composition | GBP 409,870 + USD 125,483.84 costs; counterclaim dismissed | Disposition reproduced; conjunctive structure auditable per test |
| #6 *GNC Holdings v ONI Global* | SICC | Partial statutory refusal | Application allowed in part; Order 3(d)(ii),(d)(iii),(f) not enforced | Partial-refusal disposition reproduced exactly at para 185(a)–(c) |
| #7 *Techteryx v IG* | DIFC (DEC) | Third-party-jurisdiction gate | Norwich Pharmacal + Bankers Trust orders granted (USD 456M alleged) | Operative order reproduced; all 9 checks pass |

The seven traces cover the spectrum of rule shapes a digital tribunal must handle: static formulae, deferred conditionals, bounded discretion, arithmetic composition over substantive findings, Boolean composition over contractual-interpretation findings, partial statutory refusal of NY Convention enforcement, and third-party-jurisdiction disclosure gates. The protocol reproduces the court's central output exactly in six of seven; in the seventh (Trace #3) the protocol does not produce a single number by design but bounds the discretion residue to a computable percentage. Each trace's differences from the court are recorded in `spike/trace-*/discrepancy.json` and checked by `scripts/build_trace_discrepancies.py --verify`. Three traces carry a flag: Trace #1 a clerical gap in the order, Trace #4 a daycount convention, and Trace #6 a note that the refusal was partial, which is not a divergence. The rule modules are specific to each court; the engine is shared.

### 5.9 Boundary — what does not compile

The seven traces are constructive evidence that *some* rules compile.
They are not evidence that all rules compile, and the responsible
position is to be explicit about the boundary.

The protocol reduces a rule to executable form only where the rule
admits one of the shapes covered above (static formula, deferred
conditional, bounded discretion with structured residue, arithmetic
composition over substantive findings, Boolean composition over named
factual findings, partial statutory refusal under enumerated grounds,
multi-gate third-party-jurisdiction tests). Several large classes of
rule sit outside this frontier:

- **Causation in tort and contract** beyond simple but-for chains —
  apportionment, intervening acts, *Fairchild*-type material-
  contribution doctrines.
- **Genuinely ambiguous contractual construction** — where *Wood v
  Capita* candidate constructions are themselves contested at trial,
  rather than resolved upstream of the predicate (Trace #5 stipulates
  the construction; the protocol audits the structure of the result,
  not the construction).
- **Credibility findings on disputed witness testimony** — by
  construction not amenable to mechanical evaluation; the protocol
  takes such findings as inputs (cf. Trace #5's named-witness
  preponderance) but cannot substitute for them.
- **Quantum on disputed expert evidence** — competing expert
  valuations in damages quantum, transfer-pricing, IP licence rates.
- **Public-policy refusal grounds** under NY Convention Article V(2)(b)
  and equivalents — Trace #6 reproduces the partial-refusal
  *disposition* but the public-policy assessment itself stays in the
  human-judgment region.
- **Penal and quasi-penal sanction discretion** — the residue under
  Trace #3 is bounded; under Trace #6's public-policy assessment it is
  not bounded in the same sense.
- **Constitutional and quasi-constitutional review** of legislative
  competence or of treaty interpretation under VCLT art 31 — these
  rules turn on doctrinal judgment that has no formula equivalent.

The protocol is a calculator for the parts of the law that are
arithmetic or Boolean composition over named findings, plus an auditor
for the structure of the parts that are not. It is not a substitute for
substantive judicial reasoning, and it is not pitched as one. The
boundary is part of the contribution. Future rule modules will push the
boundary outward where they can; the modules that fail the boundary
will themselves be informative (they identify which doctrines lack
structural decomposability under the present formulation of the rubric).

## 6. The Roblox-MDL counterfactual

A separate companion study by the author, not distributed with this repository, codes 46 publicly-identified legal proceedings against Roblox Corporation as of 27 April 2026. The complaints concentrate on prevention failures (age verification, real-time moderation, cross-platform predator signals). In the author's preventability matrix, which scores whether a given safeguard could have prevented the alleged harm, human-in-loop review scores a mean of 0.23 and after-the-fact arbitration 0.00 across the 44 child-harm proceedings.

The dataset marks a limit of the Habeas Protocol. These are allegations in pleadings, coded by one author, and they were not selected to test a causal claim about tribunals and litigation. What they show is narrower: for this class of harm, better dispute resolution after the event would have changed little, because the alleged failures come before any dispute exists.

The protocol therefore applies where a tribunal already has jurisdiction and a dispute can be put to it. It is not offered as a remedy for platform-safety failures.

## 7. Comparators

The three operating tribunals scored above are the empirical anchor. Three further candidates fall on a spectrum:

**Estonia e-Residency.** A digital-jurisdiction case that anchors on a national EU member state but extends into a global commercial population. Estonian dispute resolution ultimately runs through Harju County Court for Estonian-law claims and through chosen-forum arbitration for international claims. The novel artefact is e-Residency's *identity* layer (PR1), which is the cleanest implementation of cryptographic identity-as-precondition for legal personhood currently operating at scale. Estonia is therefore a comparator on PR1, not on the tribunal layer.

**Próspera Arbitration Center** (Honduras ZEDE). Operating but speculative — the Honduran ZEDE legal framework was contested through 2024 and the political stability of the regime is a load-bearing assumption. Próspera's arbitration center has a published rule set (the Próspera Common Law Code) and a defined panel selection mechanism. It scores 2 on SP1 (the rule-makers and rule-appliers are formally distinct) and 1 on SP2 (the appeal path is internal). Próspera serves as the *design comparator* for what a fully greenfield digital-jurisdiction tribunal looks like.

**VARA** (Virtual Assets Regulatory Authority, Dubai). Operating but regulator-issued rather than judicial. Useful as a comparator for what happens when rule-making and enforcement are partially merged — VARA scores 1 on both system properties.

Notable absences from this list: VR/metaverse-native tribunals. They are outside the scope of this paper, which covers disputes the three courts already hear.

## 8. Verticals

Three commercial verticals are tractable from the three-tribunal anchor:

**8.1 Cross-border SaaS contracts.** Most SaaS revenue flows across jurisdictional lines, and most SaaS contracts contain a forum-selection clause that is in tension with the actual user base. DIFC's Court of First Instance and SICC routinely hear cross-border digital commercial matters; ADGM's English-law-via-statute substrate gives the tribunal a single, predictable governing-law answer for any contract that selects "English law" or "ADGM law." A computational layer that compiles standard SaaS-contract clauses (renewal notice, pro-rated refund on early termination, material adverse change clauses, indemnity caps) into Catala source against the named governing law gives both sides a deterministic dispute-evaluation tool *before* litigation issues.

**8.2 Stablecoin tracing.** DIFC's Digital Economy Court (rules in force since December 2022) has heard tracing claims involving stablecoin transfers across multiple wallets and jurisdictions (the *Techteryx* line of cases). The substantive doctrine is conventional equity — proprietary tracing through mixed funds (first-in-first-out, lowest-intermediate-balance, *Clayton's Case*) — but the evidence layer is novel: blockchain transaction logs are PR2-perfect (dated, attributable, append-only). The protocol can compile the tracing rule into a predicate that runs against the on-chain log directly. The deterministic answer is the *starting point* for the human ruling.

**8.3 AI-service liability.** Liability for harms caused by AI-service outputs is a doctrinal frontier that national courts are presently working through case-by-case. ADGM's English-law substrate gives the tribunal direct access to the *Donoghue* → *Caparo* line of duty-of-care reasoning, and to *Hedley Byrne* for negligent misstatement. Singapore courts use the *Spandeck* test instead. A computational layer that compiles the relevant test (proximity, foreseeability, fair-just-and-reasonable) into a structured evaluation against an event log of AI-service inputs and outputs gives the parties a predictable evaluation tool before the dispute hardens.

In each vertical the pitch is the same: the tribunal exists, the rule is articulable, the evidence is structured. The protocol is the bridge.

## 9. Limitations and next steps

**Grading.** This is the main weakness of the empirical part. All 186 scores come from one pass with one model, and both earlier sets of scores for the same judgments gave different numbers (§4.6). The scores also rise with the length of the text, which accounts for most of the difference between the courts (§4.1). The perturbation suite in §4.10, which would measure how stable the model is as a grader and whether it responds to the court's name, has not been run. The next step that matters most is for an independent human to score the 20-judgment sample in `data/irr/`, which ships with the model's scores (`coder_a.json`) and a blank sheet (`coder_b.template.json`). An LLM is excluded as Coder B by design. Until a human has done that, no score here is validated.

**Rubric limits.** Three primitives depend on where a line is drawn:

- **PR1 (Identity).** Full marks need residence, incorporation or capacity as well as names. Courts often record those in the case file and not in the published text, so PR1 measures the publication and not what the court knew.
- **PR2 (Evidence log).** Full marks need dated submissions. A judgment that leaves some of its evidence undated scores 1.
- **PR6 (Enforcement bridge).** Rubric-bound: case-management orders score 1 by design. The cut-line between "explicit bridge" and "implicit bridge" is in places a judgment call.

**Doctrinal coverage of traces.** Seven traces span the rule-shape spectrum (formula / conditional / bounded discretion / arithmetic composition / Boolean composition / partial statutory refusal / third-party-jurisdiction gate) in three common-law courts. Two doctrinal areas remain uncovered: (i) a duty-of-care decision where the rule itself turns on doctrinal lines like *Caparo* proximity (the `caparo_three_stage_test` module exists and ships with property tests, but is not yet anchored to a corpus case), and (ii) a true *meta-rule* decision — a jurisdictional challenge in which the rule applied is a rule about which rule applies. A future iteration would close both gaps.

**Two implementations.** Every rule module exists in Catala and in Python. `tests/differential_tests.py` sends the same random inputs through both and compares the results (192 comparisons, all equal at the time of writing). That is evidence of agreement on the inputs tried and not a proof of equivalence, and it says nothing about whether either version states the law correctly.

**Related computational-law DSLs.** Catala[^catala] is one of two mature programming languages targeting law. The other is L4[^l4-deontics], developed by the Legalese group together with the SMU Centre for Computational Law in Singapore. L4 differs from Catala in target and operators: it encodes *contracts* (and statutory obligations directly addressed to private actors) using deontic operators (`must`, `may`, `mustnot`) and explicit temporal modalities (`upon`, `when`, `before`, `after`), with an executable semantics in Maude. Catala, by contrast, encodes default-and-exception decision logic of the kind that statutes and tribunal rules-of-decision exhibit. The two stacks are naturally complementary — L4 captures *the contract side* (what obligations a transaction places on private parties), the present library captures *the judgment side* (how a tribunal applies a rule-of-decision to a fact pattern). Singapore is the natural empirical intersection: trace-06 (Singapore IAA s 31 + the *DKT v DKU* four-condition framework) is the kind of judgment-side gate against which an L4-encoded contract could in principle be checked for bisimilarity.

**Literate-programming methodology.** Following the methodology Merigoux et al. document at `book.catala-lang.org/en/3-5-lawyers-agile.html`, each `*.catala_en` rule module places the verbatim text of the source provision (statute, rule, or judicial passage) at the top of the file, with the Catala encoding annotated immediately alongside. A reader can read the file top-to-bottom and see the operative source text and its formalisation in one pass; correctness can be verified clause-by-clause rather than against a paraphrased summary. Each module's `_metadata.json` carries an `author`, `reviewers`, and `lawyer_of_record` field per `_certification.yaml`; the present submission ships every module at state `draft` (Hamza Qureshi as author) with the lawyer-of-record slot empty — the next workstream is pair-programming each module with a named admitted lawyer in the relevant jurisdiction, advancing modules through `submitted` → `reviewed` → `certified`.

**SICC sample.** SICC reaches n=80 through a two-pass scrape: an initial Firecrawl pull (April 2026) and a direct elitigation.sg pull (May 2026, `scripts/fetch_sicc_direct.py`). Every judgment in the scrape was scored, so the sample is recent output (2023–2026) and not a selection by claim type as at DIFC.

## 9.A Author statement, conflicts of interest, and AI grader provenance

**Author statement.** The author designed the v0.2 rubric, assembled the corpus by web scraping under a personal-research fair-dealing posture, ran the scoring (Claude Sonnet 5.6 on all 186 entries), authored the predicate library, and authored this paper. No external scoring, peer review, or independent replication has been performed at the time of writing. The IRR scaffolding under `data/irr/` ships the 20-judgment sample and grader template; closing it requires an independent human reviewer.

**Conflict of interest.** The author is the founder of Maxim Labs, a venture whose commercial proposition depends on the empirical findings reported here. This is disclosed because it is a load-bearing fact about how the work should be read: the rubric was designed by, the corpus assembled by, and the predicates authored by the same person whose commercial story benefits from high scores for these courts. The robustness checks in §4.6–§4.12 partially mitigate this by comparing graders on the same judgments, varying the scoring rules, and testing external correlation; none of them substitute for independent replication.

**Grader provenance.** Claude Sonnet 5.6 scored all 186 entries on 23 December 2026: 39 first, then the other 147 in a run that stopped at 115 records on a usage limit and was resumed about four hours later with the same command. The prompt, the hash of each source text and every raw response are kept under `data/grading_runs/2026-12-23-sonnet-5-6/`. These scores replace two earlier sets. One is a pass of 27 April 2026 over the 39 that was attributed to Claude Sonnet 4.5 without a log; its model, temperature and prompt fields had been filled in on 7 May 2026, and versions of this paper before 23 December 2026 stated them as fact. The other is the output of deterministic Python scripts on the 147: ADGM on 28 April 2026, SICC on 28 April (13) and 3 May 2026 (67).

**AI in the writing and the code.** Claude was also used to draft and edit text in this paper, to write code in the rule library, API, tests and dashboard, and to check citations. The full statement is the AI use disclosure that accompanies each submission. The author is responsible for the content.

**Training-data contamination.** Claude's training corpus may include some of these judgments. To the extent that the scores reflect recall of a judgment or of a court's reputation and not application of the rubric to the text, they are not independent of either. All 186 entries were scored with the court's name visible. The tribunal-blind perturbation in §4.10 is the empirical probe of this concern and has not been run.

## 10. Conclusion

The narrow contribution of this paper is empirical and constructive:
186 judgments scored against a six-primitive procedural-form rubric,
12 reusable rule modules compiled into Catala source plus pure-Python
reference evaluators (tested against each other on random inputs),
seven case traces that exercise those modules against real court
facts, a 30-instrument falsification set that demonstrates the rubric
can fail (and which classes it fails on), and a 90-slot peer-court
comparison set that tests rubric-translation beyond the DIFC/ADGM/SICC
family.

The broader claim the artifact supports is that procedurally well-
formed commercial courts already exist with the structural properties
("per-ruling primitives") a digital tribunal needs, and that
deterministic computational layering on top of those courts is
buildable today for arithmetic and Boolean composition over named
findings (§5.1–§5.7) without claiming to replace substantive judicial
reasoning (§5.9). All three courts score 2 on
both system properties. On the per-ruling primitives they average
between 1.33 and 1.58 out of 2 under one logged model run, so the typical
judgment meets the rubric in part. The scores depend heavily on the
grader (§4.6) and on the length of the text (§4.1), do not rank the
courts, and have no established
external validity (§4.12). The traces do not depend on these scores.

The artifact does not, by itself, build a "legal operating system."
It builds the rule library and the empirical scaffold that a
legal-OS proposal would need to start from. Whether the same procedural
form extends, under modified system properties, to non-tribunal
authorities (regulators, registry-operators) and what happens at the
substantive-judgment boundary (§5.9) are the next questions. The
present contribution is the audit and the rule library, not the
operating system.

## 11. Negative results

In the same spirit as the Boundary discussion (§5.9), this section
reports results that did not survive the robustness checks above, did
not match the original framing, or were attempted and abandoned. The
intent is to make visible what would otherwise be invisible to a reader
of the final manuscript.

**Coding-procedure framing.** No human inter-rater reliability has
been performed on any subset. One model scored all 186 entries, which
does not substitute for an independent human coder. The checks in §4.10
and §4.11 that would test the model as a grader have not been run.

**Grader stability (H1) and the first headline.** Earlier versions
reported DIFC 1.72, ADGM 1.91 and SICC 1.85, called the scores stable
across graders and described all three courts as near the ceiling. One
logged model run over all 186 entries gives 1.33, 1.50 and 1.58. On the 147
judgments that regex scripts had scored, exact agreement is 56%
(weighted κ = 0.03), and H1 fails its stop rule. The near-ceiling claim
was a product of the regex grader and is withdrawn (§4.6).

**Expected ordering (H6).** The analysis plan expected
DIFC < SICC < ADGM. The order found is DIFC < ADGM < SICC, in the
headline and in every variant except one tie (§4.7).

**Differences between courts.** The gaps between the three court means
exclude zero, but with the length of the text held fixed none of them
does (§4.1). The scores give no evidence that one court meets the rubric
better than another for documents of the same length.

**SICC PR4 regex.** The regex in `scripts/triage_sicc.py` scored
PR4 = 1.55 across the 80 SICC entries because it missed narrative-style
grounds of decision. The model scores it 1.96. Correcting the known flaw
did not raise the SICC mean, because the model scored the other five
primitives lower.

**Trace divergence stances.** Earlier drafts framed the trace-1, -4,
and -6 divergences as "the protocol surfaces gaps in the court's order"
without distinguishing court errors from predicate scope limits. Each
trace's `discrepancy.json` now carries an explicit `stance` field:
- Trace #1: `court_clerical_error` — Schedule of Reasons sums to AED
  7,121.75; operative paragraph states AED 7,127.75; we conclude the
  operative paragraph contains a 6-AED clerical error.
- Trace #4: `predicate_scope_limit` — court applies an inclusive-
  endpoint daycount convention (610 days) that the predicate did not
  model (609 days). Recorded as a daycount convention the predicate
  does not model, not as a court error.
- Trace #6: `partial_finding_diagnostic` — the court found the
  application "allowed in part" with three named sub-paragraphs
  excised. The predicate reproduces the disposition exactly; the
  "diagnostic" is the predicate's surfacing of the per-sub-paragraph
  reasoning structure, not a divergence.

**Inter-rater reliability.** The IRR protocol scaffolded under
`data/irr/` is open work. No human Coder B has graded the 20-judgment
sample. Test-retest (§4.10), once run, would measure grader stability, not
inter-rater reliability against an independent observer.

**Practitioner review of rule modules.** All 12 rule modules ship at
state `draft` in `rules/_certification.yaml`. No admitted-lawyer review
has occurred for any module; the `lawyer_of_record` field is empty for
all 12. Rule encodings are correct against the source text the author
read but have not been validated against current practitioner usage in
the relevant jurisdictions.

**Construct validity.** External-correlate testing in §4.12 is the
single test that connects the rubric to anything outside itself. It
returned no correlation with citations and a weak one with appeal status
that is indistinguishable from chance within courts. On present evidence
the rubric measures procedural form in the published text and has no
demonstrated external validity against an independent metric.

**Negative falsification cases.** The rubric does not separate every
non-court from every court. Thirteen of the 30 falsification entries
score above the lowest-scoring court ruling in the corpus (1.00, a
DIFC costs order). Five of the six regulator notices (class C)
score 2.00, above all three tribunal means, and the specialised panels
(class E, the positive control) average 1.78, also above all three.
Classes C and E scoring high is the designed control, but
it means the per-ruling primitives alone cannot tell a regulator from
a court; that distinction rests on SP1. All 30 scores are
author-assigned class defaults rather than per-instrument
measurements (§4.3).

## 12. Analysis plan and stop rules

The analysis pipeline and stop rules are set out in
`PREREGISTRATION.md`. That file and the first results of the static
analyses (H1, H6, H8) were committed together, so for those three it
is an analysis plan published with its results and not a
pre-registration. The API-dependent analyses (H2 to H5, H7) had not
been run when the plan was committed and have not been run since, so
their stop rules do precede any result. Nothing is timestamped by a
third party. Any result that fails its stop rule is reported as a
failure of that stop rule, not omitted: S1 fails
(§4.6), S6 records that the expected ordering does not hold (§4.7), and
H8 clears its bar by 0.0006 on a result we do not treat
as validation (§4.12). The later amendments, including the decision to
score all 186 entries with the model, are in §6 of that file.

**Stop rules** (full text in `PREREGISTRATION.md` §1; the eight
hypotheses H1–H8 each map to a specific stop rule):

1. *(S1) Grader-type stability (H1).* Within ADGM, if LLM (n=7) and
   regex heuristic-graded (n=53) means differ by > 0.20 on the
   overall or > 0.30 on any single primitive, the headline ADGM mean
   is re-reported per grader type rather than pooled. Triggered: on the
   same 53 judgments, 0.41 overall and more than 0.30 on PR1, PR2, PR5
   and PR6 (§4.6).
2. *(S2) Test-retest stability (H2).* If exact-match agreement
   (Claude vs Claude on identical prompt) is below 80% on any
   primitive, OR weighted Cohen's κ falls below 0.6, that primitive
   is reported as unstable.
3. *(S3) Tribunal-blind robustness (H3).* If grading with tribunal
   name, neutral citation, judge, and caption stripped produces a
   > 0.20 mean shift on any tribunal, the headline is re-reported as
   identity-sensitive and the tribunal-blind result becomes the
   headline.
4. *(S4) Model-size robustness (H4).* If Opus-vs-Haiku perturbation
   produces a > 0.30 mean shift on any primitive, that primitive is
   flagged model-dependent.
5. *(S5) Prompt-rephrase robustness (H5).* If the rephrased prompt
   produces a > 0.20 mean shift on any primitive, that primitive is
   flagged prompt-sensitive.
6. *(S6) Internal robustness (H6).* If the DIFC < SICC < ADGM
   ordering reverses or collapses to a tie under any LOPO drop,
   threshold collapse, or single-tribunal LOTO falsification
   baseline, the result is reported in §4.7. Triggered: the order
   found is DIFC < ADGM < SICC.
7. *(S7) Sub-rubric coherence (H7).* If the Claude-proposed
   alternative rubric (i) produces a different headline ordering, OR
   (ii) shifts any tribunal mean by more than 0.20, that divergence
   becomes a parallel headline rather than a coherence note.
8. *(S8) External correlate (H8).* If all three external
   correlations are null (|ρ| ≤ 0.10) and none reach |ρ| ≥ 0.20 in
   either direction, external validity is reported as not
   established by this analysis. A single ρ ≥ 0.10 in the predicted
   direction on any of the three metrics passes. Passes at 0.1006;
   external validity is still reported as not established (§4.12).

**Open audit invitation.** Anyone who wishes to re-grade the corpus
under their own rubric, or to add a
second run or a human one, is invited to do so. The Docker image at
the project root runs `make test` in one command.
Open a GitHub issue with the tag `replication-attempt` to coordinate.
The author will accept co-authorship offers from any independent party
who re-scores the corpus end-to-end and publishes their results.

---

## Appendix A — Numbers

- Entries scored: **186** (32 DIFC, 74 ADGM, 80 SICC), all by Claude Sonnet 5.6 in the logged run of 23 December 2026
- DIFC overall mean: **1.33 / 2.00** (n=32) [1.28, 1.39]
- ADGM overall mean: **1.50 / 2.00** (n=74) [1.46, 1.55]
- SICC overall mean: **1.58 / 2.00** (n=80) [1.54, 1.61]
- Combined overall mean: **1.51 / 2.00** (n=186)
- Superseded scores: regex 1.88 on 147 entries, where the model gives 1.54; unlogged model pass 1.76 on 39 entries, where the logged run gives 1.38
- Agreement with the regex: 56% exact, 98.4% within one point, weighted κ 0.03 (882 cells). With the unlogged pass: 52% exact, 98.7% within one point, weighted κ 0.25 (234 cells)
- All three tribunals on system properties: **2 / 2**
- Trace #1 predicate: **AED 7,121.75** (operative AED 7,127.75 — 6 AED clerical gap)
- Trace #2 predicate at 92 days late: **AED 78,527.69** (principal AED 76,785.81)
- Trace #3 structured-discretion residue: **AED 8,914.80** (≈ 6.92% of AED 128,914.80 claimed)
- Trace #4 net principal: **AED 10,500.96** (court matched exactly); interest at 609 calendar days = AED 876.04 vs court's 610-day inclusive-endpoint = AED 877.48
- Trace #5 Xetech v Pulsar (ADGM, [2026] ADGMCFI 0006, Heath KC) — Boolean composition over Wood v Capita / Ladd v Marshall: judgment GBP 409,870 + costs USD 125,483.84, counterclaim dismissed — all reproduced
- Trace #6 GNC Holdings v ONI Global ([2025] SGHC(I) 25, SICC) — partial NY Convention refusal under Singapore IAA s 31; para 185(a)–(c) reproduced exactly
- Trace #7 Techteryx v IG (DIFC Digital Economy Court) — third-party-jurisdiction gate (Norwich Pharmacal + Bankers Trust + RDC 28.52); USD 456M alleged; operative order reproduced
- Rule library: **12 Catala modules** (16 named scopes), all green under `catala interpret --no-stdlib`; **1980 property-test invariants** pass under random inputs against conjunctive / monotonicity / disposition properties
- Raw-document linking: all **186** entries are linked to source text on disk (of 549 judgments pulled: 295 DIFC, 174 ADGM, 80 SICC). Two DIFC orders (CFI 039/2025, CFI 007/2026) have a saved copy but no working public address

## Appendix B — Files

- `data/judgments.json` — 186 entries (v0.1 + v0.2 scores where applicable)
- `data/primitives.json` — v0.2 rubric + v0.1→v0.2 mapping
- `data/schema.json` — JSON Schema for entries
- `data/grading_runs/` — prompt, settings and raw response for every entry
- `data/sources.md` — corpus provenance
- `data/falsification_set.json` + `data/falsification_results.md` — 30-instrument falsification check across 5 classes (§4.3); generated by `scripts/build_falsification_set.py` and `scripts/analyse_falsification.py`
- `data/comparison_set.json` + `data/comparison_results.md` — 90-slot peer-court comparison across 3 courts × 30 case-type slots (§4.4); generated by `scripts/build_comparison_set.py` and `scripts/analyse_comparison.py`
- `data/irr/` — 20-judgment stratified subsample for inter-rater-reliability check (`sample.json`, `coder_a.json`, `coder_b.template.json`); κ runner `scripts/score_irr.py`; protocol in `data/irr/README.md`
- `spike/trace-01/` through `spike/trace-07/` — Catala source, Python evaluator, event log, JSON output, and structured `discrepancy.json` per trace; verified by `scripts/build_trace_discrepancies.py --verify` (3 of 7 flagged: trace-01 clerical, trace-04 daycount, trace-06 partial-finding)
- `rules/` — 12 Catala rule modules (16 scopes), each with companion `<module>_eval.py` (pure-Python reference evaluator), `<module>_conformance.py` (hand-written cases for the Python evaluator), `<module>_source.yaml` (version pin: source URL, retrieved sha256, in-force-from, expiry reminder), `<module>_metadata.json`, and `<module>__<scope>.schema.json` (auto-generated). Modules: `difc_rdc_part_38`, `difc_rdc_38_19_indemnity`, `difc_practice_direction_4_2017`, `difc_third_party_disclosure`, `adgm_cpr_admissions`, `adgm_cpr_summary_judgment`, `adgm_arbitration_regulations_2015` (two scopes: `ADGMRecognition`, `ADGM_S62_2_Adjournment`), `english_contract_interpretation`, `caparo_three_stage_test`, `ladd_v_marshall`, `sg_iaa_s_31` (four scopes: `IAA_S31_Refusal`, `DKTvDKUChallenge`, `IAA_S31_5_Adjournment`, `IAA_S31_2_c_InfraPetita`), `uae_civil_code_art_390`. Source-version drift checker at `scripts/check_rule_drift.py`. Certification spec at `rules/_certification.yaml`; claim-type registry at `rules/_claims.json`; jurisdiction map at `rules/_jurisdictions.json`. Pattern documentation in `rules/REFACTOR.md`.
- `dashboard/` — 7 interactive pages: Atlas (`index.html`), single-rule playground, multi-rule dispute simulator, rule authoring wizard, evidence ingestion, cross-border conflict-of-laws routing, OpenAPI 3.0 reference (`api.html`).
- `api/server.py` — 18-endpoint Postgres-backed API; `api/openapi.yaml` — OpenAPI 3.0 spec.
- `clients/python/`, `clients/typescript/` — first-party clients wrapping every endpoint.
- `db/schema.sql` — 8 tables, 3 views, FTS index; `rule_runs` audit table.
- `tests/` — `property_tests.py` (1980 property checks on random inputs), `differential_tests.py` (Catala against Python), `api_tests.py`, and guard tests.
- `LICENSE`, `LICENSES/`, `CONTRIBUTING.md`, `SECURITY.md`, `TRADEMARK.md`, `TAKEDOWN.md` — open-source governance: MIT (code) + Habeas Protocol Structured-Metadata Licence v1 (non-commercial research, takedown-respecting; `data/raw/` source judgments are gitignored on ToS grounds) + Mozilla/Rust-style trademark policy + private vulnerability disclosure + 7-day takedown commitment.
- `scripts/` — corpus pipeline (`fetch_*`, `strip_html`, `triage_*`, `grade_borderline`, `merge_*`, `apply_metadata_corrections`, `validate_corpus`, `migrate_to_postgres`), analyses (`compute_bootstrap_ci`, `analyse_*`, `external_correlate`, `select_irr_sample`, `score_irr`) and rule tooling (`build_rule_schemas`, `bootstrap_rule_metadata`, `check_rule_drift`, `build_trace_outputs`, `build_trace_discrepancies`).

## References

[^catala]: Merigoux, Denis; Chataing, Nicolas; Protzenko, Jonathan. "Catala: A Programming Language for the Law." *Proceedings of the ACM on Programming Languages* 5, ICFP (August 2021): 1–29. https://catala-lang.org

[^l4-deontics]: Watt, S. J.; Goodenough, O.; Wong, M. W. "Deontics and Time in Contracts: An Executable Semantics for the L4 DSL." In *Legal Knowledge and Information Systems (JURIX 2023)*, IOS Press. https://doi.org/10.3233/FAIA230954. The L4 DSL is developed by Legalese (`legalese.com`) together with the SMU Centre for Computational Law (`github.com/smucclaw`).

[^difc]: Dubai International Financial Centre Courts, *Rules of the DIFC Courts (RDC)* (as amended). Establishment via Dubai Law No. 12 of 2004 and Dubai Law No. 9 of 2004. Digital Economy Court announced December 2021; its rules (RDC Part 58) in force from December 2022. https://www.difccourts.ae

[^adgm-aelr]: Abu Dhabi Global Market, *Application of English Law Regulations 2015*. Establishment via Abu Dhabi Law No. 4 of 2013 (as amended by Abu Dhabi Law No. 12 of 2020). https://www.adgm.com

[^adgm-cpr]: Abu Dhabi Global Market Courts, *Court Procedure Rules 2016* (as amended).

[^sicc]: Singapore International Commercial Court, established 2015 as a division of the Singapore High Court; *Singapore International Commercial Court Rules 2021*. https://www.judiciary.gov.sg/sicc

[^uae-civil]: United Arab Emirates *Civil Transactions Law*, Federal Law No. 5 of 1985 (as amended), Article 390 (judicial variation of agreed compensation upon application). Replaced from 1 June 2026 by Federal Decree-Law No. 25 of 2025; the judgment traced here applies the 1985 law.

[^nyc]: *Convention on the Recognition and Enforcement of Foreign Arbitral Awards*, opened for signature 10 June 1958, 330 UNTS 3 (entered into force 7 June 1959). The "New York Convention." 172 contracting states as of 2026.

[^fuller]: Fuller, Lon L. *The Morality of Law* (rev. ed., New Haven: Yale University Press, 1969). The eight desiderata of legality: generality, promulgation, prospectivity, clarity, non-contradiction, possibility of compliance, constancy through time, congruence between official action and declared rule.

[^hart]: Hart, H.L.A. *The Concept of Law* (Oxford: Clarendon Press, 1961; 2nd ed. with postscript, 1994). Primary rules impose duties on subjects; secondary rules confer powers to make, change, and apply primary rules (rule of recognition, rules of change, rules of adjudication).

[^caparo]: *Caparo Industries plc v Dickman* [1990] UKHL 2, [1990] 2 AC 605. Three-stage duty-of-care test: foreseeability, proximity, and fair, just and reasonable.

[^hedley]: *Hedley Byrne & Co Ltd v Heller & Partners Ltd* [1963] UKHL 4, [1964] AC 465. Liability for negligent misstatement causing pure economic loss.

[^arnold]: *Arnold v Britton* [2015] UKSC 36, [2015] AC 1619. Principles of contractual interpretation; objective meaning + business common sense.

[^wood]: *Wood v Capita Insurance Services Ltd* [2017] UKSC 24, [2017] AC 1173. Iterative process of contractual interpretation — language, business common sense, factual matrix; refines the *Rainy Sky* / *Arnold* framework. Applied by the ADGM Courts through the AELR.

[^rainy]: *Rainy Sky SA v Kookmin Bank* [2011] UKSC 50, [2011] 1 WLR 2900. Where contract language has two possible meanings, the court adopts the one consistent with business common sense.

[^ladd]: *Ladd v Marshall* [1954] EWCA Civ 1, [1954] 1 WLR 1489. Three-prong test for admitting fresh evidence on appeal: (i) reasonable diligence, (ii) important influence, (iii) presumably credible. Conjunctive — failure of any one prong defeats admission.

[^iaa]: Singapore *International Arbitration Act 1994* (2020 Rev Ed). Section 31 enacts the New York Convention Article V refusal grounds for foreign-arbitral-award enforcement in Singapore.

[^dktdku]: *DKT v DKU* [2025] SGCA 23, [2025] 1 SLR 806. Four-condition framework for "infra petita" challenges to arbitral awards set out by the Singapore Court of Appeal in a setting-aside application under s 48(1) of the Arbitration Act 2001. *GNC v ONI* applies the same framework to natural-justice objections under s 31 of the International Arbitration Act.

[^gnc]: *GNC Holdings LLC v ONI Global Pte Ltd* [2025] SGHC(I) 25 (Chua Lee Ming J, Simon Thorley IJ, James Allsop IJ; 21 October 2025). SICC OA 9/2025. Partial refusal of enforcement of a foreign arbitral award under SG IAA s 31; first SICC trace in this corpus (Trace #6).

[^techteryx]: *Techteryx Ltd v IG (BVI) Limited and others*, DIFC Digital Economy Court, Black KC (3 April 2026). Dispute alleging diversion of USD 456M of stablecoin reserves; three independent disclosure routes (Norwich Pharmacal, Bankers Trust, RDC 28.52) over a non-party financial institution, all three made out. Trace #7.

[^norwich]: *Norwich Pharmacal Co v Customs and Excise Commissioners* [1974] AC 133 (HL). Equitable jurisdiction to compel a non-party who has become "mixed up" in wrongdoing to disclose information.

[^bankers]: *Bankers Trust Co v Shapira* [1980] 1 WLR 1274 (CA). Pre-action discovery against banks where claimant alleges fraud and seeks to trace funds.

[^vara]: Dubai Virtual Assets Regulatory Authority, established by Dubai Law No. 4 of 2022 Regulating Virtual Assets. https://www.vara.ae

[^kleros]: Ast, Federico, and Clément Lesaege. "Kleros: A Decentralized Justice Protocol for the Internet" (Kleros white paper, v2.0.2, 2018). https://kleros.io

## Citation

```
Maxim Labs, "Habeas Protocol: An Empirical Analysis of DIFC, ADGM, and
Singapore SICC as Working Prototypes for Constitutional Digital Tribunals,"
v0.2 (May 2026, revised December 2026).
```
