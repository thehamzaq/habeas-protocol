#!/usr/bin/env python3
"""Load the corpus into Postgres.

  - data/judgments.json -> judgments, primitive_scores, rules_cited,
    judgment_rules (186 scored entries).
  - data/raw/ -> documents (one row per scraped file, with its text). A file
    is linked to an entry only when it is the file that entry was scored from
    (_corpus_files.py).

One psql transaction recreates every derived table from db/schema.sql and
loads it, so a failed run leaves the previous data in place. rule_runs, the
API audit log, is kept.

    ./scripts/postgres_local.sh init     # one time
    ./scripts/postgres_local.sh start
    python3 scripts/migrate_to_postgres.py

Sample queries: db/queries.sql. Needs only `psql` on PATH.
"""
from __future__ import annotations

import csv
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from _corpus_files import entry_key, file_key
from validate_corpus import require_valid

ROOT = Path(__file__).resolve().parents[1]
JUDGMENTS_JSON = ROOT / "data" / "judgments.json"
SCHEMA_SQL = ROOT / "db" / "schema.sql"

PG_HOST = os.environ.get("PGHOST", "localhost")
PG_PORT = os.environ.get("PGPORT", "5433")
PG_USER = os.environ.get("PGUSER", os.environ.get("USER", "postgres"))
PG_DB   = os.environ.get("PGDATABASE", "habeas")

TRIBUNAL_CODES = {
    "DIFC Courts": "DIFC",
    "ADGM Courts": "ADGM",
    "Singapore International Commercial Court": "SICC",
}

# Runs after db/schema.sql, inside the same transaction.
LOAD_SQL = """
CREATE TEMP TABLE stage_judgments
  (ord int, tribunal_code text, file_key text, raw jsonb) ON COMMIT DROP;
\\copy stage_judgments FROM 'judgments.csv' WITH (FORMAT csv)

INSERT INTO judgments (
  tribunal_code, case_no, url, division, date_issued, judge,
  parties_claimant, parties_defendant, claim_type, outcome,
  operative_amount_aed, neutral_citation, coder, coded_on, grader_type,
  coding_notes, raw_json)
SELECT tribunal_code, raw->>'case_no', raw->>'url', raw->>'division',
       (raw->>'date_issued')::date, raw->>'judge',
       raw#>>'{parties,claimant}', raw#>>'{parties,defendant}',
       raw->>'claim_type', raw->>'outcome',
       (raw->>'operative_amount_aed')::numeric, raw->>'neutral_citation',
       raw#>>'{coding,coder}', (raw#>>'{coding,coded_on}')::date,
       raw#>>'{coding,grader_type}', raw#>>'{coding,notes}', raw
FROM stage_judgments ORDER BY ord;

INSERT INTO primitive_scores (judgment_id, version, primitive, score)
SELECT j.id, v.version, s.key, s.value::smallint
FROM judgments j
CROSS JOIN (VALUES ('v01'), ('v02')) AS v(version)
CROSS JOIN jsonb_each_text(coalesce(j.raw_json->('primitive_scores_' || v.version), '{}')) s;

INSERT INTO rules_cited (instrument)
SELECT DISTINCT r FROM judgments, jsonb_array_elements_text(raw_json->'rules_cited') r
ORDER BY r;

INSERT INTO judgment_rules (judgment_id, rule_id)
SELECT DISTINCT j.id, c.id
FROM judgments j, jsonb_array_elements_text(j.raw_json->'rules_cited') r
JOIN rules_cited c ON c.instrument = r;

CREATE TEMP TABLE stage_documents
  (tribunal_code text, content_type text, raw_path text, filename text,
   file_size_bytes bigint, sha256 text, text_extracted text,
   case_no_inferred text, scraped_at timestamptz, file_key text) ON COMMIT DROP;
\\copy stage_documents FROM 'documents.csv' WITH (FORMAT csv)

INSERT INTO documents (
  tribunal_code, content_type, raw_path, filename, file_size_bytes, sha256,
  text_extracted, case_no_inferred, scraped_at, judgment_id)
SELECT d.tribunal_code, d.content_type, d.raw_path, d.filename,
       d.file_size_bytes, d.sha256, d.text_extracted, d.case_no_inferred,
       d.scraped_at, j.id
FROM stage_documents d
LEFT JOIN stage_judgments s USING (tribunal_code, file_key)
LEFT JOIN judgments j ON j.tribunal_code = s.tribunal_code AND j.url = s.raw->>'url'
ORDER BY d.raw_path;

DO $$
BEGIN
  IF (SELECT count(*) FROM judgments) <> (SELECT count(*) FROM stage_judgments)
     OR (SELECT count(*) FROM documents) <> (SELECT count(*) FROM stage_documents) THEN
    RAISE EXCEPTION 'row counts differ from the source files; nothing loaded';
  END IF;
END $$;
"""

REPORT_SQL = """
ANALYZE;
SELECT j.tribunal_code AS tribunal, count(*) AS entries,
       count(*) FILTER (WHERE grader_type = 'llm') AS llm_graded,
       count(*) FILTER (WHERE d.n IS NULL) AS entries_without_file,
       (SELECT count(*) FROM documents x WHERE x.tribunal_code = j.tribunal_code) AS documents
FROM judgments j
LEFT JOIN (SELECT judgment_id, count(*) AS n FROM documents
           WHERE judgment_id IS NOT NULL GROUP BY 1) d ON d.judgment_id = j.id
GROUP BY 1 ORDER BY 1;
"""


def psql(sql: str, *flags: str, cwd: str | None = None) -> str:
    """Run a script through psql, stopping at the first error."""
    cmd = ["psql", "-h", PG_HOST, "-p", PG_PORT, "-U", PG_USER, "-d", PG_DB,
           "-v", "ON_ERROR_STOP=1", "-q", "-X", *flags, "-f", "-"]
    r = subprocess.run(cmd, input=sql, capture_output=True, text=True, cwd=cwd)
    if r.returncode != 0:
        sys.exit(f"psql failed, nothing was changed:\n{r.stderr.strip()}")
    return r.stdout


# ---------- case numbers ----------

def case_no_from_filename(name: str, tribunal: str) -> str | None:
    """Best-effort inference of case_no from a filename. Returns None if
    nothing recognizable is found.

    DIFC pattern: ...-2024-difc-cfi-082.html → 'CFI 082/2024'
                  ...-2025-difc-ca-001.html  → 'CA 001/2025'
    ADGM pattern: ADGMCFI-2024-158_-... → 'ADGMCFI-2024-158'
    SICC pattern: file slugs vary; fall back to None.
    """
    base = Path(name).stem
    if tribunal == "DIFC":
        # DIFC filenames come in several flavours; the canonical form
        # is `<DIVISION> <NNN>/<YYYY>` (3-digit zero-padded number):
        #   ...-2024-difc-cfi-082...     → CFI 082/2024
        #   ...cfi-0822024...            → CFI 082/2024  (no separators)
        #   ...arb-0082026...            → ARB 008/2026
        #   arb0312025-...               → ARB 031/2025  (no hyphen at all)
        m = re.search(r"(\d{4})-difc-([a-z]+)-(\d{3})", base)
        if m:
            year, division, num = m.groups()
            return f"{division.upper()} {num}/{year}"
        m = re.search(r"\b([a-z]{2,4})-(\d{3})(\d{4})\b", base)
        if m:
            division, num, year = m.groups()
            return f"{division.upper()} {num}/{year}"
        # Bare-prefix form: lowercase division stuck directly to a
        # 3-or-4-digit number stuck directly to the year (e.g. `arb0312025`).
        m = re.search(r"\b(cfi|arb|enf|ca|tcd|tc|dec)(\d{3})(\d{4})\b", base)
        if m:
            division, num, year = m.groups()
            return f"{division.upper()} {num}/{year}"
        return None
    if tribunal == "ADGM":
        # The structured layer canonicalises every ADGM identifier as
        # `<PREFIX>-<YYYY>-<NNN>` (3-digit zero-padded number). Filenames
        # come in many shapes, so we normalise everything we see:
        #
        #   ADGMCFI-2024-158                   → ADGMCFI-2024-158
        #   ADGMCA-2025-001                    → ADGMCA-2025-001
        #   ADGMCA-APP-2019-001-...            → ADGMCA-2019-001
        #   ADGMCAAPP20190001                  → ADGMCA-2019-001
        #   ADGMCA2022001 / ADGMCA2022002      → ADGMCA-2022-001
        #   -2025-_ADGMCFI_0008_Judgment_...   → (filename inference
        #                                          falls through to body)
        prefixes = ["ADGMCFI", "ADGMCA", "ADGMTC"]
        # Form 1: <PREFIX>-YYYY-NNN (canonical, often with optional -APP-)
        for prefix in prefixes:
            m = re.search(rf"({prefix})(?:-APP)?-(\d{{4}})-(\d{{2,4}})", name)
            if m:
                return f"{m.group(1)}-{m.group(2)}-{int(m.group(3)):03d}"
        # Form 2: <PREFIX><YYYY><NNN> (no separators, possibly with APP)
        for prefix in prefixes:
            m = re.search(rf"({prefix})(?:APP)?(\d{{4}})(\d{{3,4}})", name)
            if m:
                return f"{m.group(1)}-{m.group(2)}-{int(m.group(3)):03d}"
        # Form 3: -YYYY-_ADGMCFI_NNNN (judgment-summary filename — gives
        # only the neutral citation, NOT the case number; case_no must
        # come from the body via case_no_from_adgm_text).
        return None
    if tribunal == "SICC":
        # File names are `YYYY_SGHCI_N` or `YYYY_SGCAI_N`: the neutral
        # citation. `case_no_from_sicc_text` prefers a case number.
        m = re.search(r"(\d{4})_(SGHC|SGCA)I_(\d+)", base)
        if m:
            return f"[{m.group(1)}] {m.group(2)}(I) {m.group(3)}"
        m = re.search(r"\[(\d{4})\][_\s]*SGHC\(I\)[_\s]*(\d+)", name)
        if m:
            return f"[{m.group(1)}] SGHC(I) {m.group(2)}"
        return None


SICC_OA_RE = re.compile(
    r"Originating\s+Application\s+No\s+(\d+)\s+of\s+(\d{4})",
    re.IGNORECASE,
)


def case_no_from_sicc_text(text: str | None) -> str | None:
    """First `Originating Application No N of YYYY` in the body, as `OA N/YYYY`."""
    if not text:
        return None
    m = SICC_OA_RE.search(text)
    if m:
        return f"OA {int(m.group(1))}/{m.group(2)}"
    return None


# ADGM: every "Judgment Summary" PDF (2025-2026 release format) carries a
# `Case Number(s) ADGMCFI-YYYY-NNN[; ADGMCFI-YYYY-NNN ...]` line in the
# body that points at the *original* case(s) it summarises. The filename
# gives only the neutral citation (`[2025] ADGMCFI 0001`), so the case
# number comes from the body. Where a summary covers several cases this
# returns the first.
ADGM_CASE_RE = re.compile(
    # Accepts: ADGMCFI-2024-322, ADGMCA-2025-005, ADGMCFI-PCA-2025-005,
    # and tolerates a one-letter OCR slip in the prefix (ADFMCFI seen
    # in -2026-_ADGMCFI_0004 — F vs G mis-substitution).
    r"Case\s+Numbers?\s+([A-Z]{6,8})(?:-[A-Z]{2,4})?-(\d{4})-(\d{2,4})",
    re.IGNORECASE,
)
# Heuristic prefix correction: any 6-8-letter token that *looks like*
# an ADGMCFI/ADGMCA/ADGMTC family member maps to the canonical form.
ADGM_PREFIX_FIX = {
    "ADGMCFI": "ADGMCFI",
    "ADGMCA":  "ADGMCA",
    "ADGMTC":  "ADGMTC",
    "ADFMCFI": "ADGMCFI",   # one observed OCR/typo in -2026-_ADGMCFI_0004
}


def case_no_from_adgm_text(text: str | None) -> str | None:
    if not text:
        return None
    m = ADGM_CASE_RE.search(text)
    if m:
        raw_prefix, yr, num = m.group(1).upper(), m.group(2), m.group(3)
        prefix = ADGM_PREFIX_FIX.get(raw_prefix)
        if not prefix:
            return None  # ignore unknown prefix shapes
        return f"{prefix}-{yr}-{int(num):03d}"
    return None


# DIFC: HTML pages don't always carry the case number in the filename
# (anonymised cases like `1-nadil-...` strip it out). Pull from the
# body's neutral-citation pattern: `[YYYY] DIFC CFI NNN`. Some pages
# also have `Claim No. CFI NNN/YYYY` — accept either.
DIFC_BODY_NEUTRAL_RE = re.compile(
    r"\[(\d{4})\]\s*DIFC\s*([A-Z]{2,4})\s*(\d{1,4})",
)
DIFC_BODY_CLAIM_RE = re.compile(
    r"Claim\s+No\.?\s*([A-Z]{2,4})\s*(\d{1,4})\s*/\s*(\d{4})",
    re.IGNORECASE,
)


def case_no_from_difc_text(text: str | None) -> str | None:
    if not text:
        return None
    m = DIFC_BODY_CLAIM_RE.search(text)
    if m:
        return f"{m.group(1).upper()} {int(m.group(2)):03d}/{m.group(3)}"
    m = DIFC_BODY_NEUTRAL_RE.search(text)
    if m:
        year, division, num = m.group(1), m.group(2).upper(), m.group(3)
        return f"{division} {int(num):03d}/{year}"
    return None


def sha256_of(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------- files ----------

def walk_raw_files() -> Iterable[tuple[str, str, Path]]:
    """Yield (tribunal_code, content_type, path) for every scraped document."""
    # DIFC
    difc_html = ROOT / "data" / "raw" / "judgments"
    difc_text = ROOT / "data" / "raw" / "text"
    for p in sorted(difc_html.glob("*.html")):
        if p.name.startswith("_listing"):
            continue
        yield ("DIFC", "html", p)
    for p in sorted(difc_text.glob("*.txt")):
        yield ("DIFC", "text", p)

    # ADGM. `pages/` (and `firecrawl/` on older checkouts) hold listing
    # pages and scrape metadata, not judgments, so both are skipped.
    adgm_pdfs = ROOT / "data" / "raw" / "adgm" / "pdfs"
    adgm_text = ROOT / "data" / "raw" / "adgm" / "text"
    if adgm_pdfs.exists():
        for p in sorted(adgm_pdfs.glob("*.pdf")):
            yield ("ADGM", "pdf", p)
    if adgm_text.exists():
        for p in sorted(adgm_text.glob("*.txt")):
            yield ("ADGM", "text", p)

    # SICC
    sicc_html = ROOT / "data" / "raw" / "sicc" / "html"
    sicc_text = ROOT / "data" / "raw" / "sicc" / "text"
    if sicc_html.exists():
        for p in sorted(sicc_html.glob("*.html")):
            yield ("SICC", "html", p)
    if sicc_text.exists():
        for p in sorted(sicc_text.glob("*.txt")):
            yield ("SICC", "text", p)


def document_text(path: Path, content_type: str) -> str | None:
    """Plain text of a scraped file. PDFs are not parsed here: their extracted
    text is the .txt file of the same name."""
    if content_type == "pdf":
        return None
    text = path.read_text(errors="replace").replace("\x00", "")
    if content_type == "html":
        # Unescape before collapsing: SICC pages put &nbsp; inside case numbers.
        text = html.unescape(re.sub(r"<[^>]+>", " ", text))
        text = re.sub(r"\s+", " ", text).strip()
    return text


def infer_case_no(tribunal: str, filename: str, text: str | None) -> str | None:
    from_name = case_no_from_filename(filename, tribunal)
    if tribunal == "DIFC":
        return from_name or case_no_from_difc_text(text)
    from_body = {"ADGM": case_no_from_adgm_text, "SICC": case_no_from_sicc_text}[tribunal]
    return from_body(text) or from_name


def document_rows() -> Iterable[list]:
    for tribunal, content_type, path in walk_raw_files():
        text = document_text(path, content_type)
        stat = path.stat()
        yield [tribunal, content_type, path.relative_to(ROOT).as_posix(), path.name,
               stat.st_size, sha256_of(path), text,
               infer_case_no(tribunal, path.name, text),
               datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
               file_key(path.name)]


def main() -> None:
    if not shutil.which("psql"):
        sys.exit("psql not found on PATH. Activate Postgres env first:\n"
                 "  export PATH=\"$HOME/.local/bin:$PATH\"")
    judgments = json.loads(JUDGMENTS_JSON.read_text())
    require_valid(judgments)

    print(f"Loading into {PG_USER}@{PG_HOST}:{PG_PORT}/{PG_DB}")
    with tempfile.TemporaryDirectory() as tmp:
        with open(Path(tmp, "judgments.csv"), "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows(
                [i, TRIBUNAL_CODES[j["tribunal"]], entry_key(j), json.dumps(j)]
                for i, j in enumerate(judgments))
        with open(Path(tmp, "documents.csv"), "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows(document_rows())
        psql(SCHEMA_SQL.read_text() + LOAD_SQL, "-1", cwd=tmp)
    print(psql(REPORT_SQL))


if __name__ == "__main__":
    main()
