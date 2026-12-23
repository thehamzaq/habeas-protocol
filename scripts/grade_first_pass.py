#!/usr/bin/env python3
"""Score the corpus with a Claude model and keep a record of every call.

Each entry's source text goes to a Claude model through the local `claude`
command, with no tools, no other context and no sight of earlier scores. One
JSON record per entry is written to data/grading_runs/<run id>/: the raw
response, the model that answered, the prompt hash and the hash of the text
that was read. The text itself is not stored (see data/PROVENANCE.md).

Rule fixed before the first run: a primitive the grader calls silent (-1) is
stored as 0, because the rubric defines 0 as "not present in the ruling". It is
listed in coding.silent_primitives so the choice can be reversed.

    python3 scripts/grade_first_pass.py run   --run-id ID [--workers 4]
    python3 scripts/grade_first_pass.py check --run-id ID
    python3 scripts/grade_first_pass.py apply --run-id ID

`run` skips entries that already have a record. All three exit 1 if any
entry is missing or invalid. `check` needs neither the texts nor a model.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _claude_grader import PRIM_KEYS, SP_KEYS, _build_system_prompt  # noqa: E402
from _corpus_files import TEXT_DIRS, text_path  # noqa: E402
from _files import write_json_atomic  # noqa: E402
from validate_corpus import require_valid  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "judgments.json"
RUNS = ROOT / "data" / "grading_runs"
PROMPT = ROOT / "scripts" / "ai_grade_prompt_v0_2.txt"
MODEL = "claude-sonnet-5-6"
CODER = "MaximLabs (logged model run)"
USER_PREFIX = ("Judgment text follows. Apply the v0.2 rubric and return strict "
               "JSON as specified.\n\n=== JUDGMENT ===\n")
KEYS = PRIM_KEYS + SP_KEYS


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def load_corpus():
    return json.loads(CORPUS.read_text())


def full_text_path(entry):
    """The full judgment when the entry points at the court's short summary."""
    path = text_path(entry)
    if path is None or not path.name.endswith("Judgment_Summary.txt"):
        return path
    cite = re.escape(entry["neutral_citation"]).replace(r"\ ", r"\s*")
    # The header line, not any mention: later rulings quote earlier citations.
    # One PDF lost the first letter of "Neutral" in extraction.
    header = re.compile(r"eutral\s+Citation:?\s*" + cite, re.IGNORECASE)
    hits = [p for p in TEXT_DIRS[entry["tribunal"]].glob("*.txt")
            if not p.name.endswith("Summary.txt")
            and header.search(p.read_text(errors="replace")[:8000])]
    if len(hits) != 1:
        raise SystemExit(f"{entry['case_no']}: {len(hits)} full texts carry {entry['neutral_citation']}")
    return hits[0]


def record_paths(run_id, corpus):
    """{entry url: record file}. A case number that covers several judgments
    is not a unique name, so those files also carry the neutral citation."""
    uses = Counter(e["case_no"] for e in corpus)
    paths = {}
    for e in corpus:
        name = e["case_no"] + (" " + e["neutral_citation"] if uses[e["case_no"]] > 1 else "")
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        paths[e["url"]] = RUNS / run_id / f"{slug}.json"
    if len(set(paths.values())) != len(corpus):
        raise SystemExit("two corpus entries map to the same record file")
    return paths


def parse(raw):
    """Scores and rationale from a raw response; ValueError if malformed."""
    match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
    if not match:
        raise ValueError("no JSON object in the response")
    out = json.loads(match.group(0))
    bad = [k for k in KEYS if type(out.get(k)) is not int or out[k] not in (-1, 0, 1, 2)]
    if bad:
        raise ValueError(f"missing or invalid scores: {bad}")
    if not all((out.get("rationale") or {}).get(k) for k in KEYS):
        raise ValueError("a rationale is missing")
    return out


def grade(entry, dest, run_id, system, cli_version, cwd):
    if dest.exists():
        return entry["case_no"], "kept"
    path = full_text_path(entry)
    if path is None:
        return entry["case_no"], "FAILED: source text not on disk"
    text = path.read_text(errors="replace")
    error = None
    for attempt in range(1, 4):
        try:
            done = subprocess.run(
                ["claude", "-p", "--model", MODEL, "--safe-mode", "--tools", "",
                 "--strict-mcp-config", "--no-session-persistence",
                 "--disable-slash-commands", "--system-prompt", system,
                 "--output-format", "json"],
                input=USER_PREFIX + text, capture_output=True, text=True,
                timeout=300, cwd=cwd)
            reply = json.loads(done.stdout)
            if done.returncode or reply.get("is_error"):
                raise ValueError(f"claude exited {done.returncode}: {str(reply.get('result'))[:200]}")
            parse(reply["result"])
        except (ValueError, KeyError, subprocess.TimeoutExpired) as exc:
            error = f"{type(exc).__name__}: {str(exc)[:200]}"
            continue
        write_json_atomic(dest, {
            "case_no": entry["case_no"],
            "neutral_citation": entry.get("neutral_citation"),
            "run_id": run_id,
            "graded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "model_requested": MODEL,
            "models_used": sorted(reply.get("modelUsage", {})),
            "client": f"claude CLI {cli_version}",
            "temperature": "not settable through this client",
            "prompt_template_id": "v0_2_grade",
            "system_prompt_sha256": sha(system),
            "source_file": path.name,
            "source_sha256": sha(text),
            "source_chars": len(text),
            "attempts": attempt,
            "usage": {k: v for k, v in reply.get("usage", {}).items() if isinstance(v, int)},
            "raw_response": reply["result"],
        }, indent=2, ensure_ascii=False)
        return entry["case_no"], "graded"
    return entry["case_no"], f"FAILED: {error}"


def cmd_run(args):
    system = _build_system_prompt(PROMPT)
    version = subprocess.run(["claude", "--version"], capture_output=True, text=True,
                             check=True).stdout.split()[0]
    corpus = load_corpus()
    paths = record_paths(args.run_id, corpus)
    (RUNS / args.run_id).mkdir(parents=True, exist_ok=True)
    # An empty working directory, so no project instructions reach the grader.
    with tempfile.TemporaryDirectory() as cwd, ThreadPoolExecutor(args.workers) as pool:
        results = pool.map(lambda e: grade(e, paths[e["url"]], args.run_id, system, version, cwd), corpus)
        failed = 0
        for case, status in results:
            print(f"{case}: {status}", flush=True)
            failed += status.startswith("FAILED")
    return failed


def load_run(run_id):
    """The corpus, [(entry, path, record, parsed)] for it, and any problems."""
    corpus = load_corpus()
    paths = record_paths(run_id, corpus)
    rows, problems = [], []
    for entry in corpus:
        path = paths[entry["url"]]
        if not path.exists():
            problems.append(f"{entry['case_no']}: no record")
            continue
        record = json.loads(path.read_text())
        if (record["case_no"], record["neutral_citation"]) != (entry["case_no"], entry.get("neutral_citation")):
            problems.append(f"{entry['case_no']}: {path.name} belongs to another judgment")
            continue
        try:
            rows.append((entry, path, record, parse(record["raw_response"])))
        except ValueError as exc:
            problems.append(f"{entry['case_no']}: {exc}")
    strays = {p.name for p in (RUNS / run_id).glob("*.json")} - {p.name for p in paths.values()}
    problems += [f"{name}: matches no corpus entry" for name in sorted(strays)]
    return corpus, rows, problems


def stored_scores(parsed):
    return {k.upper(): max(parsed[k], 0) for k in PRIM_KEYS}


def cmd_check(args):
    """The stored scores must be the ones in the raw responses."""
    _, rows, problems = load_run(args.run_id)
    prompt_hash = sha(_build_system_prompt(PROMPT))
    for entry, path, record, parsed in rows:
        if entry["primitive_scores_v02"] != stored_scores(parsed):
            problems.append(f"{entry['case_no']}: corpus scores differ from the logged response")
        if record["system_prompt_sha256"] != prompt_hash:
            problems.append(f"{entry['case_no']}: prompt or rubric changed since the run")
        if entry["coding"].get("run_log") != str(path.relative_to(ROOT)):
            problems.append(f"{entry['case_no']}: run_log does not point at this run")
    print("\n".join(problems) or f"{len(rows)} entries match their logged responses")
    return len(problems)


def superseded(entry):
    """What the entry carried before this run. Kept as is on a second apply."""
    old = entry["coding"]
    kept = {
        "scores": entry["primitive_scores_v02"],
        "scored_on": old["coded_on"],
        "grader_type": old["grader_type"],
        "coder": old["coder"],
    }
    for key in ("grader_script", "source_file", "rationale", "notes"):
        if key in old:
            kept[key] = old[key]
    return kept


def cmd_apply(args):
    corpus, rows, problems = load_run(args.run_id)
    if problems:
        print("\n".join(problems))
        return len(problems)
    for entry, path, record, parsed in rows:
        before = entry["coding"].get("superseded_scores") or superseded(entry)
        # The first 39 were re-scored before this field recorded who scored them.
        before.setdefault("grader_type", "llm")
        before.setdefault("coder", "MaximLabs (first-pass-claude)")
        entry["primitive_scores_v02"] = stored_scores(parsed)
        entry["coding"] = {
            "coder": CODER,
            "coded_on": record["graded_at"][:10],
            "source_file": record["source_file"],
            "source_sha256": record["source_sha256"],
            "notes": parsed.get("notes", ""),
            "grader_type": "llm",
            "model": record["model_requested"],
            "temperature": record["temperature"],
            "prompt_template_id": record["prompt_template_id"],
            "system_prompt_sha256": record["system_prompt_sha256"],
            "run_date": record["graded_at"][:10],
            "run_log": str(path.relative_to(ROOT)),
            "silent_primitives": [k.upper() for k in PRIM_KEYS if parsed[k] == -1],
            "superseded_scores": before,
        }
    require_valid(corpus)
    write_json_atomic(CORPUS, corpus, indent=2, ensure_ascii=True, newline=False)
    print(f"applied {len(rows)} entries")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["run", "check", "apply"])
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9.-]+", args.run_id):
        parser.error("--run-id: lower-case letters, digits, dots and hyphens only")
    problems = {"run": cmd_run, "check": cmd_check, "apply": cmd_apply}[args.command](args)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
