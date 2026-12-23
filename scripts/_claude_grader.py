"""Shared Claude grading helper for the perturbation scripts.

Usage (from a script):
    from _claude_grader import grade_judgment

    result = grade_judgment(
        text,
        model="claude-sonnet-5-6",
        prompt_template_path="scripts/ai_grade_prompt_v0_2.txt",
    )

Requires: ANTHROPIC_API_KEY in env, anthropic Python package
(`sfw pip install anthropic`, or plain pip).
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# The model that produced the stored scores. It rejects temperature,
# top_p and top_k, so repeated calls can differ; that variation is what the
# test-retest script measures.
DEFAULT_MODEL = "claude-sonnet-5-6"
# Covers thinking as well as the JSON: a tight limit returns no text at all.
MAX_TOKENS = 16000
DEFAULT_PROMPT_PATH = ROOT / "scripts" / "ai_grade_prompt_v0_2.txt"
DEFAULT_RUBRIC_PATH = ROOT / "data" / "primitives.json"
PRIM_KEYS = ["pr1", "pr2", "pr3", "pr4", "pr5", "pr6"]
SP_KEYS = ["sp1", "sp2"]


def _client():
    try:
        import anthropic
    except ImportError:
        raise RuntimeError(
            "anthropic package not installed. See requirements.txt"
        )
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY not set in environment")
    return anthropic.Anthropic(api_key=api_key)


def _build_system_prompt(prompt_template_path: Path,
                         rubric_path: Path = DEFAULT_RUBRIC_PATH) -> str:
    template = Path(prompt_template_path).read_text()
    rubric = Path(rubric_path).read_text()
    # The template ends with a placeholder marker; replace it with the rubric.
    if "[The full text of data/primitives.json v0.2 is concatenated" in template:
        # Naive insertion: append rubric at the placeholder boundary.
        body = template.split("# Rubric (v0.2)\n\n", 1)
        if len(body) == 2:
            return body[0] + "# Rubric (v0.2)\n\n" + rubric + "\n\nEnd of prompt. Return ONLY the JSON object specified above.\n"
    return template + "\n\n# Rubric (v0.2)\n\n" + rubric


def ask_json(user_message: str, *, system: str | None = None,
             model: str = DEFAULT_MODEL) -> dict:
    """One API call. Returns the JSON object in the reply, or raises."""
    msg = _client().messages.create(
        model=model,
        max_tokens=MAX_TOKENS,
        messages=[{"role": "user", "content": user_message}],
        **({"system": system} if system else {}),
    )
    if msg.stop_reason != "end_turn":
        raise ValueError(f"Incomplete response: stop_reason={msg.stop_reason}")
    text = "".join(b.text for b in msg.content if b.type == "text")
    m = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not m:
        raise ValueError(f"No JSON in response. Raw:\n{text[:500]}")
    return json.loads(m.group(0))


def grade_judgment(
    judgment_text: str,
    *,
    model: str = DEFAULT_MODEL,
    prompt_template_path: Path = DEFAULT_PROMPT_PATH,
    extra_instruction: str | None = None,
    user_message_prefix: str = "Judgment text follows. Apply the v0.2 rubric and return strict JSON as specified.\n\n=== JUDGMENT ===\n",
) -> dict:
    """Single API call. Returns parsed JSON dict; raises on parse failure.
    `extra_instruction` is appended to the system prompt for perturbation runs."""
    system = _build_system_prompt(prompt_template_path)
    if extra_instruction:
        system = system + "\n\n" + extra_instruction
    return ask_json(user_message_prefix + judgment_text, system=system, model=model)


def normalise_score(v):
    """Coerce score to int in {-1, 0, 1, 2}; otherwise None."""
    try:
        i = int(v)
        if i in (-1, 0, 1, 2):
            return i
    except (ValueError, TypeError):
        pass
    return None


def per_primitive(result: dict) -> dict:
    return {k: normalise_score(result.get(k)) for k in PRIM_KEYS + SP_KEYS}
