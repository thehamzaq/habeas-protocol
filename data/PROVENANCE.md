# Corpus provenance

Per-source documentation for the structured metadata in `data/judgments.json`.
For the underlying ToS analysis and required actions, see `data/tos_audit.md`.

The `data/raw/` directory is **not** in this repository. Researchers
rebuild raw bytes locally via `scripts/fetch_*.py` under their own
personal-research fair-dealing posture. The structured metadata below
is what the project redistributes (under `LICENSES/HABEAS-METADATA.txt`).

Things that apply to the whole corpus:

- **Duplicates removed.** Versions before 2026-12-23 held 188 entries. Two
  ADGM judgments had been scored from both the court's summary and the
  full text; the second copy of each is gone, leaving 186.
- **Corrections.** `data/metadata_corrections.json` lists 303 fixes to
  case numbers, names, dates and URLs, each with its evidence. None
  changes a score.
- **Scoring.** Claude Sonnet 5.6 scored all 186 entries from the full
  judgment text on 2026-12-23 in one logged run, kept in
  `data/grading_runs/`. Earlier scores (39 from an unlogged LLM pass, 147
  from regex scripts) are in `coding.superseded_scores`. See
  `GRADING_SPEC.md`.
- **No human grading.** No entry has been scored by an independent human.

---

## DIFC Courts

- **Index:** https://www.difccourts.ae/rules-and-decisions/judgements-orders
- **Addresses changed.** The court rebuilt its site after our pull. Old
  `/rules-decisions/...` links now lead to the newest order or an empty
  list. We matched each of the 32 entries to its new page by text: 24 link
  to the live page and 6 to an Internet Archive copy. Two orders
  (CFI 039/2025 and CFI 007/2026) could not be found on either, so their
  links are the old, dead ones. The text that was scored is saved for all 32.
- **Scraper:** `scripts/fetch_difc.py` (raw HTTP, no API key)
- **Stripper:** `scripts/strip_html.py`
- **Last pull:** April 2026, 294 HTML pages (one more, CFI 045/2025, recovered from the
  Internet Archive in December 2026) spanning recent DIFC output
  across the Court of First Instance (CFI), Court of Appeal (CA), Arbitration
  Division (ARB), and Enforcement Division (ENF).
- **Scored n:** 32.
- **ToS at pull time:** https://www.difccourts.ae/terms-of-use, asserting
  copyright and prohibiting electronic storage / redistribution of website
  content. See `data/tos_audit.md` §1 for verbatim clauses.
- **Intended use:** non-commercial academic research; criticism and review;
  procedural-form rubric scoring.
- **Anonymisation posture:** none applied at our end: DIFC publishes party
  names directly, and where the court anonymised (e.g. arbitration parties
  designated by reference codes), we preserve the court's anonymisation.
- **Known biases:** sample is balanced toward costs and case-management
  orders, which dominate DIFC published output. Substantive matters are
  under-represented. Costs and case-management orders usually score
  PR6 = 1 (enforcement bridge); the DIFC mean is 1.06.
- **Takedown contact:** see `TAKEDOWN.md`.

---

## ADGM Courts

- **Source URL pattern:** https://www.adgm.com/adgm-courts/judgments and
  asset PDFs at https://assets.adgm.com/download/assets/...
- **Scraper:** `scripts/fetch_adgm_pages.py` (raw HTTP, no API key)
- **Stripper:** `scripts/strip_html.py` (HTML); native PDF text extraction
  for `data/raw/adgm/pdfs/`.
- **Last pull:** April 2026, 174 ADGM PDFs spanning 2017–2026.
- **Scored n:** 74. The earlier regex scores for 15 of them used the
  court's short Judgment Summary; the current scores use the full text.
- **ToS at pull time:** https://www.adgm.com/information/terms-and-conditions,
  asserting copyright and prohibiting reproduction or storage on another
  website / public retrieval system. See `data/tos_audit.md` §2 for
  verbatim clauses.
- **Intended use:** non-commercial academic research; criticism and review.
- **Anonymisation posture:** ADGM publishes Judgment Summary templates with
  full party identification; we preserve as published.
- **Known biases:** one case number can carry several judgments, and the
  sample takes one or a few from each, not all of them.
- **Takedown contact:** see `TAKEDOWN.md`.

---

## Singapore International Commercial Court (SICC)

- **Source URL pattern:** https://www.elitigation.sg/gd/sic/<slug> via the
  paginated SICC listing at
  https://www.elitigation.sg/gd/Home/Index?Filter=SICC&...
- **Scraper:** `scripts/fetch_sicc_direct.py` (plain HTTP; May 2026, 67
  entries). The first 13 entries came from a scraping service in April
  2026 with scripts that have since been removed; the direct fetcher
  covers the same listing.
- **Stripper:** `scripts/strip_html.py` style markup-stripping; native to the
  direct fetcher.
- **Last pull:** May 2026, 80 HTML grounds-of-decision documents spanning
  SICC and SICC-CA judgments from December 2023 to April 2026.
- **Scored n:** 80.
- **ToS at pull time:** https://www.judiciary.gov.sg/terms-of-use, asserting
  IP rights and prohibiting commercial reproduction. Singapore Copyright Act
  2021 ss 190–196 (fair dealing for research / criticism / review) is the
  carve-out under which we operate. See `data/tos_audit.md` §3 for verbatim
  clauses.
- **Intended use:** non-commercial academic research; criticism and review.
- **Anonymisation posture:** SICC publishes anonymised codes (e.g. "DVA v
  DVC", "DNZ v DOA") for sensitive matters; we preserve as published.
- **Known biases:**
  - **Time bias.** Sample is concentrated 2024–2026; pre-2023 SICC output
    under-represented.
- **Pipeline notes:**
  - `triage_sicc.py` recognises both SGHC(I) (Singapore International
    Commercial Court) and SGCA(I) (Singapore Court of Appeal,
    International) citation patterns, with SGCA(I) preferred when both
    appear (an SGCA(I) appellate decision repeatedly cites the
    appealed-from SGHC(I) ruling in its body). SGCA(I) entries use
    `CA N/YYYY` format for `case_no`, distinct from SICC's `OA N/YYYY`,
    so the two never collide on the structured-metadata key.
  - The Postgres schema's unique key on the `judgments` table is
    `(tribunal_code, url)`, because one Originating Application can
    produce several distinct judgments (interim ruling, substantive
    ruling, costs order), each with its own neutral citation and page.
- **Takedown contact:** see `TAKEDOWN.md`.

---

## Falsification set instruments

- **File:** `data/falsification_set.json` (n=30 across 5 classes).
- **Provenance:** `coder: MaximLabs (provisional-class-default)`. Each entry
  is a **class-level** scoring of the instrument *type* (e.g. "ICC Court of
  Arbitration as a class") rather than a named case. Hand-validation against
  ≥3 specific instruments per class is required before any of these scores
  are reported in publication.
- **No source-content redistribution.** Entries reference public institutional
  URLs (https://iccwbo.org/, https://kleros.io/, https://www.fca.org.uk/, etc.)
  but do not store or redistribute scraped content.
- **Built by:** `scripts/build_falsification_set.py`.

## Peer-court comparison set

- **File:** `data/comparison_set.json` (n=90 across 3 courts × 30 case-type slots).
- **Provenance:** `coder: MaximLabs (provisional-class-default)`. Slots are
  `case_no: null` placeholders awaiting binding to named citations.
- **No source-content redistribution.** Entries reference public institutional
  URLs (BAILII, courts.delaware.gov, ICCP-CA Paris) but do not store scraped
  content.
- **Built by:** `scripts/build_comparison_set.py`.

---

## Re-deriving the corpus

Anyone can rebuild `data/raw/` locally:

```bash
python3 scripts/fetch_difc.py              # see its header: the DIFC site has changed
python3 scripts/strip_html.py
python3 scripts/fetch_adgm_pages.py        # plain HTTP
python3 scripts/fetch_sicc_direct.py --target-n 80
```

and re-derive the case list, metadata and earlier regex scores from it:

```bash
python3 scripts/triage_adgm.py && python3 scripts/build_digests.py
python3 scripts/grade_borderline.py && python3 scripts/merge_adgm_codings.py
python3 scripts/triage_sicc.py && python3 scripts/merge_sicc.py
python3 scripts/apply_metadata_corrections.py   # always after a merge
python3 scripts/validate_corpus.py
```

This places raw bytes under `data/raw/` (gitignored). Operating under your
own jurisdiction's research-fair-dealing rules is your responsibility.
The court sites change, so a new pull will not match the April 2026
sample exactly. The scores come from `scripts/grade_first_pass.py`, and a
new run may give different ones.
