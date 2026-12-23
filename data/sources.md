# Sources

Per-source collection details, known biases and terms of use are in
[`PROVENANCE.md`](PROVENANCE.md). This file covers the sampling frame and
the legal instruments each corpus rests on.

## Sampling frame and bias direction (read first)

The 186-judgment corpus is a **convenience sample**, not a random
draw from any defined population. Per tribunal:

- **DIFC** (n=32): the first 32 judgments returned by
  `scripts/fetch_difc.py` from the difccourts.ae listing endpoint
  (paginated April 2026). The full scrape returned ~294 unique
  judgments saved as HTML; the 32 scored entries are the first
  page-by-page fetched, not a stratified or random sample of the
  more than 4,500 judgments and orders on the DIFC Courts website
  (December 2026).
- **ADGM** (n=74): 74 of the 174 PDFs returned by
  `scripts/fetch_adgm_pages.py` from the adgm.com listing pages
  (April 2026), spanning 2017–2026.
- **SICC** (n=80): the 80 HTML grounds-of-decision documents
  returned by `scripts/fetch_sicc_direct.py` from elitigation.sg
  (April–May 2026), spanning 2023–2026.

**Bias direction:** the sample is biased toward judgments that are
**findable** (indexed in the public listing), **recent** (the date
ranges above), **well-formatted** (parseable by the scrapers
without manual recovery), and **English-language**. It is
specifically *not* a random draw, and it is *not* claimed to be
representative of the population of all rulings each tribunal has
ever issued.

The analysis plan (`PREREGISTRATION.md` §2) states the same
sampling frame for any future analysis run on this corpus.

---

## DIFC Courts

- **Index:** https://www.difccourts.ae/rules-and-decisions/judgements-orders (rebuilt after the pull; the old index was `/rules-decisions/judgments-orders`)
- **Pagination (old site only):** `?ccm_paging_p=N&ccm_order_by=ak_date&ccm_order_by_direction=desc`, 12 per page, ~414 total pages.
- **Phase 1 pull:** pages 1–25, retrieved 27 April 2026, 294 unique judgments saved as HTML in `data/raw/judgments/` and stripped to text in `data/raw/text/`.
- **Format:** HTML on-page, structured with case number, parties, judge, date, "Schedule of Reasons" body.
- **Rules instruments cited across the corpus:**
  - Rules of the DIFC Courts (RDC), various Parts
  - DIFC Court Law No. 2 of 2025
  - Various Practice Directions (e.g. Practice Direction No. 4 of 2017 on Interest on Judgments)

## ADGM Courts

- **Index:** https://www.adgm.com/adgm-courts/judgments
- **Format:** PDF behind asset URLs at `assets.adgm.com/download/assets/...`. Two artefact types per case:
  - **Judgment Summary**: fixed-template ~5KB PDF with neutral citation, parties, judge, catchwords, legislation cited, cases cited, executive summary
  - **Full Judgment**: sealed PDF, ranges from ~25KB to 300KB
- **Pull:** 174 PDFs, retrieved April 2026, in `data/raw/adgm/pdfs/`, with extracted text in `data/raw/adgm/text/`.
- **Pagination:** looks JS-rendered, but the site honours `?page=N` and returns full HTML for each page.
- **Rules instruments cited across the corpus:**
  - ADGM Court Procedure Rules 2016
  - ADGM Application of English Law Regulations 2015
  - ADGM Financial Services and Markets Regulations 2015
  - ADGM Real Property Regulations 2024
  - ADGM Insolvency Regulations 2015 / 2022
  - ADGM Practice Directions (e.g. PD 7, PD 8)
  - UAE Federal Law No. 2 of 2015 (Commercial Companies)
  - UAE Federal Law No. 5 of 1985 (Civil Transactions), replaced from 1 June 2026 by Federal Decree-Law No. 25 of 2025; the judgments in the corpus apply the 1985 law
  - Cabinet Resolutions (e.g. No. 41 of 2023, Al Reem Island incorporation into ADGM)
- **Notable:** the **Application of English Law Regulations 2015** imports English common law as the rule of decision, so ADGM judgments cite English authority directly. That helps explain the high ADGM score on Rule Bind (PR3, 1.93).

## Singapore International Commercial Court

- **Index:** https://www.elitigation.sg/gd/Home/Index?Filter=SICC
- **Format:** HTML grounds of decision, written as continuous narrative with a neutral citation (`[2025] SGHC(I) 25`, or `SGCA(I)` on appeal).
- **Pull:** 80 judgments, April and May 2026, in `data/raw/sicc/`.
- **Status of the court:** a division of the Singapore High Court. It is not a zone court.
- **Rules instruments cited across the corpus:**
  - Singapore International Commercial Court Rules 2021
  - International Arbitration Act 1994
  - UNCITRAL Model Law and the New York Convention, through that Act

## Comparator, not in the corpus: Dubai VARA

- **Index:** https://www.vara.ae/en/regulations/regulatory-notices/
- **Format:** Press-release-style notices, not structured judgments.
- **Examples:** VARA's notice of 7 October 2025 covers 19 firms, with penalties of AED 100,000 to AED 600,000. Press reports of October 2024 describe seven firms fined AED 50,000 to AED 100,000.
- **Status:** structure documented; no notice has been scraped or scored individually.
- **Rules instrument:** VARA Rulebook (versioned, public, available at https://rulebooks.vara.ae/).

## Comparator, not in the corpus: Próspera Arbitration Center (PAC)

- **Status:** No published PAC awards located via public web search (27 April 2026).
- **What does exist:** PAC is the default arbitration body for the Próspera ZEDE under the Organic Law; awards are internationally enforceable via NY/Panama Conventions. The center's structure and rules are public, but individual awards are not published.
- **Adjacent case:** *Honduras Próspera Inc. et al. v. Republic of Honduras* (ICSID Case No. ARB/23/2). This is an investor-state arbitration *about* the ZEDE's destruction by the Honduran state, not a PAC award. Decision on Preliminary Objections issued 26 February 2025.
- **Use here:** a design-only comparator, scored on the two system properties and on nothing per ruling, because there is no public record of rulings to score.

## Citation form for the dataset

When citing a scored judgment, use the case number plus the canonical URL. When citing a score, use the form `CFI 058/2024 / PR3=2 / v0.2`.
