#!/usr/bin/env python3
"""Validate data/judgments.json against data/schema.json and corpus rules.

Checks the schema (the subset of JSON Schema that data/schema.json uses, so
no third-party package is needed), then the rules a schema cannot express:
unique URLs, one entry per neutral citation,
citation year close to the issue year, no placeholder values, and that every
row of data/metadata_corrections.json is applied.

    python3 scripts/validate_corpus.py      # exit 1 on any problem
"""
import copy
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from apply_metadata_corrections import CORRECTIONS, JUDGMENTS, ROOT, apply

SCHEMA = ROOT / "data" / "schema.json"
KNOWN_KEYWORDS = {"$schema", "title", "description", "type", "enum", "required",
                  "properties", "items", "oneOf", "format"}
TYPES = {"object": dict, "array": list, "string": str, "integer": int,
         "number": (int, float), "boolean": bool, "null": type(None)}
PLACEHOLDER = re.compile(r"^\s*$|\[unparsed\]|\.(txt|pdf)$|_", re.I)


def _is_type(value, name):
    if name in ("integer", "number") and isinstance(value, bool):
        return False
    return isinstance(value, TYPES[name])


def schema_errors(value, schema, path=""):
    unknown = set(schema) - KNOWN_KEYWORDS
    if unknown:
        raise SystemExit(f"schema.json uses {sorted(unknown)}, which this validator does not check")
    if "oneOf" in schema:
        if sum(not schema_errors(value, s, path) for s in schema["oneOf"]) != 1:
            return [f"{path}: matches no single alternative"]
    if "type" in schema:
        names = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_is_type(value, n) for n in names):
            return [f"{path}: expected {'/'.join(names)}, got {value!r}"]
    errors = []
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} not allowed")
    if isinstance(value, str):
        if schema.get("format") == "date":
            try:
                date.fromisoformat(value)
            except ValueError:
                errors.append(f"{path}: {value!r} is not a date")
        if schema.get("format") == "uri" and not re.match(r"https://[^\s/]+/\S+$", value):
            errors.append(f"{path}: {value!r} is not an https URL")
    if isinstance(value, dict):
        errors += [f"{path}.{k}: missing" for k in schema.get("required", []) if k not in value]
        for k, sub in schema.get("properties", {}).items():
            if k in value:
                errors += schema_errors(value[k], sub, f"{path}.{k}")
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            errors += schema_errors(item, schema["items"], f"{path}[{i}]")
    return errors


def corpus_errors(judgments):
    schema = json.loads(SCHEMA.read_text())
    errors = []
    for i, j in enumerate(judgments):
        label = f"#{i} {j.get('case_no')}"
        errors += [f"{label} {e}" for e in schema_errors(j, schema)]
        fields = {k: j.get(k) for k in ("case_no", "judge")} | {
            k: (j.get("parties") or {}).get(k) for k in ("claimant", "defendant")}
        errors += [f"{label} .{k}: placeholder {v!r}" for k, v in fields.items()
                   if v is None or PLACEHOLDER.search(v)]
        cite = re.match(r"\[(\d{4})\]", j.get("neutral_citation") or "")
        if cite and not 0 <= int(cite[1]) - int((j.get("date_issued") or "0")[:4]) <= 1:
            errors.append(f"{label}: citation year {cite[1]} against date {j.get('date_issued')}")
    urls = Counter(j.get("url") for j in judgments)
    errors += [f"url used {n} times: {u!r}" for u, n in urls.items() if n > 1]
    cites = Counter(j["neutral_citation"] for j in judgments
                    if j.get("neutral_citation"))
    errors += [f"{c} scored {n} times" for c, n in cites.items() if n > 1]
    return errors


def require_valid(judgments):
    """Stop a merge script before it writes an invalid corpus."""
    errors = corpus_errors(judgments)
    if errors:
        raise SystemExit("Refusing to write judgments.json:\n  " + "\n  ".join(errors[:40]))


def main():
    judgments = json.loads(JUDGMENTS.read_text())
    errors = corpus_errors(judgments)
    pending = apply(copy.deepcopy(judgments), json.loads(CORRECTIONS.read_text())["rows"])
    if pending:
        errors.append(f"{pending} metadata corrections not applied; "
                      "run scripts/apply_metadata_corrections.py")
    for e in errors:
        print(f"  {e}")
    print(f"{len(judgments)} entries, {len(errors)} problems")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
