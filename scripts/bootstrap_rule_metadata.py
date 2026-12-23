#!/usr/bin/env python3
"""Generate per-rule `<module>_metadata.json` from each rule module's
`#[test]` scopes. Existing files keep their hand-written fields; only
`test_scopes` is refreshed.

A new module starts at `state: draft` with a placeholder citation to
fill in by hand. A reviewer can then promote modules to `submitted` / `reviewed`
/ `certified` by editing the metadata file.

Run once at install / when new modules are added:
    python3 scripts/bootstrap_rule_metadata.py
"""
from __future__ import annotations
import json
import re
import sys
from pathlib import Path

from _files import write_json_atomic

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RULES = ROOT / "rules"


def extract_test_scopes(rule_path: Path) -> list[str]:
    text = rule_path.read_text()
    return re.findall(r"#\[test\]\s+declaration scope\s+([A-Za-z][A-Za-z0-9_]*)", text)


def main():
    if not RULES.exists():
        sys.exit(f"rules/ not found at {RULES}")
    written = 0
    skipped = 0
    for rule_path in sorted(RULES.glob("*.catala_en")):
        module = rule_path.stem
        meta_path = RULES / f"{module}_metadata.json"
        if meta_path.exists():
            # Hand-maintained fields are left alone; test_scopes is derived
            # from the .catala_en and is refreshed so it cannot go stale.
            meta = json.loads(meta_path.read_text())
            scopes = extract_test_scopes(rule_path)
            if meta.get("test_scopes") != scopes:
                meta["test_scopes"] = scopes
                write_json_atomic(meta_path, meta, newline=True)
                print(f"  refreshed test_scopes in rules/{module}_metadata.json")
            skipped += 1
            continue
        meta = {
            "module_name": module,
            "human_label": module,
            "author": "Hamza Qureshi <thehamzaq@gmail.com>",
            "source_authorities": [
                {"kind": "bespoke", "citation": "(populate me: sources unknown)"}],
            "test_scopes": extract_test_scopes(rule_path),
            "reviewers": [],
            "lawyer_of_record": None,
            "certification": {
                "state": "draft",
                "states_history": [],
            },
        }
        write_json_atomic(meta_path, meta, newline=True)
        written += 1
        print(f"  wrote rules/{module}_metadata.json (state=draft)")
    print(f"\nWrote {written} new metadata files; skipped {skipped} existing.")
    print("Edit each file to advance through draft → submitted → reviewed → certified.")


if __name__ == "__main__":
    main()
