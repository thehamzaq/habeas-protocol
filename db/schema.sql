-- Habeas Protocol corpus schema
-- Postgres 16+
--
-- Two layers:
--   (1) "structured" — the 186 scored judgments (one logged model run) from data/judgments.json,
--       with their primitive scores, rules cited, and per-entry coding provenance.
--   (2) "raw" — the scraped corpus on disk (DIFC HTML, ADGM PDFs, SICC HTML),
--       indexed so anyone can query the text alongside the structured layer.
--
-- The two layers join on documents.judgment_id. The loader sets it by matching
-- the file name to the file the entry was scored from, never by case number:
-- one case number can cover several judgments.
--
-- Every table except rule_runs is derived from files on disk, so this script
-- drops and recreates them. scripts/migrate_to_postgres.py runs it and reloads
-- the data in one transaction. rule_runs (the audit log) is never dropped.
-- Run by hand with `psql -1` so a failure leaves the old tables in place.

DROP VIEW  IF EXISTS tribunal_means_v02, rule_frequency, corpus_index;
DROP TABLE IF EXISTS documents, judgment_rules, rules_cited, primitive_scores,
                     judgments, primitives, tribunals;

-- ---------------------------------------------------------------------------
-- Reference data
-- ---------------------------------------------------------------------------

CREATE TABLE tribunals (
  code        text PRIMARY KEY,
  full_name   text NOT NULL,
  base_url    text,
  legal_family text  -- 'common_law', 'civil_law_hybrid', etc.
);

INSERT INTO tribunals (code, full_name, base_url, legal_family) VALUES
  ('DIFC', 'DIFC Courts', 'https://www.difccourts.ae', 'common_law'),
  ('ADGM', 'ADGM Courts', 'https://www.adgm.com/adgm-courts', 'common_law_english_via_statute'),
  ('SICC', 'Singapore International Commercial Court', 'https://www.judiciary.gov.sg/sicc', 'common_law');

CREATE TABLE primitives (
  code        text PRIMARY KEY,  -- 'PR1'..'PR6', 'SP1', 'SP2'
  kind        text NOT NULL,     -- 'per_ruling' | 'system_property'
  short_label text NOT NULL,
  description text NOT NULL
);

-- Short forms of the definitions in data/primitives.json, which is the source.
INSERT INTO primitives (code, kind, short_label, description) VALUES
  ('PR1', 'per_ruling', 'Identity',           'The parties are identified without ambiguity: name, capacity, jurisdiction, counsel.'),
  ('PR2', 'per_ruling', 'Evidence log',       'Dated, attributable record of submissions, statements, exhibits and prior orders.'),
  ('PR3', 'per_ruling', 'Rule bind',          'Cites the specific clause and version of each instrument it applies.'),
  ('PR4', 'per_ruling', 'Procedure',          'Shows notice, opportunity to be heard, and a decision with reasons.'),
  ('PR5', 'per_ruling', 'Ruling',             'The outcome is unambiguous, with its conditions, deadlines, amounts and rates.'),
  ('PR6', 'per_ruling', 'Enforcement bridge', 'Enforceable beyond the tribunal, through a named route or authority.'),
  ('SP1', 'system_property', 'Separation of powers', 'The body that makes the rule is distinct from the one that applies it.'),
  ('SP2', 'system_property', 'Appeal path',          'A body other than the original decision-maker can review, by a defined procedure.');

-- ---------------------------------------------------------------------------
-- Structured layer: scored judgments (by a language model, none by hand)
-- ---------------------------------------------------------------------------

CREATE TABLE judgments (
  id                    bigserial PRIMARY KEY,
  tribunal_code         text NOT NULL REFERENCES tribunals(code),
  case_no               text NOT NULL,
  url                   text NOT NULL,
  division              text,
  date_issued           date,
  judge                 text,
  parties_claimant      text,
  parties_defendant     text,
  claim_type            text,
  outcome               text,
  operative_amount_aed  numeric(20, 2),
  neutral_citation      text,
  -- grading provenance
  coder                 text,
  coded_on              date,
  grader_type           text NOT NULL,  -- 'llm' for every entry since 2026-12-23
  coding_notes          text,
  -- raw row stash (so we never lose info if a column is missing)
  raw_json              jsonb NOT NULL,
  imported_at           timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tribunal_code, url)
);

CREATE INDEX idx_judgments_tribunal     ON judgments(tribunal_code);
CREATE INDEX idx_judgments_date         ON judgments(date_issued);
CREATE INDEX idx_judgments_claim_type   ON judgments(claim_type);
CREATE INDEX idx_judgments_raw_json_gin ON judgments USING gin (raw_json);

-- Per-judgment primitive scores. Two versions live side by side (v01: P1..P7,
-- v02: PR1..PR6 + SP1..SP2). Each row is one (judgment, primitive, version).
CREATE TABLE primitive_scores (
  judgment_id   bigint  NOT NULL REFERENCES judgments(id) ON DELETE CASCADE,
  version       text    NOT NULL,  -- 'v01' | 'v02'
  primitive     text    NOT NULL,  -- 'PR1', 'P1', etc.
  score         smallint NOT NULL CHECK (score IN (0, 1, 2)),
  PRIMARY KEY (judgment_id, version, primitive)
);

CREATE INDEX idx_scores_primitive_version ON primitive_scores(primitive, version);

-- Rules cited (instruments + clauses): normalized + many-to-many.
CREATE TABLE rules_cited (
  id           bigserial PRIMARY KEY,
  instrument   text NOT NULL UNIQUE  -- 'RDC Part 38', 'UAE Civil Code Art. 390', 'Wood v Capita [2017] UKSC 24', etc.
);

CREATE TABLE judgment_rules (
  judgment_id  bigint NOT NULL REFERENCES judgments(id) ON DELETE CASCADE,
  rule_id      bigint NOT NULL REFERENCES rules_cited(id) ON DELETE CASCADE,
  PRIMARY KEY (judgment_id, rule_id)
);

CREATE INDEX idx_judgment_rules_rule ON judgment_rules(rule_id);

-- ---------------------------------------------------------------------------
-- Raw layer: scraped documents on disk
-- ---------------------------------------------------------------------------

CREATE TABLE documents (
  id                bigserial PRIMARY KEY,
  tribunal_code     text NOT NULL REFERENCES tribunals(code),
  content_type      text NOT NULL CHECK (content_type IN ('html', 'pdf', 'text', 'json')),
  -- file location relative to habeas-protocol/ (e.g. data/raw/judgments/foo.html)
  raw_path          text NOT NULL UNIQUE,
  filename          text NOT NULL,
  file_size_bytes   bigint,
  sha256            text,
  -- extracted plaintext (NULL if not extracted; UTF-8)
  text_extracted    text,
  -- stored, so search ranks and filters without re-parsing the text
  text_tsv          tsvector GENERATED ALWAYS AS
                      (to_tsvector('english', coalesce(text_extracted, ''))) STORED,
  -- best guess from file name or body; NOT used to link
  case_no_inferred  text,
  -- the scored entry this file belongs to, if any
  judgment_id       bigint REFERENCES judgments(id) ON DELETE SET NULL,
  scraped_at        timestamptz,
  imported_at       timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_documents_tribunal      ON documents(tribunal_code);
CREATE INDEX idx_documents_content_type  ON documents(content_type);
CREATE INDEX idx_documents_judgment      ON documents(judgment_id);
CREATE INDEX idx_documents_case_no       ON documents(case_no_inferred);
-- Full-text search over extracted text, with the stemming 'english'
-- configuration. Transliterated Arabic and Latin terms are not stemmed usefully.
CREATE INDEX idx_documents_text_tsv
  ON documents USING gin (text_tsv);

-- ---------------------------------------------------------------------------
-- Convenience views
-- ---------------------------------------------------------------------------

-- Per-tribunal mean primitive score (v02), reproducing the dashboard headline.
CREATE VIEW tribunal_means_v02 AS
SELECT
  j.tribunal_code,
  count(DISTINCT j.id) AS n_judgments,
  avg(s.score) FILTER (WHERE s.primitive IN ('PR1','PR2','PR3','PR4','PR5','PR6')) AS mean_pr_score
FROM judgments j
LEFT JOIN primitive_scores s ON s.judgment_id = j.id AND s.version = 'v02'
GROUP BY j.tribunal_code;

-- Rule frequency across the corpus.
CREATE VIEW rule_frequency AS
SELECT
  r.instrument,
  count(*) AS n_judgments,
  count(*) FILTER (WHERE j.tribunal_code = 'DIFC') AS n_difc,
  count(*) FILTER (WHERE j.tribunal_code = 'ADGM') AS n_adgm,
  count(*) FILTER (WHERE j.tribunal_code = 'SICC') AS n_sicc
FROM rules_cited r
JOIN judgment_rules jr ON jr.rule_id = r.id
JOIN judgments      j  ON j.id = jr.judgment_id
GROUP BY r.instrument
ORDER BY n_judgments DESC;

-- ---------------------------------------------------------------------------
-- Audit log: one row per /api/rule_run call, with the inputs and the output.
-- inputs_sha256 is a hash of the inputs only, so identical runs can be found.
-- It does not make the log tamper-evident: rows are not chained or signed,
-- and anyone who can write to the database can change them.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS rule_runs (
  id              bigserial PRIMARY KEY,
  ts              timestamptz NOT NULL DEFAULT now(),
  module          text NOT NULL,
  scope           text NOT NULL,
  inputs          jsonb NOT NULL,
  output          jsonb,
  success         boolean NOT NULL,
  error           text,
  duration_ms     integer,
  inputs_sha256   text NOT NULL,
  source_label    text            -- optional: 'simulator' / 'playground' / 'authoring' / etc.
);

CREATE INDEX IF NOT EXISTS rule_runs_ts_idx        ON rule_runs (ts DESC);
CREATE INDEX IF NOT EXISTS rule_runs_module_idx    ON rule_runs (module, scope, ts DESC);
CREATE INDEX IF NOT EXISTS rule_runs_sha_idx       ON rule_runs (inputs_sha256);

-- A single row per scraped document with its scored entry (NULL on no match).
CREATE VIEW corpus_index AS
SELECT
  d.id            AS document_id,
  d.tribunal_code,
  d.content_type,
  d.raw_path,
  d.case_no_inferred,
  j.case_no       AS structured_case_no,
  j.judge,
  j.date_issued,
  j.grader_type,
  octet_length(coalesce(d.text_extracted, '')) AS text_bytes
FROM documents d
LEFT JOIN judgments j ON j.id = d.judgment_id
ORDER BY d.tribunal_code, d.filename;

