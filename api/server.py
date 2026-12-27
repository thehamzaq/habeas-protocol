#!/usr/bin/env python3
"""JSON API over the habeas-protocol corpus, rule modules and audit log.

Stdlib only — no Flask, no FastAPI, no psycopg. Shells out to `psql` and
returns whatever it prints. The migration script does the same; this keeps
the project install-free beyond the Postgres binaries themselves.

Endpoints
---------
ROUTES and POST_ROUTES below are the list; api/openapi.yaml documents each
one. The writes are the audit row that rule_run adds, and rule_save, which
is refused unless HABEAS_ADMIN_MODE=1.

Run
---
    eval $(./scripts/postgres_local.sh env)
    python3 api/server.py            # listens on 127.0.0.1:5544

CORS answers loopback origins only (see Handler._cors).
"""
from __future__ import annotations

import hashlib
import html.parser
import json
import math
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rules"))
from _catala import parse_output  # noqa: E402

PGHOST = os.environ.get("PGHOST", "localhost")
PGPORT = os.environ.get("PGPORT", "5433")
PGUSER = os.environ.get("PGUSER", os.environ.get("USER", "postgres"))
PGDATABASE = os.environ.get("PGDATABASE", "habeas")

API_HOST = os.environ.get("HABEAS_API_HOST", "127.0.0.1")
API_PORT = int(os.environ.get("HABEAS_API_PORT", "5544"))

# Largest request body read into memory. The per-field limits further down
# (200 KB of rule source, 200 KB of ingest text) only apply after the read.
MAX_BODY_BYTES = 2_000_000
# Each request can spawn psql and catala; cap how many run at once.
MAX_CONCURRENT_REQUESTS = 8
_request_slots = threading.BoundedSemaphore(MAX_CONCURRENT_REQUESTS)
# One rule save at a time: backup and replace must not interleave.
_save_lock = threading.Lock()
API_VERSION = "0.2"
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
# Host names the server answers to. Loopback always; add others explicitly
# (comma-separated) when the API is deliberately reachable under another name.
ALLOWED_HOSTS = LOOPBACK_HOSTS | {
    h.strip().lower() for h in os.environ.get("HABEAS_ALLOWED_HOSTS", "").split(",") if h.strip()
}
# 1 = refuse to return a rule run that could not be written to the audit log.
AUDIT_REQUIRED = os.environ.get("HABEAS_AUDIT_REQUIRED") == "1"


class ClientError(RuntimeError):
    """The request itself is wrong (maps to a 4xx, never a 500)."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def _json_object(body: bytes) -> dict:
    """Parse a request body that must be a JSON object."""
    try:
        req = json.loads(body.decode("utf-8") if body else "{}")
    except (ValueError, RecursionError) as e:
        # ValueError covers bad UTF-8, bad JSON and an integer longer than
        # Python will convert; RecursionError is a body nested too deeply.
        raise ClientError(f"bad JSON request: {e}")
    if not isinstance(req, dict):
        raise ClientError("request body must be a JSON object")
    return req


REPO_ROOT = os.path.abspath(os.path.dirname(__file__) + "/..")
RULES_DIR = REPO_ROOT + "/rules"


def _find_catala() -> str | None:
    """Locate the catala binary even when the API is launched without
    opam env sourced. Defers any error to the request that needs it."""
    explicit = os.environ.get("HABEAS_CATALA")
    if explicit:
        return explicit if os.path.exists(explicit) else None
    on_path = shutil.which("catala")
    if on_path:
        return on_path
    candidate = os.path.expanduser("~/.opam/catala/bin/catala")
    return candidate if os.path.exists(candidate) else None


CATALA_BIN = _find_catala()


def psql_json(sql: str) -> object:
    """Run a `SELECT json_agg(...)`-shaped query, return parsed JSON.

    The SQL is piped over stdin (NOT `-c`), because psql's `:'var'`
    substitution silently skips `-c` strings. Callers must validate any
    user-derived values themselves before splicing them into `sql`.
    """
    cmd = [
        "psql",
        "-h", PGHOST, "-p", PGPORT, "-U", PGUSER, "-d", PGDATABASE,
        "-At", "--no-psqlrc",
        "-v", "ON_ERROR_STOP=1",
    ]
    out = subprocess.run(cmd, input=sql, capture_output=True, text=True, timeout=15)
    if out.returncode != 0:
        # stderr names the host, port, user and database: log it, do not
        # return it to the caller.
        sys.stderr.write(f"[api] psql failed: {out.stderr.strip()}\n")
        raise RuntimeError("database query failed (see the API server log)")
    raw = out.stdout.strip()
    if not raw or raw == "":
        return []
    return json.loads(raw)


def _clamp_int(value: str | None, default: int, lo: int, hi: int) -> int:
    try:
        n = int(value) if value is not None else default
    except (TypeError, ValueError):
        n = default
    return max(lo, min(hi, n))


def _safe_tribunal(value: str | None) -> str | None:
    if value is None:
        return None
    v = value.strip().upper()
    return v if v in {"DIFC", "ADGM", "SICC"} else None


# ---------- handlers ----------

def handle_health(_qs):
    rows = psql_json("SELECT json_build_object('ok', true, 'judgments', (SELECT count(*) FROM judgments));")
    return {
        "status": rows,
        "disclaimer": (
            "Research artifact. Not legal advice. Not court-endorsed. "
            "Outputs of this API are reproductions of rule structure for "
            "academic study only. Source judgments remain the property of "
            "the issuing court. See /data/tos_audit.md and /SECURITY.md."
        ),
        "version": API_VERSION,
    }


def handle_judgments(qs):
    """Return judgments in the same shape as data/judgments.json.

    `raw_json` was preserved verbatim during migration, so the dashboard
    can swap fetch('data/judgments.json') for fetch('/api/judgments') and
    every existing key (parties.claimant, primitive_scores_v02, coding
    notes, etc.) still resolves.
    """
    limit = _clamp_int(qs.get("limit", [None])[0], 500, 1, 1000)
    tribunal = _safe_tribunal(qs.get("tribunal", [None])[0])
    where = f"WHERE tribunal_code = '{tribunal}'" if tribunal else ""
    return psql_json(f"""
        SELECT coalesce(json_agg(raw_json ORDER BY date_issued DESC NULLS LAST, case_no), '[]')
        FROM (
          SELECT raw_json, date_issued, case_no
          FROM judgments
          {where}
          ORDER BY date_issued DESC NULLS LAST, case_no
          LIMIT {limit}
        ) j;
    """)


def handle_rules(qs):
    limit = _clamp_int(qs.get("limit", [None])[0], 20, 1, 200)
    return psql_json(f"""
        SELECT coalesce(json_agg(t), '[]') FROM (
          SELECT instrument, n_judgments, n_difc, n_adgm, n_sicc
          FROM rule_frequency
          ORDER BY n_judgments DESC, instrument
          LIMIT {limit}
        ) t;
    """)


def handle_tribunal_means(_qs):
    return psql_json("""
        SELECT coalesce(json_agg(t), '[]') FROM (
          SELECT tribunal_code, n_judgments,
                 round(mean_pr_score::numeric, 2) AS mean_pr
          FROM tribunal_means_v02
          ORDER BY mean_pr DESC NULLS LAST
        ) t;
    """)


def handle_search(qs):
    q_raw = (qs.get("q", [""])[0] or "").strip()
    if not q_raw:
        return []
    # Cap query length and strip newlines/quotes — psql -v substitution
    # pastes the value into the SQL text, so we both restrict the alphabet
    # AND wrap it in plainto_tsquery (which is grammar-safe by definition).
    q = "".join(c for c in q_raw if c.isalnum() or c in " -._/").strip()[:200]
    if not q:
        return []
    # alphabet is restricted above, but defence-in-depth: SQL-quote escape
    q_lit = "'" + q.replace("'", "''") + "'"
    limit = _clamp_int(qs.get("limit", [None])[0], 10, 1, 50)
    # LEFT JOIN keeps unlinked-but-searchable raw docs in the result set.
    # `case_no` falls back to the document's inferred case number, so
    # callers tell scored entries from raw-only rows by `is_coded`.
    # ts_headline re-parses the whole judgment, so it runs only on the rows
    # that are returned.
    return psql_json(f"""
        WITH q AS (SELECT plainto_tsquery('english', {q_lit}) AS query),
        top AS (
          SELECT d.id, ts_rank(d.text_tsv, q.query) AS rank
          FROM documents d, q
          WHERE d.text_tsv @@ q.query
          ORDER BY rank DESC, d.id
          LIMIT {limit}
        )
        SELECT coalesce(json_agg(t), '[]') FROM (
          SELECT
            coalesce(j.case_no, d.case_no_inferred, '(unknown)') AS case_no,
            d.tribunal_code,
            j.date_issued,
            d.filename,
            (j.id IS NOT NULL) AS is_coded,
            j.grader_type,
            top.rank,
            ts_headline('english', d.text_extracted, q.query,
                        'StartSel=<<,StopSel=>>,MaxFragments=2,MaxWords=18,MinWords=6') AS snippet
          FROM top
          CROSS JOIN q
          JOIN documents d ON d.id = top.id
          LEFT JOIN judgments j ON j.id = d.judgment_id
          ORDER BY top.rank DESC, d.id
        ) t;
    """)


def handle_rule_modules(_qs):
    """List all rule modules + their schema-extracted scopes."""
    idx_path = f"{RULES_DIR}/_index.json"
    if not os.path.exists(idx_path):
        return []
    with open(idx_path) as f:
        return json.load(f)


def handle_claims(_qs):
    """Claim-type registry — drives the simulator's rule routing."""
    path = f"{RULES_DIR}/_claims.json"
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f)


def handle_jurisdictions(_qs):
    """Multi-jurisdiction routing data: per-tribunal posture, per-rule
    primary jurisdiction + applies_in list, plus the cross-border path
    catalogue. Drives both the conflict-of-laws resolver and the
    cross-border dashboard view."""
    path = f"{RULES_DIR}/_jurisdictions.json"
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f)


def handle_certification_states(_qs):
    """Aggregate the per-module certification state. Returns a
    {module → metadata} dict, with state defaulting to 'draft' when no
    metadata file exists. The spec (lifecycle, transitions, checklist)
    lives at rules/_certification.yaml — served at /api/certification_spec."""
    out = {}
    if not os.path.exists(RULES_DIR):
        return out
    for fn in os.listdir(RULES_DIR):
        if not fn.endswith("_metadata.json"):
            continue
        try:
            with open(f"{RULES_DIR}/{fn}") as f:
                meta = json.load(f)
            module = meta.get("module_name") or fn[:-len("_metadata.json")]
            out[module] = meta
        except (OSError, json.JSONDecodeError):
            continue
    return out


def handle_certification_spec(_qs):
    """Serve the certification spec YAML as plain text for clients that
    want to consume the human-readable form. (For programmatic use,
    /api/certification_states is enough.)"""
    path = f"{RULES_DIR}/_certification.yaml"
    if not os.path.exists(path):
        raise ClientError("no certification spec on disk", 404)
    with open(path) as f:
        return {"yaml": f.read()}


def _load_json(path: str, default):
    if not os.path.exists(path):
        return default
    with open(path) as f:
        return json.load(f)


_TRIBUNAL_CODES = {"DIFC", "ADGM", "SICC", "FOREIGN_ARBITRAL_TRIBUNAL", "HONG_KONG_HIGH_COURT", "ANY"}


def handle_conflict_route(_qs, body: bytes):
    """POST /api/conflict_route — multi-jurisdiction routing.

    Inputs:  {forum, originating_forum?, claim_type, governing_law?}
    Output:  {forum_posture, applicable_rules, recognition_chain,
              public_policy_overrides, narrative}

    The resolver walks three layers:
      1. The local forum's posture (default governing law, recognition
         path, public-policy authority).
      2. Rules whose `applies_in` list includes the forum AND whose
         primary jurisdiction matches the governing law (or fall back
         to the forum's default).
      3. If `originating_forum` is set, append the cross-border-path
         catalogue's recognition chain — these are the gates that must
         be cleared *before* the substantive rules in (2) bind.
    """
    req = _json_object(body)
    forum = str(req.get("forum", "")).upper()
    originating_forum = (req.get("originating_forum") or None)
    if originating_forum:
        originating_forum = str(originating_forum).upper()
    claim_type = str(req.get("claim_type", "")).strip()
    governing_law = (req.get("governing_law") or None)
    if governing_law:
        governing_law = str(governing_law).upper()

    if forum not in _TRIBUNAL_CODES:
        raise ClientError(f"unknown forum: {forum!r}")
    if originating_forum and originating_forum not in _TRIBUNAL_CODES:
        raise ClientError(f"unknown originating_forum: {originating_forum!r}")

    juris = _load_json(f"{RULES_DIR}/_jurisdictions.json", {"tribunals": [], "rule_jurisdictions": [], "cross_border_paths": []})
    claims = _load_json(f"{RULES_DIR}/_claims.json", {"claim_types": []})
    # An unknown claim type used to come back as a normal answer with no
    # rules, which reads as "nothing applies". Empty still means any claim.
    if claim_type and claim_type not in {c["claim_type"] for c in claims.get("claim_types", [])}:
        raise ClientError(f"unknown claim_type: {claim_type!r}")

    forum_posture = next((t for t in juris.get("tribunals", []) if t["code"] == forum), None)

    # Layer (3): cross-border recognition chain (must clear before substantive rules)
    recognition_chain: list[dict] = []
    cb_match = None
    if originating_forum:
        for path in juris.get("cross_border_paths", []):
            if path["local_forum"] != forum:
                continue
            if path.get("originating_forum") != originating_forum:
                continue
            if claim_type and path.get("claim_type") != claim_type:
                continue
            cb_match = path
            break
        if cb_match:
            for mod_name in cb_match.get("recognition_chain", []):
                rule = next((r for r in juris.get("rule_jurisdictions", []) if r["module"] == mod_name), None)
                if rule:
                    recognition_chain.append({**rule, "reason": f"gate to clear for {originating_forum} → {forum}"})

    # Layer (2): substantive rules from the claim registry, filtered by forum + governing law
    applicable_rules: list[dict] = []
    if claim_type:
        ct = next((c for c in claims.get("claim_types", []) if c["claim_type"] == claim_type), None)
        if ct:
            for r in ct.get("applicable_rules", []):
                if r.get("tribunal") == forum:
                    rj = next((rr for rr in juris.get("rule_jurisdictions", [])
                               if rr["module"] == r["module"] and rr["scope"] == r["scope"]), None)
                    merged = {**r, **(rj or {})}
                    applicable_rules.append(merged)

    # If governing_law was supplied and differs from forum, lift any English-law-via-statute
    # interpretation rules that apply in this forum even though they're not registered for the
    # specific claim_type — typical of cross-border substantive claims under ADGM AELR.
    lifted = 0
    if governing_law and governing_law != forum:
        for rj in juris.get("rule_jurisdictions", []):
            if forum in (rj.get("applies_in") or []) and rj.get("primary_jurisdiction") == governing_law:
                already = any(a.get("module") == rj["module"] and a.get("scope") == rj["scope"] for a in applicable_rules)
                if not already and rj.get("role_class") in ("interpretation", "gate"):
                    applicable_rules.append({**rj, "tribunal": forum,
                                             "when": f"Imported into {forum} as {governing_law} rule of decision",
                                             "role": rj.get("role_class")})
                    lifted += 1

    public_policy_overrides = [
        r for r in (recognition_chain + applicable_rules)
        if r.get("public_policy_gate")
    ]

    narrative_lines = []
    if forum_posture:
        narrative_lines.append(f"Local forum: {forum_posture['label']}.")
        narrative_lines.append(f"Default rule of decision: {forum_posture['default_governing_law']}.")
        if forum_posture.get("english_law_via_statute"):
            narrative_lines.append("English common law applies wholesale via statute (the AELR pathway).")
        narrative_lines.append(f"Recognition path: {forum_posture['recognition_path']}.")
        narrative_lines.append(f"Public-policy authority: {forum_posture['public_policy_authority']}.")
    if cb_match:
        narrative_lines.append("")
        narrative_lines.append(f"Cross-border path matched: \"{cb_match['name']}\".")
        narrative_lines.append(cb_match.get("note", ""))
    elif originating_forum:
        narrative_lines.append("")
        narrative_lines.append(f"No cross-border path is encoded from {originating_forum} to {forum} for this claim, "
                               "so no recognition gate is listed. That is a gap in the library and says nothing "
                               "about whether recognition is needed.")
    if governing_law and governing_law != forum:
        narrative_lines.append("")
        narrative_lines.append(f"Governing law ({governing_law}) differs from forum ({forum}); " + (
            f"{lifted} interpretation or gate rule(s) of that law added." if lifted
            else "no further rule of that law is encoded for this forum."))

    return {
        "forum": forum,
        "originating_forum": originating_forum,
        "claim_type": claim_type,
        "governing_law": governing_law,
        "forum_posture": forum_posture,
        "cross_border_path": cb_match,
        "recognition_chain": recognition_chain,
        "applicable_rules": applicable_rules,
        "public_policy_overrides": public_policy_overrides,
        "narrative": narrative_lines,
    }


# Use with fullmatch: `$` would also accept a trailing newline.
_MODULE_RE = re.compile(r"[a-z][a-z0-9_]+")
_SCOPE_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*")


def handle_rule_validate(_qs, body: bytes):
    """POST /api/rule_validate — runs `catala typecheck` against the
    supplied source and returns {ok, stage?, errors?, interpret_output?}.
    The source is written to a temporary directory of its own (so error line
    numbers stay legible) and discarded immediately. Does not touch the rules/ directory."""
    if CATALA_BIN is None:
        raise RuntimeError("catala binary not found")
    req = _json_object(body)
    source = req.get("source")
    source = _rule_source(source)
    # Catala reads text outside a code fence as commentary, so a source with
    # no fence would typecheck as an empty module.
    if not re.search(rb"^```catala(?:-metadata)?\s*$", source, re.MULTILINE):
        return {"ok": False, "stage": "typecheck",
                "errors": "no Catala code found: put the rule inside a ```catala block"}

    with tempfile.TemporaryDirectory(prefix="habeas-validate-") as tmp:
        path = os.path.join(tmp, "rule.catala_en")
        with open(path, "wb") as f:
            f.write(source)
        out = ""
        # typecheck first, then interpret to run any #[test] scopes
        for stage in ("typecheck", "interpret"):
            run = subprocess.run(
                [CATALA_BIN, stage, "--no-stdlib", "rule.catala_en"],
                cwd=tmp, capture_output=True, text=True, timeout=15,
            )
            if run.returncode != 0:
                errors = run.stderr.strip() or run.stdout.strip()
                # The temporary path is of no use to the caller.
                for prefix in (os.path.realpath(tmp), tmp):
                    errors = errors.replace(prefix + os.sep, "")
                return {"ok": False, "stage": stage, "errors": errors}
            out = run.stdout.strip()
        return {"ok": True, "interpret_output": out}


# Catala's `> Include: other.catala_en` reads that file from disk, and its
# error text quotes what it read. A submitted rule must stand alone.
_INCLUDE_RE = re.compile(r"^\s*>\s*Include\b", re.IGNORECASE | re.MULTILINE)


def _rule_source(source) -> bytes:
    """Validate a client-supplied rule source and return it as UTF-8."""
    if not isinstance(source, str) or len(source) > 200_000:
        raise ClientError("source must be a string under 200KB")
    if _INCLUDE_RE.search(source):
        raise ClientError("`> Include` is not accepted: the rule must stand alone in one file")
    try:
        return source.encode("utf-8")
    except UnicodeEncodeError:  # a lone surrogate from a JSON \u escape
        raise ClientError("source contains characters that are not valid Unicode text")


_FILENAME_RE = re.compile(r"[a-z][a-z0-9_]+\.catala_en")


def handle_rule_save(_qs, body: bytes):
    """POST /api/rule_save — admin-mode only. Writes a validated rule
    module to rules/<filename>. Refuses unless HABEAS_ADMIN_MODE=1.
    The whole filename must match `[a-z][a-z0-9_]+\\.catala_en`."""
    if os.environ.get("HABEAS_ADMIN_MODE") != "1":
        raise ClientError("save-back is disabled. Start the API with HABEAS_ADMIN_MODE=1 to enable.", 403)
    if CATALA_BIN is None:
        raise RuntimeError("catala binary not found")
    req = _json_object(body)
    filename = str(req.get("filename", ""))
    source = req.get("source")
    if not _FILENAME_RE.fullmatch(filename):
        raise ClientError(f"bad filename: must match {_FILENAME_RE.pattern}")
    encoded = _rule_source(source)

    # Validate first; refuse to save anything that does not typecheck.
    res = handle_rule_validate(_qs, body)
    if not res.get("ok"):
        return {"saved": False, "validation": res}

    dest = f"{RULES_DIR}/{filename}"
    # Write-then-rename: a crash mid-write cannot leave a truncated rule, and
    # the module never disappears while a run is reading it.
    with _save_lock:
        fd, tmp = tempfile.mkstemp(dir=RULES_DIR, prefix=".save-", suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(encoded)
            os.chmod(tmp, 0o644)
            overwrote = os.path.exists(dest)
            if overwrote:
                # Keep the previous version (*.bak is gitignored) so an
                # overwrite of an existing module is recoverable.
                shutil.copy2(dest, dest + ".bak")
            os.replace(tmp, dest)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
    return {"saved": True, "path": f"rules/{filename}", "overwrote_existing": overwrote}


def _audit_log(module: str, scope: str, inputs: dict,
               output: dict | None, success: bool, error: str | None,
               duration_ms: int, source_label: str | None) -> None:
    """Insert an audit row for a single /api/rule_run call.

    Default (local dev): if the row cannot be written the run still
    returns, and the loss is logged loudly. With HABEAS_AUDIT_REQUIRED=1
    the log is a gate: an unrecorded run returns an error instead.

    Strategy: pack the row as a single JSON document, send to psql, and
    let `jsonb_populate_record` do the typing. Avoids the brittle psql
    `\\set` quoting path (which choked on box-drawing characters in
    catala's error messages).
    """
    canonical_inputs = json.dumps(inputs, sort_keys=True, separators=(",", ":"))
    sha = hashlib.sha256(canonical_inputs.encode("utf-8")).hexdigest()
    row = {
        "module": module,
        "scope": scope,
        "inputs": inputs,
        "output": output,
        "success": success,
        "error": (error or "")[:4000] if error else None,
        "duration_ms": int(duration_ms),
        "inputs_sha256": sha,
        "source_label": (source_label or "")[:64] if source_label else None,
    }
    failure = _insert_audit_row(row)
    if failure is None:
        return
    # The full row was rejected. Inputs are request-controlled (a \u0000
    # is enough to make jsonb refuse them), so a caller must be able neither
    # to run a rule and leave no trace nor to strip their inputs from the
    # record. The fallback row keeps inputs and output as JSON text: inside
    # a string the escape is stored as literal characters, which jsonb takes.
    sys.stderr.write(f"[api] audit row rejected, writing fallback row: {failure}\n")
    reduced = dict(
        row,
        inputs={"_audit": "full row rejected; inputs kept as JSON text",
                "inputs_json": canonical_inputs},
        output=None if output is None else {"output_json": json.dumps(output, sort_keys=True)},
        source_label=_jsonb_safe_text(row["source_label"]) or None,
        error=_jsonb_safe_text("audit: full row rejected; " + (row["error"] or ""))[:4000],
    )
    failure = _insert_audit_row(reduced)
    if failure is None:
        return
    # Last resort: a row with nothing request-controlled in it except the
    # input hash, so no payload can make jsonb refuse it. Only an unreachable
    # database loses this one.
    sys.stderr.write(f"[api] audit fallback row rejected, writing minimal row: {failure}\n")
    minimal = dict(
        reduced,
        module=_jsonb_safe_text(module), scope=_jsonb_safe_text(scope),
        inputs={"_audit": "inputs omitted: full and fallback rows rejected"},
        output=None, source_label=None,
        error="audit: full and fallback rows rejected",
    )
    failure = _insert_audit_row(minimal)
    if failure is None:
        return
    sys.stderr.write(f"[api] AUDIT ROW LOST sha256={sha}: {failure}\n")
    if AUDIT_REQUIRED:
        raise RuntimeError("rule run could not be recorded in the audit log; "
                           "result withheld (HABEAS_AUDIT_REQUIRED=1)")


def _jsonb_safe_text(text: str | None) -> str:
    """Drop what a jsonb string cannot hold: NUL and unpaired surrogates."""
    return (text or "").replace("\x00", "").encode("utf-8", "replace").decode("utf-8")


def _insert_audit_row(row: dict) -> str | None:
    """Insert one rule_runs row. Returns None on success, else the reason."""
    cmd = [
        "psql",
        "-h", PGHOST, "-p", PGPORT, "-U", PGUSER, "-d", PGDATABASE,
        "-At", "--no-psqlrc",
        "-v", "ON_ERROR_STOP=1",
    ]
    # Pass the JSON payload as a dollar-quoted string so embedded
    # quotes, newlines, and backslashes (e.g. \uXXXX inside
    # catala's box-drawing error messages) round-trip cleanly. The
    # payload is request-controlled, so the tag is random per call:
    # a fixed tag could be closed from inside the payload, and
    # stripping it could re-create it ("$$j$j$" -> "$j$").
    json_line = json.dumps(row, separators=(",", ":"))
    tag = "$j" + secrets.token_hex(16) + "$"
    if tag in json_line:
        return "payload collides with its quote tag"
    sql = (
        "INSERT INTO rule_runs\n"
        "  (module, scope, inputs, output, success, error,\n"
        "   duration_ms, inputs_sha256, source_label)\n"
        "SELECT j->>'module', j->>'scope', j->'inputs', j->'output',\n"
        "       (j->>'success')::boolean, j->>'error',\n"
        "       (j->>'duration_ms')::integer, j->>'inputs_sha256',\n"
        "       j->>'source_label'\n"
        f"FROM (SELECT {tag}{json_line}{tag}::jsonb AS j) t;\n"
    )
    try:
        out = subprocess.run(cmd, input=sql, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"{type(e).__name__}: {e}"
    # psql's exit status was previously ignored, so a rejected insert
    # looked like success.
    if out.returncode == 0:
        return None
    # First line only: psql's later lines quote the failing statement, which
    # carries the request inputs, and those must not reach the server log.
    reason = (out.stderr.strip().splitlines() or [""])[0][:200]
    return reason or f"psql exit {out.returncode}"


def handle_rule_run(_qs, body: bytes):
    """POST /api/rule_run — runs `catala interpret -F json` against
    a rule module's named scope, with JSON inputs piped over stdin.
    Logs every evaluation (success, failure or timeout) to the audit table."""
    req = _json_object(body)
    module = str(req.get("module", ""))
    scope = str(req.get("scope", ""))
    inputs = req.get("inputs", {})
    if not isinstance(inputs, dict):
        raise ClientError("inputs must be a JSON object")
    label = req.get("source_label")
    source_label = str(label) if label else None
    if not _MODULE_RE.fullmatch(module):
        raise ClientError(f"bad module name: {module!r}")
    if not _SCOPE_RE.fullmatch(scope):
        raise ClientError(f"bad scope name: {scope!r}")
    rule_file = f"{RULES_DIR}/{module}.catala_en"
    if not os.path.exists(rule_file):
        raise ClientError(f"unknown rule module: {module}", 404)
    # Checked after the request, so a bad request gets the same 4xx on a
    # machine without Catala.
    if CATALA_BIN is None:
        raise RuntimeError(
            "catala binary not found. Activate the opam switch or install "
            "catala at ~/.opam/catala/bin/catala."
        )
    cmd = [
        CATALA_BIN, "interpret",
        "-F", "json",
        "--no-stdlib",
        f"--scope={scope}",
        "--input=-",
        rule_file,
    ]
    t0 = time.time()
    try:
        out = subprocess.run(
            cmd,
            input=json.dumps(inputs),
            capture_output=True, text=True, timeout=15,
        )
    except subprocess.TimeoutExpired as e:
        duration_ms = int((time.time() - t0) * 1000)
        _audit_log(module, scope, inputs, None, False, f"timed out after {e.timeout}s", duration_ms, source_label)
        raise  # _dispatch answers 504
    duration_ms = int((time.time() - t0) * 1000)
    if out.returncode != 0:
        err = out.stderr.strip() or "catala failed"
        _audit_log(module, scope, inputs, None, False, err, duration_ms, source_label)
        # Catala rejected the inputs or a rule assertion failed. The request
        # was understood but cannot be evaluated.
        raise ClientError(err, 422)
    raw = out.stdout.strip()
    if not raw:
        _audit_log(module, scope, inputs, {}, True, None, duration_ms, source_label)
        return {}
    try:
        result = parse_output(raw)
    except ValueError as e:
        _audit_log(module, scope, inputs, None, False, f"parse: {e}", duration_ms, source_label)
        raise RuntimeError(f"could not parse catala output: {e}\n{raw}")
    _audit_log(module, scope, inputs, result, True, None, duration_ms, source_label)
    return result


_DATE_RES = [
    # 5 March 2026 / 5th March 2026 / March 5 2026 / 5-Mar-2026
    re.compile(r"(\d{1,2})(?:st|nd|rd|th)?[\s-]+(January|February|March|April|May|June|July|August|September|October|November|December)[\s-]+(\d{4})", re.IGNORECASE),
    re.compile(r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),?\s+(\d{4})", re.IGNORECASE),
    re.compile(r"\b(\d{1,2})[\s-]+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.?[\s-]+(\d{4})\b", re.IGNORECASE),
    re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"),
    re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b"),
    re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b"),
]
_MONTHS = {m: i for i, m in enumerate(
    ["January","February","March","April","May","June","July","August","September","October","November","December"], start=1)}
_MONTHS_SHORT = {m[:3].lower(): i for m, i in _MONTHS.items()}
# Currency / amount: AED 12,345.67 / USD 1,000 / GBP 12.5 million / £150,000.
# A dollar sign behind letters that are not listed (R$, NT$) is skipped: a
# missing amount is easier to notice than one in the wrong currency.
_CURRENCY_SIGNS = {"$": "USD", "US$": "USD", "S$": "SGD", "HK$": "HKD", "A$": "AUD",
                   "C$": "CAD", "NZ$": "NZD", "£": "GBP", "€": "EUR"}
_AMOUNT_RE = re.compile(
    r"(AED|USD|GBP|EUR|SGD|HKD|AUD|CAD|NZD|£|€|(?<![A-Za-z])(?:US|HK|NZ|[SAC])?\$)\s*((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,4})?(?:\s*(?:million|billion|m|bn))?)\b",
    re.IGNORECASE,
)
# Citation: [2025] SGHC(I) 25 / [2026] ADGMCFI 0006 / [1990] UKHL 2 / CFI 058/2024
_CITATION_RES = [
    re.compile(r"\[(\d{4})\]\s*(SGHC\(I\)|ADGMCFI|UKHL|UKSC|EWCA(?:\s*(?:Civ|Crim))?|EWHC|AC|WLR|SLR|QB|KB)\s*(\d{1,4})"),
    re.compile(r"\b(CFI|ARB|ENF|DEC|CA|TC)\s+(\d{2,5})\s*/\s*(\d{4})\b", re.IGNORECASE),
    re.compile(r"\b(ADGMCFI)-(\d{4})-(\d{2,4})\b"),
    re.compile(r"\b(SIC/OA|OA)\s+(\d{1,3})\s*/\s*(\d{4})\b", re.IGNORECASE),
]
# Parties: capitalised name(s) before/after ` v `. Allows `(1) Foo Ltd
# (2) Bar PJSC ...` enumerated defendants and tolerates trailing
# punctuation. Greedy enough to catch full corporate names but bounded
# at common terminators.
_PARTIES_RE = re.compile(
    r"([A-Z][A-Za-z0-9&.,\-' ]{2,120}?)"
    r"\s+(?:v|vs\.?|versus)\.?\s+"
    r"((?:\(\d+\)\s*)?[A-Z][A-Za-z0-9&.,\-'() ]{2,200}?)"
    r"(?=\s+(?:and|in|where|on|of|claim|order|judgment|application|appeal|the court|para|dated)\b|[\.,\n\[]|$)",
    re.IGNORECASE,
)
# Statutes / RDC / etc.
_INSTRUMENT_RES = [
    re.compile(r"\b(?:RDC|DIFC RDC)\s*(?:Part\s*)?\d{1,3}(?:\.\d{1,3})*"),
    re.compile(r"\bADGM Court Procedure Rules(?: 20\d{2})?\b"),
    re.compile(r"\bADGM (?:Application of English Law Regulations|Arbitration Regulations|Companies Regulations|Real Property Regulations)(?: 20\d{2})?\b"),
    re.compile(r"\bInternational Arbitration Act(?: 1994(?: \(2020 Rev Ed\))?)?\b"),
    re.compile(r"\bNew York Convention\b"),
    re.compile(r"\bs(?:ection)?\s*\d{1,3}(?:\([a-z\d]\))?(?:\([a-z\d]\))?\b", re.IGNORECASE),
    re.compile(r"\bArticle\s*\d{1,4}\b", re.IGNORECASE),
    re.compile(r"\bPractice Direction(?: No\.\s*\d+(?: of \d{4})?)?\b"),
]


def _parse_date_match(m) -> str | None:
    g = m.groups()
    try:
        if len(g) == 3:
            # Determine ordering
            if g[0].isalpha():  # "March 5 2026"
                month = _MONTHS.get(g[0].title()) or _MONTHS_SHORT.get(g[0][:3].lower())
                day, year = int(g[1]), int(g[2])
            elif g[1].isalpha():  # "5 March 2026" / "5 Mar 2026"
                day = int(g[0])
                month = _MONTHS.get(g[1].title()) or _MONTHS_SHORT.get(g[1][:3].lower())
                year = int(g[2])
            elif len(g[0]) == 4:  # "2026-03-05"
                year, month, day = int(g[0]), int(g[1]), int(g[2])
            else:                 # "5/3/2026" or "5.3.2026" — assume DMY
                day, month, year = int(g[0]), int(g[1]), int(g[2])
            if not month or not (1900 <= year <= 2100):
                return None
            return date(year, month, day).isoformat()  # ValueError on 31 February
    except (ValueError, AttributeError):
        return None
    return None


# A long judgment is about 150,000 characters.
MAX_INGEST_CHARS = 200_000
_VERSUS_RE = re.compile(r"\s(?:v|vs|versus)\.?\s", re.IGNORECASE)


class _TextExtractor(html.parser.HTMLParser):
    _SKIP = {"script", "style"}
    # Inline tags join their text with a space; everything here ends a line,
    # so a party name cannot run on into the next paragraph.
    _BREAKS = {"br", "p", "div", "li", "tr", "table", "ul", "ol", "section",
               "article", "header", "footer", "title",
               "h1", "h2", "h3", "h4", "h5", "h6"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skipping = 0

    def handle_starttag(self, tag, attrs):
        self._skipping += tag in self._SKIP
        self.parts.append("\n" if tag in self._BREAKS else " ")

    def handle_endtag(self, tag):
        if tag in self._SKIP and self._skipping:
            self._skipping -= 1
        self.parts.append("\n" if tag in self._BREAKS else " ")

    def handle_data(self, data):
        if not self._skipping:
            self.parts.append(data)


def _visible_text(markup: str) -> str:
    parser = _TextExtractor()
    parser.feed(markup)
    parser.close()
    return "".join(parser.parts)


def _in_text_order(patterns, text: str, value_of) -> list[str]:
    """Distinct values matched by any of `patterns`, in text order."""
    found = sorted(((m.start(), m) for r in patterns for m in r.finditer(text)),
                   key=lambda pair: pair[0])
    values = (value_of(m) for _, m in found)
    return list(dict.fromkeys(v for v in values if v))


def _party_matches(text: str):
    """Party pairs, searched only around each `v`. Running the pattern over
    the entire text took time quadratic in its length."""
    end = 0
    for v in _VERSUS_RE.finditer(text):
        m = _PARTIES_RE.search(text, max(end, v.start() - 125), v.end() + 210)
        if m:
            end = m.end()
            yield m


def handle_ingest(_qs, body: bytes):
    """POST /api/ingest — heuristic regex sweep over pasted plain text
    or HTML. Returns an `events.json`-shaped skeleton: detected dates,
    parties, monetary amounts, citations, and instruments. The sweep is
    deliberately additive (records every match) and lossy (no dedup at
    this layer beyond exact string equality); the human author edits
    the result before saving alongside a Catala rule."""
    req = _json_object(body)
    text = req.get("text", "")
    if not isinstance(text, str) or len(text) > MAX_INGEST_CHARS:
        raise ClientError(f"text must be a string of at most {MAX_INGEST_CHARS:,} characters")

    # Strip HTML tags if it looks like HTML.
    if "<" in text and ">" in text and ("<html" in text.lower() or "<p" in text.lower() or "<div" in text.lower()):
        text = _visible_text(text)

    text = re.sub(r"[ \t\u00a0]+", " ", text).strip()

    # Dates and citations are listed in the order they appear in the text,
    # whichever pattern found them.
    dates = _in_text_order(_DATE_RES, text, _parse_date_match)
    # `dates` keeps the first mention of each date. The decision date is
    # usually the last one mentioned, even if the heading already gave it.
    mentions = sorted((m.start(), d) for r in _DATE_RES for m in r.finditer(text)
                      if (d := _parse_date_match(m)))
    citations = _in_text_order(_CITATION_RES, text, lambda m: m.group(0).strip())

    # Amounts
    amounts: list[dict] = []
    for m in _AMOUNT_RE.finditer(text):
        cur = m.group(1).upper()
        cur = _CURRENCY_SIGNS.get(cur, cur)
        raw = m.group(2)
        normalized_str = raw.replace(",", "").lower().strip()
        multiplier = 1
        if normalized_str.endswith("billion") or normalized_str.endswith("bn"):
            multiplier = 1_000_000_000
            normalized_str = normalized_str.replace("billion", "").replace("bn", "").strip()
        elif normalized_str.endswith("million") or normalized_str.endswith("m"):
            multiplier = 1_000_000
            normalized_str = normalized_str.replace("million", "").replace("m", "").strip()
        try:
            value = float(normalized_str) * multiplier
        except ValueError:
            continue
        if not math.isfinite(value):  # hundreds of digits; Infinity is not JSON
            continue
        amounts.append({
            "currency": cur,
            "value": value,
            "raw": m.group(0),
        })

    # Parties (the V vs. pattern)
    parties: list[dict] = []
    seen_pairs = set()
    for m in _party_matches(text):
        c = m.group(1).strip().rstrip(",.; ")
        d = m.group(2).strip().rstrip(",.; ")
        # Filter out obvious non-party matches: short noun phrases, all-cap roles
        if len(c.split()) > 12 or len(d.split()) > 12:
            continue
        if c.lower() in {"either", "neither", "both", "the parties"} or d.lower() in {"either", "neither", "both"}:
            continue
        key = (c.lower()[:60], d.lower()[:60])
        if key in seen_pairs:
            continue
        seen_pairs.add(key)
        parties.append({"claimant": c, "defendant": d})

    # Instruments / rules cited
    instruments: list[str] = []
    for r in _INSTRUMENT_RES:
        for m in r.finditer(text):
            v = m.group(0).strip()
            if v not in instruments and len(v) >= 3:
                instruments.append(v)

    # Tribunal hint
    tribunal = None
    if re.search(r"\bDIFC\b", text):
        tribunal = "DIFC Courts"
    elif re.search(r"\bADGM\b", text):
        tribunal = "ADGM Courts"
    elif re.search(r"\bSICC\b|\bSGHC\(I\)\b|Singapore International Commercial", text):
        tribunal = "Singapore International Commercial Court"

    # Build events.json skeleton (lifted from the existing trace events files)
    skeleton = {
        "case_no": citations[0] if citations else "",
        "neutral_citation": next((c for c in citations if c.startswith("[")), ""),
        "tribunal": tribunal or "",
        "judge": "",
        "decision_date": mentions[-1][1] if mentions else "",  # heuristic
        "parties": parties[0] if parties else {"claimant": "", "defendant": ""},
        "all_parties": parties,
        "amounts": amounts,
        "all_dates": dates,
        "all_citations": citations,
        "instruments_cited": instruments,
        "fact_summary": "",
        "human_findings_required": [],
        "events": [],
        "_extraction": {
            "n_dates": len(dates),
            "n_citations": len(citations),
            "n_amounts": len(amounts),
            "n_parties_pairs": len(parties),
            "n_instruments": len(instruments),
            "input_chars": len(text),
        }
    }
    return skeleton


def handle_corpus_coverage(_qs):
    """Per-tribunal corpus coverage stats — coded judgments,
    raw-discovered-but-uncoded cases, link rate. Surfaces the
    structured-layer ceiling as an explicit metric."""
    return psql_json("""
        SELECT coalesce(json_agg(t ORDER BY t.tribunal_code), '[]') FROM (
          WITH per_trib AS (
            SELECT
              tribunals.code AS tribunal_code,
              tribunals.full_name AS tribunal_name,
              (SELECT count(*) FROM judgments WHERE tribunal_code = tribunals.code) AS coded_judgments,
              (SELECT count(*) FROM documents WHERE tribunal_code = tribunals.code) AS raw_docs,
              (SELECT count(*) FROM documents WHERE tribunal_code = tribunals.code AND judgment_id IS NOT NULL) AS linked_docs,
              (SELECT count(DISTINCT case_no_inferred) FROM documents
                 WHERE tribunal_code = tribunals.code AND judgment_id IS NULL AND case_no_inferred IS NOT NULL
                   AND case_no_inferred NOT IN (SELECT case_no FROM judgments WHERE tribunal_code = tribunals.code)
              ) AS discovered_uncoded_cases
            FROM tribunals
          )
          SELECT
            tribunal_code,
            tribunal_name,
            coded_judgments,
            raw_docs,
            linked_docs,
            CASE WHEN raw_docs > 0 THEN round(100.0 * linked_docs / raw_docs, 1) ELSE NULL END AS link_pct,
            discovered_uncoded_cases,
            (coded_judgments + discovered_uncoded_cases) AS total_known_cases
          FROM per_trib
        ) t;
    """)


def handle_runs_recent(qs):
    """List the most recent rule_run rows (no input/output bodies — keeps
    the response small; details are loadable per-id via /api/runs/<id>
    if we add that later)."""
    limit = _clamp_int(qs.get("limit", [None])[0], 50, 1, 500)
    return psql_json(f"""
        SELECT coalesce(json_agg(t ORDER BY t.ts DESC), '[]') FROM (
          SELECT id, ts, module, scope, success, error, duration_ms,
                 source_label, inputs_sha256
          FROM rule_runs
          ORDER BY ts DESC
          LIMIT {limit}
        ) t;
    """)


def handle_runs_stats(_qs):
    """Aggregate audit-log stats: per-module run count, success rate,
    median duration. Drives the dashboard's provenance-trail panel."""
    return psql_json("""
        SELECT coalesce(json_agg(t ORDER BY t.runs DESC), '[]') FROM (
          SELECT module, scope,
                 count(*) AS runs,
                 count(*) FILTER (WHERE success) AS successes,
                 round(percentile_cont(0.5) WITHIN GROUP (ORDER BY duration_ms)::numeric, 0) AS median_ms,
                 max(ts) AS last_ts
          FROM rule_runs
          GROUP BY module, scope
        ) t;
    """)


ROUTES = {
    "/api/health":          handle_health,
    "/api/judgments":       handle_judgments,
    "/api/rules":           handle_rules,
    "/api/search":          handle_search,
    "/api/tribunal_means":  handle_tribunal_means,
    "/api/rule_modules":    handle_rule_modules,
    "/api/claims":          handle_claims,
    "/api/runs/recent":     handle_runs_recent,
    "/api/runs/stats":      handle_runs_stats,
    "/api/corpus/coverage": handle_corpus_coverage,
    "/api/jurisdictions":   handle_jurisdictions,
    "/api/certification_states":  handle_certification_states,
    "/api/certification_spec":    handle_certification_spec,
}

POST_ROUTES = {
    "/api/rule_run":        handle_rule_run,
    "/api/rule_validate":   handle_rule_validate,
    "/api/rule_save":       handle_rule_save,
    "/api/ingest":          handle_ingest,
    "/api/conflict_route":  handle_conflict_route,
}


def _printable(text: str) -> str:
    """Escape control characters, so a request cannot forge a log line or
    send escape sequences to the terminal showing the log."""
    return re.sub(r"[\x00-\x1f\x7f-\x9f]", lambda m: f"\\x{ord(m.group()):02x}", text)


class Handler(BaseHTTPRequestHandler):
    server_version = "habeas-api/" + API_VERSION
    timeout = 30  # seconds a client may stall a connection

    def _cors(self):
        # The server binds to 127.0.0.1 by default; the dashboard is served from
        # a sibling local origin. Echo the request Origin only if it is loopback,
        # otherwise omit ACAO entirely. Wildcard "*" was the prior behaviour and
        # turns every POST endpoint into a cross-origin CSRF target.
        origin = self.headers.get("Origin", "")
        # Compare the parsed hostname. A prefix test also matched
        # http://localhost.evil.com, and "null" matched any sandboxed iframe.
        try:
            parsed = urlparse(origin)
            allowed = parsed.scheme == "http" and parsed.hostname in LOOPBACK_HOSTS
        except ValueError:
            allowed = False
        if allowed and origin:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _json(self, status, body):
        payload = json.dumps(body, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header(
            "X-Habeas-Disclaimer",
            "research artifact; not legal advice; not court-endorsed; "
            "see /data/tos_audit.md and /SECURITY.md",
        )
        self.send_header("X-Habeas-Version", API_VERSION)
        self._cors()
        try:
            self.end_headers()
            self.wfile.write(payload)
        except ConnectionError:  # the client went away; there is no one to tell
            self.close_connection = True

    def do_OPTIONS(self):
        if not self._host_ok():
            return self._json(403, {"error": "unexpected Host header"})
        self.send_response(204)
        self._cors()
        self.end_headers()

    def _host_ok(self) -> bool:
        """Reject DNS-rebinding: the Host header must be a name this server
        is meant to answer to. Enforced whatever the bind address, since a
        container bound to 0.0.0.0 and published on the host's loopback is
        still reached as 127.0.0.1. Other names need HABEAS_ALLOWED_HOSTS."""
        host = self.headers.get("Host", "")
        try:
            return (urlparse("//" + host).hostname or "") in ALLOWED_HOSTS
        except ValueError:
            return False

    def _dispatch(self, call):
        """Run a route handler and turn every outcome into a JSON reply."""
        if not _request_slots.acquire(timeout=20):
            return self._json(503, {"error": "server busy, retry shortly"})
        try:
            status, reply = 200, call()
        except ClientError as e:
            status, reply = e.status, {"error": str(e)}
        except subprocess.TimeoutExpired:
            status, reply = 504, {"error": "subprocess timed out"}
        except RecursionError:
            status, reply = 400, {"error": "request is nested too deeply"}
        except RuntimeError as e:
            status, reply = 500, {"error": str(e)}
        except Exception:
            # Anything unexpected: full trace to the log, nothing internal
            # to the client. Without this the connection just dropped.
            sys.stderr.write("[api] unhandled error on " + _printable(self.path) + "\n"
                             + traceback.format_exc())
            status, reply = 500, {"error": "internal error (see the API server log)"}
        finally:
            _request_slots.release()
        # Written after the slot is free, so a slow reader cannot hold one.
        return self._json(status, reply)

    def _url(self):
        """The parsed request target, or None once a 400 has been sent."""
        try:
            return urlparse(self.path)
        except ValueError:  # for example "http://[/"
            self.close_connection = True
            self._json(400, {"error": "malformed request target"})
            return None

    def _method_not_allowed(self):
        self.close_connection = True  # an unread body must not be parsed as a request
        return self._json(405, {"error": f"{self.command} is not supported"})

    do_PUT = do_PATCH = do_DELETE = _method_not_allowed

    def do_HEAD(self):
        self.send_response(405)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        if not self._host_ok():
            return self._json(403, {"error": "unexpected Host header"})
        url = self._url()
        if url is None:
            return None
        handler = ROUTES.get(url.path)
        if handler is None:
            return self._json(404, {"error": "not found", "path": url.path,
                                    "routes": sorted(list(ROUTES.keys()) + list(POST_ROUTES.keys()))})
        return self._dispatch(lambda: handler(parse_qs(url.query)))

    def do_POST(self):
        if not self._host_ok():
            return self._json(403, {"error": "unexpected Host header"})
        url = self._url()
        if url is None:
            return None
        handler = POST_ROUTES.get(url.path)
        if handler is None:
            return self._json(404, {"error": "not found", "path": url.path,
                                    "post_routes": sorted(POST_ROUTES.keys())})
        # Requiring application/json forces a CORS preflight, which only
        # loopback origins pass. A text/plain "simple" POST from any website
        # used to reach these handlers with no preflight at all.
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            return self._json(415, {"error": "Content-Type must be application/json"})
        if self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            return self._json(411, {"error": "chunked bodies are not supported; send Content-Length"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._json(400, {"error": "Content-Length must be an integer"})
        if n < 0:
            return self._json(400, {"error": "Content-Length must not be negative"})
        if n > MAX_BODY_BYTES:
            return self._json(413, {"error": f"request body over {MAX_BODY_BYTES} bytes"})
        body = self.rfile.read(n) if n > 0 else b""
        return self._dispatch(lambda: handler(parse_qs(url.query), body))

    # quieter access log
    def log_message(self, fmt, *args):
        sys.stderr.write(f"[api] {self.log_date_time_string()} {_printable(fmt % args)}\n")


def main():
    server = ThreadingHTTPServer((API_HOST, API_PORT), Handler)
    print(f"[api] listening on http://{API_HOST}:{API_PORT}")
    print(f"[api] db = postgres://{PGUSER}@{PGHOST}:{PGPORT}/{PGDATABASE}")
    print(f"[api] try: curl -s 'http://{API_HOST}:{API_PORT}/api/health'")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
