"""
dashboard.py - Build summary metrics and DataFrames for the Streamlit dashboard.
"""

from typing import Dict, List, Optional, Tuple

import pandas as pd

from config import FOUND_MARKER, MISSING_MARKER, REQUIRED_DOCUMENTS
from document_matcher import documents_found, documents_missing, is_complete
from logger import get_logger
from utils import safe_pct

log = get_logger(__name__)


# ── Data model ────────────────────────────────────────────────────────────────

class BrandResult:
    """Holds the verification result for a single brand/row."""
    def __init__(
        self,
        row_index: int,
        brand: str,
        folder_link: str,
        folder_id: Optional[str],
        filenames: List[str],
        match: Dict[str, bool],
    ):
        self.row_index   = row_index
        self.brand       = brand
        self.folder_link = folder_link
        self.folder_id   = folder_id
        self.filenames   = filenames
        self.match       = match
        self.found       = documents_found(match)
        self.missing     = documents_missing(match)
        self.complete    = is_complete(match)


# ── Metrics ───────────────────────────────────────────────────────────────────

class DashboardMetrics:
    def __init__(self, results: List[BrandResult]):
        self.total_brands      = len(results)
        self.completed         = sum(1 for r in results if r.complete)
        self.incomplete        = self.total_brands - self.completed
        self.total_found       = sum(len(r.found)   for r in results)
        self.total_missing     = sum(len(r.missing) for r in results)
        self.total_possible    = self.total_brands * len(REQUIRED_DOCUMENTS)
        self.success_pct       = safe_pct(self.total_found, self.total_possible)
        self.completion_pct    = safe_pct(self.completed, self.total_brands)

        # Per-document statistics
        self.doc_stats: Dict[str, Dict] = {}
        for doc in REQUIRED_DOCUMENTS:
            found_count   = sum(1 for r in results if r.match.get(doc))
            missing_count = self.total_brands - found_count
            self.doc_stats[doc] = {
                "found":   found_count,
                "missing": missing_count,
                "pct":     safe_pct(found_count, self.total_brands),
            }


# ── DataFrames ────────────────────────────────────────────────────────────────

def build_results_dataframe(results: List[BrandResult]) -> pd.DataFrame:
    """Main verification results table."""
    records = []
    for r in results:
        row: Dict = {
            "Brand":        r.brand,
            "Folder Link":  r.folder_link,
            "Status":       "✅ Complete" if r.complete else "❌ Incomplete",
            "Found":        len(r.found),
            "Missing":      len(r.missing),
            "Missing Docs": ", ".join(r.missing) if r.missing else "—",
        }
        for doc in REQUIRED_DOCUMENTS:
            row[doc] = FOUND_MARKER if r.match.get(doc) else MISSING_MARKER
        records.append(row)
    return pd.DataFrame(records)


def build_summary_dataframe(metrics: DashboardMetrics) -> pd.DataFrame:
    """Per-document summary table."""
    rows = []
    for doc, stat in metrics.doc_stats.items():
        rows.append({
            "Document": doc,
            "Found":    stat["found"],
            "Missing":  stat["missing"],
            "Coverage": f"{stat['pct']}%",
        })
    return pd.DataFrame(rows)


# ── Filtering helpers ─────────────────────────────────────────────────────────

def filter_results(
    results: List[BrandResult],
    search: str = "",
    show_complete: bool = True,
    show_incomplete: bool = True,
    missing_doc_filter: Optional[str] = None,
) -> List[BrandResult]:
    out = results

    if search.strip():
        q = search.strip().lower()
        out = [r for r in out if q in r.brand.lower()]

    if not show_complete:
        out = [r for r in out if not r.complete]
    if not show_incomplete:
        out = [r for r in out if r.complete]

    if missing_doc_filter and missing_doc_filter != "All":
        out = [r for r in out if missing_doc_filter in r.missing]

    return out


# ── Export helpers ────────────────────────────────────────────────────────────

def export_to_csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def export_to_excel(
    results_df: pd.DataFrame,
    summary_df: pd.DataFrame,
) -> bytes:
    import io
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        results_df.to_excel(writer, sheet_name="Verification Results", index=False)
        summary_df.to_excel(writer, sheet_name="Summary", index=False)
    return buf.getvalue()
