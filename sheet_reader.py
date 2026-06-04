"""
sheet_reader.py - Read and parse rows from a Google Sheet.
"""

from typing import Dict, List, Optional, Tuple

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config import BRAND_COLUMN_HINTS, FOLDER_COLUMN_HINTS, REQUIRED_DOCUMENTS
from logger import get_logger
from utils import normalize

log = get_logger(__name__)


# ── Data model ────────────────────────────────────────────────────────────────

class SheetRow:
    """Represents one data row from the sheet."""
    def __init__(
        self,
        row_index: int,
        brand: str,
        folder_link: str,
        raw: List[str],
    ):
        self.row_index   = row_index    # 1-based row number in the sheet
        self.brand       = brand
        self.folder_link = folder_link
        self.raw         = raw          # original cell values


# ── Service builder ───────────────────────────────────────────────────────────

def _build_service(creds: Credentials):
    return build("sheets", "v4", credentials=creds, cache_discovery=False)


# ── Main reader ───────────────────────────────────────────────────────────────

def read_sheet(
    spreadsheet_id: str,
    creds: Credentials,
    sheet_name: Optional[str] = None,
) -> Tuple[List[SheetRow], "SheetMeta"]:
    """
    Read all rows from the given spreadsheet.

    Returns
    -------
    rows : list of SheetRow
    meta : SheetMeta (column indices, header row, etc.)
    """
    service = _build_service(creds)

    # Determine sheet name (default: first sheet)
    if sheet_name is None:
        sheet_name = _get_first_sheet_name(service, spreadsheet_id)

    range_name = sheet_name  # reads entire sheet
    try:
        result = (
            service.spreadsheets()
            .values()
            .get(spreadsheetId=spreadsheet_id, range=range_name)
            .execute()
        )
    except HttpError as exc:
        log.error("Failed to read sheet %s: %s", spreadsheet_id, exc)
        raise

    values: List[List[str]] = result.get("values", [])
    if not values:
        log.warning("Sheet is empty.")
        return [], SheetMeta(sheet_name=sheet_name)

    # First row is header
    header: List[str] = [str(c).strip() for c in values[0]]
    log.info("Sheet headers: %s", header)

    meta = SheetMeta(
        sheet_name=sheet_name,
        header=header,
        brand_col=_find_col(header, BRAND_COLUMN_HINTS),
        folder_col=_find_col(header, FOLDER_COLUMN_HINTS),
        doc_cols=_find_doc_cols(header),
        total_cols=len(header),
    )

    log.info(
        "Column mapping → brand=%s folder=%s",
        meta.brand_col, meta.folder_col,
    )

    rows: List[SheetRow] = []
    for i, raw_row in enumerate(values[1:], start=2):  # row index 2 = data row 1
        raw = [str(c).strip() if c else "" for c in raw_row]
        # Pad to header length
        while len(raw) < len(header):
            raw.append("")

        brand = raw[meta.brand_col] if meta.brand_col is not None else ""
        folder = raw[meta.folder_col] if meta.folder_col is not None else ""

        if not brand and not folder:
            continue  # skip fully empty rows

        rows.append(SheetRow(row_index=i, brand=brand, folder_link=folder, raw=raw))

    log.info("Read %d data rows from sheet.", len(rows))
    return rows, meta


# ── Sheet meta ────────────────────────────────────────────────────────────────

class SheetMeta:
    def __init__(
        self,
        sheet_name: str = "Sheet1",
        header: Optional[List[str]] = None,
        brand_col: Optional[int] = None,
        folder_col: Optional[int] = None,
        doc_cols: Optional[Dict[str, int]] = None,
        total_cols: int = 0,
    ):
        self.sheet_name  = sheet_name
        self.header      = header or []
        self.brand_col   = brand_col
        self.folder_col  = folder_col
        self.doc_cols    = doc_cols or {}   # doc_code → existing col index
        self.total_cols  = total_cols


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_first_sheet_name(service, spreadsheet_id: str) -> str:
    meta = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
    sheets = meta.get("sheets", [])
    if sheets:
        return sheets[0]["properties"]["title"]
    return "Sheet1"


def _find_col(header: List[str], hints: List[str]) -> Optional[int]:
    """Return the first column index whose header matches any hint."""
    norm_hints = [normalize(h) for h in hints]
    for i, h in enumerate(header):
        if normalize(h) in norm_hints:
            return i
    return 0  # fallback to first column


def _find_doc_cols(header: List[str]) -> Dict[str, int]:
    """Find existing document-type columns (if any were written in a previous run)."""
    mapping: Dict[str, int] = {}
    for doc in REQUIRED_DOCUMENTS:
        norm_doc = normalize(doc)
        for i, h in enumerate(header):
            if normalize(h) == norm_doc:
                mapping[doc] = i
                break
    return mapping
