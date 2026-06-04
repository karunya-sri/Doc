"""
sheet_writer.py - Write document-verification results back to the Google Sheet.

Strategy
--------
1. Ensure document-type columns exist in the header row.
   If they don't exist yet, append them after the last existing column.
2. Batch all value updates into a single batchUpdate call for efficiency.
"""

from typing import Dict, List, Optional

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config import FOUND_MARKER, MISSING_MARKER, REQUIRED_DOCUMENTS
from logger import get_logger
from sheet_reader import SheetMeta, SheetRow
from utils import col_index_to_letter

log = get_logger(__name__)


def _build_service(creds: Credentials):
    return build("sheets", "v4", credentials=creds, cache_discovery=False)


# ── Public API ────────────────────────────────────────────────────────────────

def write_results(
    spreadsheet_id: str,
    creds: Credentials,
    meta: SheetMeta,
    rows: List[SheetRow],
    results: Dict[int, Dict[str, bool]],   # row_index → {doc_code: bool}
) -> None:
    """
    Write verification markers back to the sheet.

    Parameters
    ----------
    results : mapping from SheetRow.row_index → match dict (doc_code → found?)
    """
    service = _build_service(creds)

    # Step 1 – ensure header columns exist; build col_map: doc_code → col_index
    col_map = _ensure_header_columns(service, spreadsheet_id, meta)

    # Step 2 – batch write data cells
    value_ranges = []
    for row in rows:
        if row.row_index not in results:
            continue
        match = results[row.row_index]
        for doc_code, found in match.items():
            col_idx = col_map.get(doc_code)
            if col_idx is None:
                continue
            col_letter = col_index_to_letter(col_idx)
            cell = f"{meta.sheet_name}!{col_letter}{row.row_index}"
            value_ranges.append({
                "range": cell,
                "values": [[FOUND_MARKER if found else MISSING_MARKER]],
            })

    if not value_ranges:
        log.warning("No cells to write.")
        return

    body = {
        "valueInputOption": "RAW",
        "data": value_ranges,
    }
    try:
        resp = (
            service.spreadsheets()
            .values()
            .batchUpdate(spreadsheetId=spreadsheet_id, body=body)
            .execute()
        )
        log.info("Batch update complete: %d cells written.", resp.get("totalUpdatedCells", 0))
    except HttpError as exc:
        log.error("Batch write failed: %s", exc)
        raise


# ── Internals ─────────────────────────────────────────────────────────────────

def _ensure_header_columns(
    service,
    spreadsheet_id: str,
    meta: SheetMeta,
) -> Dict[str, int]:
    """
    Make sure every required document-type column exists in row 1.
    Returns a mapping: doc_code → 0-based column index.
    """
    col_map: Dict[str, int] = dict(meta.doc_cols)  # copy existing

    missing_codes = [c for c in REQUIRED_DOCUMENTS if c not in col_map]
    if not missing_codes:
        return col_map

    # Find first unused column after the last used column
    next_col = meta.total_cols
    header_updates = []

    for code in missing_codes:
        col_map[code] = next_col
        col_letter = col_index_to_letter(next_col)
        header_updates.append({
            "range": f"{meta.sheet_name}!{col_letter}1",
            "values": [[code]],
        })
        next_col += 1

    body = {
        "valueInputOption": "RAW",
        "data": header_updates,
    }
    try:
        service.spreadsheets().values().batchUpdate(
            spreadsheetId=spreadsheet_id, body=body
        ).execute()
        log.info("Added %d new document columns to header.", len(header_updates))
    except HttpError as exc:
        log.error("Failed to write header columns: %s", exc)
        raise

    # Update meta so subsequent callers see the new total
    meta.total_cols = next_col
    meta.doc_cols = col_map
    meta.header.extend(missing_codes)

    return col_map
