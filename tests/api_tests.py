#!/usr/bin/env python3
"""HTTP checks on api/server.py that need no database.

Starts the real server on a free loopback port. The audit-log insert is
replaced with a no-op, so nothing here reads or writes Postgres; the
corpus endpoints are covered by clients/python/tests with a database up.

    python3 tests/api_tests.py
"""

import http.client
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "api"))
os.environ.pop("HABEAS_ADMIN_MODE", None)

import server  # noqa: E402

FAILS = []
JSON = {"Content-Type": "application/json"}


def check(name, ok, detail=""):
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + ("" if ok else f"  {str(detail)[:300]}"))
    if not ok:
        FAILS.append(name)


def call(method, path, body=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=60)
    try:
        conn.request(method, path, body=body, headers=headers or {})
        r = conn.getresponse()
        raw = r.read()
        return r.status, json.loads(raw) if raw else None, r.headers
    finally:
        conn.close()


def post(path, obj):
    status, body, _ = call("POST", path, json.dumps(obj).encode(), JSON)
    return status, body


def transport():
    check("foreign Host header is refused",
          call("GET", "/api/claims", headers={"Host": "evil.test"})[0] == 403)
    check("unknown path is 404", call("GET", "/api/nope")[0] == 404)
    check("text/plain POST is 415",
          call("POST", "/api/ingest", b"{}", {"Content-Type": "text/plain"})[0] == 415)
    check("PUT is 405", call("PUT", "/api/health")[0] == 405)
    check("body that is not JSON is 400",
          call("POST", "/api/ingest", b"{nope", JSON)[0] == 400)
    check("body that is not an object is 400",
          call("POST", "/api/ingest", b"[]", JSON)[0] == 400)
    _, _, headers = call("GET", "/api/claims", headers={"Origin": "https://evil.test"})
    check("no CORS grant to a foreign origin",
          headers.get("Access-Control-Allow-Origin") in (None, ""), headers)


    check("an integer too long to convert is 400",
          call("POST", "/api/ingest", b'{"text": ' + b"1" * 5000 + b"}", JSON)[0] == 400)
    check("a deeply nested body is 400",
          call("POST", "/api/ingest", b"[" * 100_000, JSON)[0] == 400)
    # Over a raw socket: http.client refuses to send this target.
    with socket.create_connection(("127.0.0.1", PORT), timeout=10) as sock:
        sock.sendall(b"GET http://[/ HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
        status_line = sock.makefile("rb").readline()
    check("a malformed request target is 400", b" 400 " in status_line, status_line)
    check("OPTIONS checks the Host header",
          call("OPTIONS", "/api/ingest", headers={"Host": "evil.test"})[0] == 403)
    status, _, headers = call("OPTIONS", "/api/ingest", headers={"Origin": "http://localhost:8000"})
    check("OPTIONS sends each CORS header once", status == 204
          and all(len(headers.get_all(h) or []) == 1 for h in
                  ("Access-Control-Allow-Origin", "Access-Control-Allow-Methods")), headers)
    check("control characters are escaped in the log",
          server._printable("a\x1b[31m\nb") == "a\\x1b[31m\\x0ab")
    client_disconnect()


def client_disconnect():
    """A client that leaves early is not an internal error, and gets one reply."""
    writes = []

    def broken(_data):
        writes.append(1)
        raise BrokenPipeError
    handler = object.__new__(server.Handler)
    handler.path, handler.headers = "/api/claims", {}
    handler.request_version, handler.requestline, handler.command = "HTTP/1.1", "GET", "GET"
    handler.close_connection = False
    handler.wfile = SimpleNamespace(write=broken, flush=lambda: None)
    try:
        handler._dispatch(lambda: {})
        ok = len(writes) == 1 and handler.close_connection
    except BrokenPipeError:
        ok = False
    check("a client that disconnects is dropped without a second reply", ok, writes)


def routes():
    spec = (ROOT / "api/openapi.yaml").read_text()
    documented = set(re.findall(r"^  (/api/[\w/]+):", spec, re.M))
    served = set(server.ROUTES) | set(server.POST_ROUTES)
    check("openapi.yaml lists exactly the served routes", documented == served, documented ^ served)
    for path in ("/api/claims", "/api/rule_modules", "/api/jurisdictions",
                 "/api/certification_states", "/api/certification_spec"):
        check(f"GET {path}", call("GET", path)[0] == 200)


def stubbed_rule_run(run):
    """Post a rule run with `run` in place of Catala: status, body, audit rows."""
    rows = []
    saved = server.subprocess, server._audit_log, server.CATALA_BIN
    server.subprocess = SimpleNamespace(run=run, TimeoutExpired=subprocess.TimeoutExpired)
    server._audit_log = lambda *a: rows.append(a)
    server.CATALA_BIN = "catala"
    try:
        status, body = post("/api/rule_run", {"module": "difc_rdc_part_38", "scope": "X", "inputs": {}})
    finally:
        server.subprocess, server._audit_log, server.CATALA_BIN = saved
    return status, body, rows


def failed_runs_are_logged():
    """A run that times out or cannot be read still reaches the audit log."""
    def expire(*_a, **_k):
        raise subprocess.TimeoutExpired("catala", 15)
    status, body, rows = stubbed_rule_run(expire)
    check("a timed-out rule run answers 504", status == 504, body)
    check("a timed-out rule run is audit-logged",
          len(rows) == 1 and rows[0][4] is False and "timed out" in rows[0][5], rows)

    for name, printed in (("number too large for a float", '{"x": "' + "9" * 400 + '"}'),
                          ("result that is not JSON", "{")):
        status, body, rows = stubbed_rule_run(
            lambda *_a, printed=printed, **_k: SimpleNamespace(returncode=0, stdout=printed, stderr=""))
        check(f"a {name} answers 500 and is audit-logged", status == 500
              and len(rows) == 1 and rows[0][4] is False and "parse" in rows[0][5], (status, body, rows))


def rules():
    status, body = post("/api/rule_save", {"filename": "x_y.catala_en", "source": "x"})
    check("rule_save is refused outside admin mode", status == 403, body)
    check("unknown module is a client error",
          post("/api/rule_run", {"module": "nope", "scope": "X", "inputs": {}})[0] in (400, 404))
    check("path in a module name is a client error",
          post("/api/rule_run", {"module": "../api/server", "scope": "X", "inputs": {}})[0] == 400)
    check("trailing newline in a module name is a client error",
          post("/api/rule_run", {"module": "difc_rdc_part_38\n", "scope": "X", "inputs": {}})[0] == 400)
    check("trailing newline in a scope name is a client error",
          post("/api/rule_run", {"module": "difc_rdc_part_38", "scope": "X\n", "inputs": {}})[0] == 400)
    failed_runs_are_logged()
    check("unknown forum is a client error",
          post("/api/conflict_route", {"forum": "XX"})[0] == 400)
    check("inputs that are not an object are a client error",
          post("/api/rule_run", {"module": "difc_rdc_part_38", "scope": "X", "inputs": []})[0] == 400)
    conflict_route()
    if server.CATALA_BIN is None:
        print("  skip rule runs: catala not found")
        return
    claim = {"hours_worked": "3", "hourly_rate_aed": "2000",
             "reasonable_disbursements_aed": "1121.75"}
    run = {"module": "difc_rdc_part_38", "scope": "StandardBasisAssessment",
           "inputs": {"claim": claim}}
    status, body = post("/api/rule_run", run)
    check("rule_run reproduces trace 1 (AED 7,121.75)",
          status == 200 and "7121.75" in json.dumps(body), body)
    status, body = post("/api/rule_run", {**run, "inputs": {"claim": {**claim, "hours_worked": "-3"}}})
    check("negative hours are refused with 422", status == 422, body)
    status, body = post("/api/rule_validate", {"source": "declaration scope Empty:"})
    check("rule_validate rejects a source with no Catala block",
          status == 200 and body["ok"] is False, body)
    fence = "```catala\ndeclaration scope Empty:\n  output x content %s\n\nscope Empty:\n  definition x equals 1\n```\n"
    status, body = post("/api/rule_validate", {"source": fence % "integer"})
    check("rule_validate accepts a sound rule", status == 200 and body["ok"] is True, body)
    status, body = post("/api/rule_validate", {"source": fence % "boolean"})
    check("rule_validate errors do not show the temporary path",
          body["ok"] is False and "rule.catala_en" in body["errors"]
          and "habeas-validate-" not in body["errors"], body)
    for include in ("> Include: ../../x.catala_en", "  > include : /tmp/x.catala_en"):
        status, body = post("/api/rule_validate", {"source": include + "\n" + fence % "integer"})
        check(f"rule_validate refuses {include!r}", status == 400, body)


def conflict_route():
    status, body = post("/api/conflict_route", {"forum": "SICC", "claim_type": "no_such_claim"})
    check("unknown claim_type is a client error", status == 400, body)
    data = {name: json.loads((ROOT / f"rules/_{name}.json").read_text())
            for name in ("claims", "jurisdictions")}
    known = {c["claim_type"] for c in data["claims"]["claim_types"]}
    paths = data["jurisdictions"]["cross_border_paths"]
    check("every cross-border path uses a registered claim_type",
          {p["claim_type"] for p in paths} <= known, known)
    for p in paths:
        query = {k: p[v] for k, v in (("forum", "local_forum"), ("claim_type", "claim_type"),
                                      ("originating_forum", "originating_forum"))}
        status, body = post("/api/conflict_route", query)
        check(f"conflict_route matches {p['name']!r}",
              status == 200 and body["cross_border_path"] == p, body)
    status, body = post("/api/conflict_route", {"forum": "DIFC", "originating_forum": "SICC",
                                                "governing_law": "ZZ"})
    text = " ".join(body["narrative"])
    check("conflict_route says when no path or rule is encoded",
          status == 200 and body["cross_border_path"] is None
          and "No cross-border path is encoded" in text
          and "no further rule of that law is encoded" in text, body["narrative"])


def ingest():
    status, b = post("/api/ingest", {"text": (
        "<p>CFI 001/2025 Acme Trading Ltd v Bolt &amp; Sons LLC<br>AED 5000 and "
        "AED 1,234.50, USD 2 million. On 2026-03-05 filed; judgment 3 April 2026. "
        "[2025] ADGMCFI 0006</p>")})
    check("ingest reads case number and parties", status == 200
          and b["case_no"] == "CFI 001/2025"
          and "Bolt & Sons LLC" in json.dumps(b["parties"], ensure_ascii=False)
          and "Sons LLC AED" not in json.dumps(b["parties"]), b)
    status, b = post("/api/ingest", {"text": (
        "April 03, 2026 Orders. Acme Ltd v Bolt Ltd dated 17 October 2025. "
        "Date of Issue: 3 April 2026")})
    check("ingest takes the last date mentioned as the decision date",
          b["decision_date"] == "2026-04-03", b)
    check("ingest leaves the date out of the party name",
          b["parties"]["defendant"] == "Bolt Ltd", b["parties"])
    check("ingest refuses text over the limit",
          post("/api/ingest", {"text": "x" * (server.MAX_INGEST_CHARS + 1)})[0] in (400, 413))
    status, b = post("/api/ingest", {"text": (
        "US$100, S$200, HK$300, A$400, C$500, NZ$600, $700, R$800 and AED " + "9" * 400)})
    check("ingest reads each dollar as its own currency and skips the rest",
          [(a["currency"], a["value"]) for a in b["amounts"]] ==
          [("USD", 100), ("SGD", 200), ("HKD", 300), ("AUD", 400), ("CAD", 500), ("NZD", 600),
           ("USD", 700)], b["amounts"])
    status, b = post("/api/ingest", {"text": "31 February 2026, 5-Mar-2026, 6 Mar 2026, 7-April-2026"})
    check("ingest refuses impossible dates and reads hyphenated ones",
          b["all_dates"] == ["2026-03-05", "2026-03-06", "2026-04-07"], b["all_dates"])
    # Inputs that used to make the regexes backtrack for minutes.
    n = server.MAX_INGEST_CHARS
    for name, text in {"spaces": "A" + " a" * n, "versus": " v" * n, "names": "Aaa v Bbb " * n,
                       "brackets": "<p" + "<" * n, "comments": "<p><!--" * n,
                       "digits": "AED " + "1" * n}.items():
        start = time.time()
        status, _ = post("/api/ingest", {"text": text[:n]})
        took = time.time() - start
        check(f"ingest survives hostile {name}", status == 200 and took < 10, f"{status} {took:.1f}s")


def main():
    global PORT
    server._insert_audit_row = lambda row: None
    server.Handler.log_message = lambda *a: None
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    PORT = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        for group in (transport, routes, rules, ingest):
            group()
    finally:
        httpd.shutdown()
    if FAILS:
        sys.exit(f"\nFAIL: {len(FAILS)} API test(s): " + "; ".join(FAILS))
    print("\napi tests: all passed")


if __name__ == "__main__":
    main()
