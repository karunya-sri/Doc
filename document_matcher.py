"""
document_matcher.py - Detect which required document types are present
                      in a list of filenames.
"""

from typing import Dict, List, Set

from config import DOCUMENT_ALIASES, REQUIRED_DOCUMENTS
from logger import get_logger
from utils import normalize

log = get_logger(__name__)

# Pre-build: alias (normalised) → canonical code
_ALIAS_MAP: Dict[str, str] = {}
for _code, _aliases in DOCUMENT_ALIASES.items():
    for _alias in _aliases:
        _ALIAS_MAP[normalize(_alias)] = _code


def match_document_types(filenames: List[str]) -> Dict[str, bool]:
    """
    Given a list of filenames (including extensions), return a dict
    mapping each required document code to True/False.

    Detection logic
    ---------------
    For each file, strip extension, normalise the stem, then check whether
    any known alias is a *substring* of the normalised stem.
    This catches filenames like:
      "SWIFT Copy.pdf"       → normalises to "swiftcopy" → alias "swiftcopy"
      "Commercial Invoice.pdf" → "commercialinvoice"    → alias "commercialinvoice"
      "EWAY BILL_2024.pdf"   → "ewaybill2024"           → alias "ewaybill"
    """
    found: Set[str] = set()

    for fname in filenames:
        # Strip extension
        stem = fname.rsplit(".", 1)[0] if "." in fname else fname
        norm_stem = normalize(stem)

        for alias_norm, code in _ALIAS_MAP.items():
            if alias_norm in norm_stem:
                if code not in found:
                    log.debug("'%s' matched alias '%s' → %s", fname, alias_norm, code)
                found.add(code)

    result = {code: (code in found) for code in REQUIRED_DOCUMENTS}
    log.info(
        "Matched %d/%d document types from %d filenames.",
        sum(result.values()), len(REQUIRED_DOCUMENTS), len(filenames),
    )
    return result


def documents_found(match_result: Dict[str, bool]) -> List[str]:
    return [code for code, present in match_result.items() if present]


def documents_missing(match_result: Dict[str, bool]) -> List[str]:
    return [code for code, present in match_result.items() if not present]


def is_complete(match_result: Dict[str, bool]) -> bool:
    return all(match_result.values())
