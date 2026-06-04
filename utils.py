"""
utils.py - Shared utility helpers.
"""

import re
from typing import Optional

# ── Google resource ID extraction ─────────────────────────────────────────────

_SPREADSHEET_ID_RE = re.compile(
    r"/spreadsheets/d/([a-zA-Z0-9_-]+)"
)
_FOLDER_ID_RE = re.compile(
    r"(?:folders/|id=)([a-zA-Z0-9_-]+)"
)


def extract_spreadsheet_id(url_or_id: str) -> Optional[str]:
    """
    Accept either a full Google Sheets URL or a bare spreadsheet ID
    and return the ID portion, or None if it cannot be parsed.
    """
    url_or_id = url_or_id.strip()
    m = _SPREADSHEET_ID_RE.search(url_or_id)
    if m:
        return m.group(1)
    # Bare ID? (no slashes)
    if re.fullmatch(r"[a-zA-Z0-9_-]+", url_or_id):
        return url_or_id
    return None


def extract_folder_id(url_or_id: str) -> Optional[str]:
    """
    Accept either a Google Drive folder URL or a bare folder ID
    and return the ID portion, or None if it cannot be parsed.
    """
    url_or_id = (url_or_id or "").strip()
    if not url_or_id:
        return None
    m = _FOLDER_ID_RE.search(url_or_id)
    if m:
        return m.group(1)
    if re.fullmatch(r"[a-zA-Z0-9_-]+", url_or_id):
        return url_or_id
    return None


# ── String normalisation ──────────────────────────────────────────────────────

def normalize(text: str) -> str:
    """
    Lower-case and strip spaces, underscores, and hyphens so that
    filename keywords can be compared uniformly.
    """
    return re.sub(r"[\s_\-]+", "", text).lower()


# ── Column letter ↔ index helpers ────────────────────────────────────────────

def col_index_to_letter(index: int) -> str:
    """Convert a 0-based column index to an A1-notation column letter (A, B, … Z, AA, …)."""
    result = ""
    index += 1  # make 1-based
    while index:
        index, rem = divmod(index - 1, 26)
        result = chr(65 + rem) + result
    return result


def col_letter_to_index(letter: str) -> int:
    """Convert an A1-notation column letter to a 0-based column index."""
    letter = letter.upper()
    result = 0
    for ch in letter:
        result = result * 26 + (ord(ch) - ord("A") + 1)
    return result - 1


# ── Percentage helper ─────────────────────────────────────────────────────────

def safe_pct(numerator: float, denominator: float, decimals: int = 1) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator * 100, decimals)
