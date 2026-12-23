#!/usr/bin/env python3
"""Fail if git tracks raw court content.

The three court sites do not allow redistribution (data/tos_audit.md), so
judgment pages, PDFs and extracted text must stay out of the repository.

    python3 scripts/check_no_raw_tracked.py     # exit 1 if any are tracked
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = re.compile(r"^data/raw/|^spike/(judgments|text)/|\.pdf$", re.I)


def raw_paths(paths):
    return [p for p in paths if RAW.search(p)]


def main():
    if not (ROOT / ".git").exists():
        print("not a git checkout, nothing to check")
        return 0
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True,
                            capture_output=True, text=True).stdout.split("\0")
    if not any(listed):
        print("git lists no files; cannot check")
        return 1
    bad = raw_paths(listed)
    for p in bad:
        print(f"tracked raw content: {p}")
    print(f"{len(listed) - 1} tracked files, {len(bad)} raw")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
