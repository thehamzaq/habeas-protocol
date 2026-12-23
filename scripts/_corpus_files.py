"""Find the scraped text file that belongs to a corpus entry.

An entry is matched on the name of the file it was scored from. Case numbers
are not used: one case number can cover several judgments.
"""
import re
from pathlib import Path
from urllib.parse import unquote_plus

ROOT = Path(__file__).resolve().parent.parent
RAW_ROOT = ROOT / "data" / "raw"
TEXT_DIRS = {
    "DIFC Courts": RAW_ROOT / "text",
    "ADGM Courts": RAW_ROOT / "adgm" / "text",
    "Singapore International Commercial Court": RAW_ROOT / "sicc" / "text",
}


def file_key(name):
    """File name without extension, case or punctuation."""
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\.(html|pdf|txt)$", "", name.lower()))


def entry_key(entry):
    """file_key of the document the entry was scored from."""
    source_file = (entry.get("coding") or {}).get("source_file")
    if source_file:
        return file_key(source_file)
    parts = entry["url"].rstrip("/").split("/")
    # ADGM URLs end in <file name>.pdf/<asset id>; the others end in a slug.
    name = parts[-2] if parts[-2].lower().endswith(".pdf") else parts[-1]
    return file_key(unquote_plus(name))


def text_path(entry):
    """Path of the entry's text file, or None if it is not on disk."""
    want = entry_key(entry)
    for path in TEXT_DIRS[entry["tribunal"]].glob("*.txt"):
        if file_key(path.name) == want:
            return path
    return None


def find_raw_text(entry):
    """Text of the judgment behind an entry, or None if it is not on disk."""
    path = text_path(entry)
    return path.read_text(errors="replace") if path else None
