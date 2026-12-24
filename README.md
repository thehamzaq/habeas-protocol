# Habeas Protocol

> ### **Live dashboard:** **<https://thehamzaq.github.io/habeas-protocol/dashboard/>**
>
> Interactive view of all 186 scored judgments, the 12 executable Catala rule modules, the rule playground, and the read-only API explorer. No install required.

A measurement framework + open-source rule library for the *computational legitimacy* of commercial courts that already handle digital and cross-border disputes. Built on three working tribunals: the **DIFC Courts** in Dubai, the **ADGM Courts** in Abu Dhabi, and the **Singapore International Commercial Court (SICC)**.

## In plain English

When a deal goes wrong online (a smart-contract exit, a SaaS dispute across three continents, a digital-asset hack), the usual proposal is a brand-new "Web3 tribunal". This project starts from tribunals that already exist and works on the software they lack.

DIFC and ADGM are real common-law courts inside special economic zones in the UAE; SICC is a division of the Singapore High Court. They publish their judgments, cite specific rules, and produce orders that can be enforced abroad: judgments through bilateral treaties, reciprocal-enforcement statutes and common-law recognition, and awards made under the same forum's arbitration rules through the New York Convention's 172 contracting states.[^nyc] What they don't have is a way for software to replay the calculable part of their reasoning: take the facts the court found, run them through the rule it applied, and get the same answer.

This repo does four things:

1. **Measures.** It scores 186 published judgments from the three tribunals against six "per-ruling primitives" a digital court must satisfy (Are the parties identified? Is the evidence dated? Is the rule cited with version? etc.) plus two architectural properties (separation of powers, appeal path).
2. **Falsifies.** It scores a 30-instrument falsification set: sealed arbitral awards, on-chain DAO "tribunals," regulator notices, platform adjudicators, UDRP panels. The aim is to show the rubric *can* fail and to identify the cells that distinguish a court from a non-court. Includes a positive-control class (UDRP and similar specialised panels) the rubric does NOT mark down. Scores in this set are assigned by the author per class (`grader_type: author_class_default`), not graded per instrument.
3. **Encodes.** It rewrites 12 of the corpus rules into Catala source plus a pure-Python reference evaluator (`{catala, py, conformance}` triples for all 12). A differential test sends the same random inputs through both versions and compares the results. Seven case traces run end-to-end; six reproduce the court's principal output exactly and the seventh bounds a structured-discretion residue by design (Trace #3, ~6.92% of the claim). Each rule module pins a specific version of its source instrument; `make drift` compares it with the live URL.
4. **Bounds.** It is explicit about what does NOT compile: causation beyond simple but-for, ambiguous contractual construction, witness credibility, expert-quantum, public-policy refusal, sanction discretion, constitutional review. The protocol calculates the deterministic parts and marks where the rest needs a human decision.

What the scoring found, and what it did not:

- **It separates courts from three of five other kinds of adjudicator.** Sealed awards, on-chain tribunals and platform adjudicators score clearly below the three courts. Regulator notices and specialised panels score higher than them; specialised panels are the control that shows the rubric measures procedural form and not pedigree. These 30 scores are author-assigned class defaults, not per-instrument measurements.
- **It does not rank the three courts.** One logged model run scored every judgment (DIFC 1.33, ADGM 1.50, SICC 1.58 out of 2), but the three samples hold different kinds of ruling, no person has checked a score, and changing the grader moved the same judgments by about a third of a point.

The rule library and the traces do not depend on these scores. The computational layer can be built today for the arithmetic-and-Boolean parts of court decisions, on top of the legal substrate that already exists.

## Thesis in one paragraph (academic version)

Most "Web3 dispute resolution" proposals try to invent a tribunal from scratch. The thesis here is the inverse: **the tribunals already exist; what is missing is the computational layer.** DIFC and ADGM are common-law courts inside special economic zones in the United Arab Emirates; SICC is a division of the Singapore High Court staffed partly by international judges. All three operate with versioned rules, dated evidence, separation of powers, and rulings that carry an explicit enforcement bridge beyond the tribunal (reciprocal-enforcement statutes, UAE federal recognition, and, for arbitral awards, the New York Convention). This repository scores 186 judgments from the three tribunals against six per-ruling primitives a digital tribunal must satisfy, compiles **twelve rules from the corpus into executable Catala predicates and seven full case traces, six of which reproduce the courts' principal output exactly while the seventh bounds a discretion residue by design**, and exposes the deterministic predicate cores as a reusable rule library plus a public dashboard, a Postgres-backed read-only API, a schema-driven rule playground, and first-party Python + TypeScript clients.

## What's inside

### Empirical (n=186)

186 judgments scored against the v0.2 primitives by one grader: Claude Sonnet 5.6, one pass over the full text of each, on 23 December 2026. The prompt and every raw response are in `data/grading_runs/`. The run replaced earlier scores (39 from an unlogged LLM pass, 147 from regex scripts), which are kept in `coding.superseded_scores`.

No entry has been scored by a person; `data/irr/` holds the sample and blank sheet for that. Details: [`GRADING_SPEC.md`](./GRADING_SPEC.md) and [`data/PROVENANCE.md`](./data/PROVENANCE.md).

| Primitive | DIFC (n=32) | ADGM (n=74) | SICC (n=80) | What it tests |
|---|---:|---:|---:|---|
| **PR1 Identity** | 1.00 | 1.42 | 1.54 | parties unambiguous, counsel of record |
| **PR2 Evidence log** | 1.44 | 1.27 | 1.26 | dated submissions, attributable record |
| **PR3 Rule bind** | 1.41 | 1.88 | 1.93 | specific clause + version cited |
| **PR4 Procedure** | 1.34 | 1.85 | 1.96 | notice + hearing + decision documented |
| **PR5 Ruling** | 1.72 | 1.59 | 1.69 | operative outcome unambiguous |
| **PR6 Enforcement bridge** | 1.06 | 1.01 | 1.10 | path to compulsion outside tribunal |
| **Overall** | **1.33** | **1.50** | **1.58** | |
| Bootstrap 95% | 1.28 to 1.39 | 1.46 to 1.55 | 1.54 to 1.61 | |

All 186 entries average 1.51.

System properties (architectural, scored once per institution):

| | DIFC | ADGM | SICC | VARA | Próspera | Kleros |
|---|---|---|---|---|---|---|
| **SP1 Separation of powers** | 2 | 2 | 2 | 1 | 2 | 0 |
| **SP2 Appeal path** | 2 | 2 | 2 | 1 | 1 | 0 |

All three tribunals score 2/2 on both system properties.

**How to read it.**

- **The differences are not a ranking of court quality.** One grader now scores every court, so the grader no longer explains the gaps. The length of the documents largely does. The median DIFC text is about 4,100 characters, against 27,200 at ADGM and 59,300 at SICC, and longer texts score higher in every court (ρ = 0.44 to 0.59). At equal length the DIFC to SICC gap falls from 0.25 to 0.03 [−0.05, 0.10], and no gap between courts can be told from zero (`data/robustness/length.json`).
- **The level depends on the grader.** The same 147 judgments average 1.88 by regex and 1.54 by the model. On the 53 ADGM entries set aside to test this, the shift is 0.41, twice the limit in the project's own stop rule.
- **The enforcement bridge is the lowest primitive at ADGM and SICC and second lowest at DIFC.** Only 11 of 186 judgments get full marks for naming a route to enforcement.
- **The model run is not yet shown to be repeatable,** and the model could see which court it was scoring.

**Limits.** The analysis plan expected DIFC < SICC < ADGM; the result is DIFC < ADGM < SICC. External validity is not established: the mean does not track later citations (ρ = +0.04) and its correlation with being appealed (ρ = +0.10) is no larger than chance within courts. See [`paper.md`](./paper.md) §4.6, §4.7 and §4.12.

### Constructive: seven executable traces

Each trace lifts a rule from the corpus into [Catala][^catala] source plus a Python predicate evaluator and runs it against an event log of the case facts. The seven traces cover different rule shapes across three common-law courts:

- **Trace #1, pure formula.** [`spike/trace-01/`](./spike/trace-01/). DIFC RDC[^rdc] Part 38 standard-basis costs, applied to *Atul Dhawan v Ramzi El Jaouhari* (CFI 058/2024). Predicate computes **AED 7,121.75**, the sum of the components in the Schedule of Reasons (which prints the total claimed as "AED 7121.5"). The operative paragraph states AED 7,127.75, **a 6 AED clerical gap** in the order that the calculation brings out.

- **Trace #2, deferred conditional.** [`spike/trace-02/`](./spike/trace-02/). RDC 38.40 + Practice Direction 4/2017 from *Oberlin v Ovidiu* (ARB 008/2026): a 14-day payment window, 9% per annum interest if missed, computed retroactively from the date of the order rather than from the deadline. Five scenarios pass: on time, at the deadline, and 1, 61 and 92 days late. The 80% discretion + 14-day deadline + 9% interest structure recurs verbatim across adjacent DIFC arbitration costs orders.

- **Trace #3, bounded discretion.** [`spike/trace-03/`](./spike/trace-03/). Indemnity-basis costs review from *Taylor v Yao Affi* (ENF 271/2025). In English costs law, the *standard basis* allows the court to disallow disproportionate costs even if reasonably incurred; the *indemnity basis* strips proportionality and leaves only reasonableness, which is not formulaic. The predicate triages each defendant objection into one of four buckets: mechanically disposed (no specific line item named), held to zero on evidence, deterministic reduction with named amount, or requires human judgment. Court reduced AED 128,914.80 → AED 120,000. The difference, **AED 8,914.80 or about 6.92% of the claim**, is judicial discretion that the rule does not compute.

- **Trace #4, composition over substantive findings.** [`spike/trace-04/`](./spike/trace-04/). Substantive contract dispute from *Projeco v Ideacrate* (ADGMCFI-2024-320, Justice Heath KC). UAE Civil Transactions Law Article 390 (liquidated-damages cap)[^uae-civil] + ADGM CPR Rule 42 (admissions)[^adgm-cpr] + ADGM Civil Evidence Regulations §§ 181–182 (set-off). Predicate takes human substantive findings as inputs (97 days of critical delay, smoke management within scope, repair counterclaim not proven) and composes them deterministically: liquidated-damages cap → counterclaim set-off → net principal → pre-judgment interest. **Net principal AED 10,500.96 reproduces the court exactly.** Pre-judgment interest at 609 calendar days computes AED 876.04; the court's AED 877.48 corresponds to 610 days. That is a daycount convention, not an error by the court.

- **Trace #5, conjunctive logical composition.** [`spike/trace-05/`](./spike/trace-05/). Software-development contract dispute from *Xetech v Pulsar* (ADGMCFI-2024-158, Justice Heath KC, [2026] ADGMCFI 0006). English contractual interpretation (*Wood v Capita Insurance Services* applying *Rainy Sky*) + *Ladd v Marshall* three-prong fresh-evidence test + Assignment Agreement clauses 2(b), 7, 10. The first trace whose rule is **structurally Boolean** rather than arithmetic. Predicate composes three conjunctive tests: clause alignment (3/3 point to payment-before-transfer), named-witness preponderance (6:2; both dissenters lacked DevOps access), Ladd v Marshall (fails on prong (a), so the rest is not reached). **Judgment Sum GBP 409,870, costs USD 125,483.84, counterclaim dismissed: all match.** The three clause readings are inputs from the judgment. The predicate checks how they combine.

- **Trace #6, partial statutory refusal.** [`spike/trace-06/`](./spike/trace-06/). NY Convention recognition under Singapore IAA s 31 from *GNC Holdings v ONI Global Pte Ltd* (SIC/OA 9/2025, [2025] SGHC(I) 25; Chua Lee Ming J, Simon Thorley IJ, James Allsop IJ). The first SICC trace and the first to express a *partial* refusal of enforcement: of four pleaded grounds, three dismissed in full, one allowed in part, with three named sub-paragraphs of the Tribunal's Order 3 excised because the parties were not afforded an opportunity to be heard on their specific terms. Disposition reproduces para 185(a)–(c) exactly: application allowed in part; Order 3(d)(ii), (d)(iii), (f) not enforced; the rest enforced. It extends the traces to a third common-law court and to a treaty-based refusal test.

- **Trace #7, third-party disclosure gate.** [`spike/trace-07/`](./spike/trace-07/). *Norwich Pharmacal* + *Bankers Trust* + DIFC RDC 28.52, applied to a digital-asset tracing dispute (DEC 001/2025) before DIFC's *Digital Economy Court*. The first trace to combine a constructive-trust threshold, an innocent-mixed-up-party gate, and the DIFC's third-party disclosure rule into one decision tree. Any one of the three routes is enough. The outcome matches the operative order; the order and the reasons give the two disclosure deadlines the other way round (14 and 21 days), and the trace follows the order.

### Rule library: twelve reusable Catala modules

[`rules/`](./rules/) factors the deterministic computational cores out of the traces into reusable Catala modules. Each module ships with a Clerk-compatible test suite (`#[test]` scopes, both the canonical case and contrary-branch demonstrations), a generated JSON schema (input/output shapes for tooling), and is wired into CI alongside the traces.

> **Sibling stack.** Catala[^catala] (judgment-side, statute-and-tribunal logic) is complemented in Singapore by the L4 DSL[^l4-deontics] (contract-side, deontic-and-temporal logic) developed by Legalese with the SMU Centre for Computational Law. The SICC trace in this repo (`spike/trace-06/`), Singapore IAA s 31 with the *DKT v DKU* four-condition framework, is the kind of judgment-side gate against which an L4-encoded contract could in principle be checked for bisimilarity.

| Module | Source | Used in |
|---|---|---|
| `difc_rdc_part_38` | DIFC RDC Part 38 standard-basis costs assessment | Trace #1 |
| `difc_practice_direction_4_2017` | DIFC PD 4/2017 (Interest on Judgments) + RDC 38.40 (14-day deadline) + 80% practice convention | Trace #2 |
| `difc_rdc_38_19_indemnity` | DIFC RDC 38.17 + 38.19, indemnity-basis costs (proportionality stripped) | Trace #3 |
| `uae_civil_code_art_390` | UAE Civil Transactions Law Art 390(2), liquidated-damages cap (1985 law, replaced from 1 June 2026) | Trace #4 |
| `adgm_cpr_admissions` | ADGM Court Procedure Rules 2016, admissions and set-off arithmetic | Trace #4 |
| `english_contract_interpretation` | *Wood v Capita* / *Rainy Sky* contractual-interpretation test | Trace #5 |
| `ladd_v_marshall` | *Ladd v Marshall* [1954] 1 WLR 1489 fresh-evidence three-prong test | Trace #5 |
| `sg_iaa_s_31` | Singapore IAA s 31 (NY Convention Article V grounds) + DKT v DKU four-condition framework | Trace #6 |
| `difc_third_party_disclosure` | *Norwich Pharmacal* + *Bankers Trust* + RDC 28.52 third-party gate | Trace #7 |
| `adgm_cpr_summary_judgment` | ADGM CPR summary-judgment threshold | reusable |
| `adgm_arbitration_regulations_2015` | ADGM Arbitration Regulations 2015, set-aside and recognition | reusable |
| `caparo_three_stage_test` | *Caparo v Dickman* [1990] duty-of-care three-stage test | reusable |

## Why these three tribunals

| | DIFC Courts | ADGM Courts | SICC |
|---|---|---|---|
| Founded | 2004 | 2013 (courts open since 2016) | 2015 |
| Law system | Common-law (own statutes + Practice Directions) | Common-law (English law applied wholesale via the *Application of English Law Regulations 2015*[^adgm-aelr]) | Common-law (Singapore law; international judges may apply foreign law) |
| Digital court | Digital Economy Court (announced 2021; rules from December 2022) | Full eCourts platform from 2018 | Cross-border commercial cases since 2015 |
| Judgment publication | HTML on-page, more than 4,500 judgments and orders listed (December 2026) | PDF with structured Judgment Summary, full neutral citations | HTML via elitigation.sg, structured judgments |
| Cross-border enforcement (judgments) | UAE federal recognition; DIFC Practice Direction 2/2015 converts an unpaid judgment to an award only on both parties' prior written agreement | UAE Cabinet Resolution + Federal Law | Reciprocal registration schemes and common-law recognition abroad; Hague Choice of Court 2005 where the clause is exclusive |
| Cross-border enforcement (arbitral awards) | New York Convention | New York Convention | New York Convention (IAA s 31) |

ADGM's *Application of English Law Regulations 2015* makes the body of English common law the rule of decision in one instrument. ADGM judgments cite English authority directly, for example *Caparo*,[^caparo] *Hedley Byrne*,[^hedley] *Murphy v Brentwood DC* and *Arnold v Britton*,[^arnold] alongside a growing line of ADGM decisions.

## v0.2 framework

The six per-ruling primitives + two system properties replaced v0.1's seven primitives, which mixed constitutional values (separation of powers) with technical features (executable predicates) and an upstream-prevention category that does not belong on a tribunal. v0.2 separates the per-ruling layer from the architectural layer. The primitives are minimal computational-legibility properties; we cite Fuller[^fuller] and Hart[^hart] in the paper as motivation, not derivation.

See [`data/primitives.json`](./data/primitives.json) for full definitions and the v0.1 → v0.2 mapping.

## Infrastructure

### Local Postgres + read-only API

The whole corpus also lives in a local Postgres instance (186 judgments + 549 source judgments with their extracted text; all 186 are linked to their source) so it can be queried beyond what `judgments.json` exposes:

- [`db/schema.sql`](./db/schema.sql) : 8 tables, 3 views, FTS index on extracted text
- [`scripts/postgres_local.sh`](./scripts/postgres_local.sh) : install-free control script (initdb / start / psql / schema / reset / nuke). Runs without sudo or Homebrew under `~/.local/`.
- [`scripts/migrate_to_postgres.py`](./scripts/migrate_to_postgres.py) : loads structured judgments, scrapes raw documents, infers case_no per tribunal, links raw → structured.
- [`api/server.py`](./api/server.py) : stdlib-only read-only JSON API on `127.0.0.1:5544`. 18 endpoints, listed in [`api/openapi.yaml`](./api/openapi.yaml). The dashboard tries the API first and falls back to the static JSON when the server isn't running, so the public Pages build works without it.

### Rule playground

[`dashboard/playground.html`](./dashboard/playground.html) is a schema-driven UI: pick any of the twelve rule modules, enter inputs through an auto-generated form (forms come from `catala json-schema` per module), and the predicate runs server-side via `catala interpret -F json`. It needs the local API.

## Layout

```
habeas-protocol/
├── README.md                       # this file
├── paper.md                        # full working paper
├── data/
│   ├── primitives.json             # v0.2 rubric + scoring + v0.1 mapping
│   ├── schema.json                 # JSON Schema (v0.1 + v0.2 supported)
│   ├── judgments.json              # 186 scored judgments
│   ├── grading_runs/               # prompt, settings and raw response per entry
│   ├── metadata_corrections.json   # every metadata fix, with its evidence
│   ├── sources.md  PROVENANCE.md  tos_audit.md
│   ├── adgm_*.json  sicc_*.json    # earlier regex triage and grading outputs
│   ├── falsification_set.json  comparison_set.json   # class defaults
│   ├── irr/                        # sample + blank sheet for a human coder
│   ├── robustness/                 # static robustness analyses
│   └── raw/
│       ├── judgments/              # 295 DIFC HTML pages
│       ├── text/                   # DIFC stripped to plain text
│       ├── adgm/{pdfs,text,pages}/ # 174 ADGM PDFs + extracted text + page HTMLs
│       └── sicc/{html,text}/       # SICC raw + extracted
├── rules/
│   ├── clerk.toml                  # Clerk project for the rule library
│   ├── *.catala_en                 # twelve reusable rule modules
│   ├── *_eval.py  *_conformance.py # Python evaluators and their cases
│   ├── *_source.yaml               # pinned source instruments
│   ├── *.schema.json               # generated JSON schemas (input + output shapes)
│   └── _index.json                 # module/scope catalogue, consumed by playground
├── db/
│   ├── schema.sql                  # 8 tables + 3 views + FTS index
│   └── queries.sql                 # 15 sample queries reproducing paper headlines
├── clients/                        # Python and TypeScript clients
├── tests/                          # property, differential, guard, API tests
├── api/
│   ├── openapi.yaml
│   └── server.py                   # stdlib-only JSON API + rule runner
├── scripts/
│   ├── fetch_difc.py               # DIFC scraper
│   ├── fetch_adgm_pages.py         # ADGM scraper (plain HTTP, no API key)
│   ├── fetch_sicc_direct.py        # SICC scraper
│   ├── strip_html.py               # HTML → text
│   ├── apply_metadata_corrections.py   # run after every merge
│   ├── validate_corpus.py          # schema + corpus rules
│   ├── migrate_to_postgres.py      # corpus → Postgres
│   ├── postgres_local.sh           # local Postgres control
│   ├── build_trace_outputs.sh      # regenerate spike/trace-*/output.json
│   ├── build_rule_schemas.sh       # regenerate rules/*.schema.json + _index.json
│   ├── grade_first_pass.py         # LLM grading: run, apply, check
│   ├── triage_adgm.py              # regex three-bucket classifier
│   ├── build_digests.py            # per-case digest extractor
│   ├── grade_borderline.py         # regex grader, one score per primitive
│   ├── merge_adgm_codings.py       # merger into judgments.json
│   └── triage_sicc.py  merge_sicc.py   # same for SICC
├── spike/
│   └── trace-0{1,2,3,4,5,6,7}/     # Catala rule + events.json + evaluate.py + output.json
├── dashboard/                      # interactive view (vanilla JS, hand-rolled SVG)
│   ├── index.html  app.js  styles.css
│   └── playground.html             # schema-driven rule playground
└── .github/workflows/
    ├── test.yml                    # CI: Catala, evaluators, tests, generated files
    └── pages.yml                   # publishes the dashboard
```

## Reproduce

> **First time?** Copy `.env.example` to `.env` and source it (`set -a; . ./.env; set +a`).
> Grading methods, what is and is not known about each pass, and the open
> validation work are in `GRADING_SPEC.md`.
>
> **Prefer not to install opam / Catala / Postgres locally?** A `Dockerfile` and
> a `.devcontainer/` ship with the repo:
> ```bash
> docker build -t habeas .
> docker run --rm habeas       # runs `make test`
> make api-docker               # or: build and serve the API on 127.0.0.1:5544
> ```
>
> The first build compiles OCaml and Catala. Allow 40 minutes or more on
> two CPUs, and about 3 GB of disk. Later builds reuse that layer.
>
> The image has no Postgres server. Running, validating, ingesting and routing
> rules all work; routes that read the corpus (`/api/health`, `/api/judgments`,
> `/api/rules`, `/api/search`, `/api/tribunal_means`, `/api/corpus/coverage`,
> `/api/runs/*`) answer 500, and rule runs are not saved to the audit table.

```bash
# Everything that needs no network or database: about 40 seconds
eval $(opam env --switch=catala)       # if installed via opam
make test

# Corpus pull (incremental, skips files already on disk)
python3 scripts/fetch_difc.py          # the DIFC site changed; see its header
python3 scripts/strip_html.py
python3 scripts/fetch_adgm_pages.py
python3 scripts/fetch_sicc_direct.py --target-n 80

# Case list, metadata and holding scores for new judgments (regex)
python3 scripts/triage_adgm.py
python3 scripts/build_digests.py
python3 scripts/grade_borderline.py
python3 scripts/merge_adgm_codings.py
python3 scripts/triage_sicc.py
python3 scripts/merge_sicc.py
python3 scripts/apply_metadata_corrections.py
python3 scripts/validate_corpus.py

# Check the stored scores against the logged model run
python3 scripts/grade_first_pass.py check --run-id 2026-12-23-sonnet-5-6

# Local Postgres + corpus migration (~15 sec)
./scripts/postgres_local.sh init
./scripts/postgres_local.sh start
./scripts/postgres_local.sh schema
python3 scripts/migrate_to_postgres.py

# API + dashboard (loopback only)
eval $(./scripts/postgres_local.sh env)
python3 api/server.py &              # 127.0.0.1:5544
python3 -m http.server 8001 --bind 127.0.0.1 &        # serves dashboard at 127.0.0.1:8001/dashboard/
```

## Phase status

- **Done:** seven traces and twelve rule modules in Catala 1.1.0 and Python; corpus in local Postgres (186 entries, each linked to its source, plus the other 363 judgments pulled); 18-endpoint API, playground, Python and TypeScript clients; CI on every push.
- **Open:** an independent human coder for `data/irr/`; the repeatability and court-blind tests of the model grader; admitted-lawyer review of the rule modules (all twelve are `draft`); permission letters to the three court registries.

## License

Code: MIT. Structured metadata under `data/`: Habeas Protocol Structured-Metadata Licence v1 (non-commercial research; takedown-respecting). Source judgments under `data/raw/` are NOT redistributed by this project (`.gitignore`'d on ToS grounds ; see [`data/tos_audit.md`](./data/tos_audit.md) and [`TAKEDOWN.md`](./TAKEDOWN.md)). Full licence texts in [`LICENSE`](./LICENSE) and [`LICENSES/`](./LICENSES/).

## Project policies

- [`CONTRIBUTING.md`](./CONTRIBUTING.md): how to file issues, submit rule modules, and engage with the certification lifecycle.
- [`SECURITY.md`](./SECURITY.md): vulnerability disclosure (private email, coordinated release).
- [`TRADEMARK.md`](./TRADEMARK.md): informal policy on the *Habeas Protocol* and *Maxim Labs* names; the open licences cover code and data, not the brand.
- [`rules/_certification.yaml`](./rules/_certification.yaml): the spec for how rules move from `draft` → `submitted` → `reviewed` → `certified`.

## Citation

```
Maxim Labs, "Habeas Protocol: An Empirical Analysis of DIFC, ADGM, and Singapore
SICC as Working Prototypes for Constitutional Digital Tribunals," v0.2 (May 2026).
```

## References

[^catala]: Merigoux, Chataing, Protzenko, "Catala: A Programming Language for the Law," *PACMPL* 5, ICFP (2021). https://catala-lang.org

[^l4-deontics]: Watt, Goodenough and Wong, "Deontics and Time in Contracts: An Executable Semantics for the L4 DSL," in *Legal Knowledge and Information Systems (JURIX 2023)*, IOS Press, https://doi.org/10.3233/FAIA230954. The L4 DSL, developed by Legalese (`legalese.com`) with the SMU Centre for Computational Law (`github.com/smucclaw`), is the contract-side counterpart to Catala's judgment-side encoding of statute and tribunal doctrine.

[^rdc]: Dubai International Financial Centre Courts, *Rules of the DIFC Courts (RDC)* (as amended). https://www.difccourts.ae

[^adgm-aelr]: Abu Dhabi Global Market, *Application of English Law Regulations 2015*. https://www.adgm.com

[^adgm-cpr]: Abu Dhabi Global Market Courts, *Court Procedure Rules 2016* (as amended).

[^uae-civil]: United Arab Emirates *Civil Transactions Law*, Federal Law No. 5 of 1985 (as amended), Article 390. Replaced by Federal Decree-Law No. 25 of 2025 from 1 June 2026; the judgments traced here apply the 1985 law.

[^nyc]: *Convention on the Recognition and Enforcement of Foreign Arbitral Awards* (New York Convention), 330 UNTS 3 (1958), 172 contracting states.

[^fuller]: Fuller, Lon L. *The Morality of Law* (rev. ed., Yale University Press, 1969).

[^hart]: Hart, H.L.A. *The Concept of Law* (Clarendon Press, 1961; 2nd ed. 1994).

[^caparo]: *Caparo Industries plc v Dickman* [1990] UKHL 2, [1990] 2 AC 605.

[^hedley]: *Hedley Byrne & Co Ltd v Heller & Partners Ltd* [1963] UKHL 4, [1964] AC 465.

[^arnold]: *Arnold v Britton* [2015] UKSC 36, [2015] AC 1619.
