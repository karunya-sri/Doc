"""
config.py - Central configuration for Import Document Verification System
"""

from typing import Dict, List

# ── OAuth & API Scopes ────────────────────────────────────────────────────────
SCOPES: List[str] = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.readonly",
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
]

# OAuth redirect URI (Streamlit default port)
REDIRECT_URI: str = "http://localhost:8501"

# ── Document Types & Aliases ──────────────────────────────────────────────────
# Key = canonical code written to sheet; Value = list of keyword aliases
DOCUMENT_ALIASES = {
    "PI":      ["pi", "proformainvoice", "proforma"],

    "SWIFT":   ["swift", "swiftmessage", "swiftcopy"],

    "INV":     [
        "inv",
        "invoice",
        "comminv",
        "commercialinvoice",
        "cinv",
        "commercialinv"
    ],

    "PL":      [
        "pl",
        "packinglist",
        "packing"
    ],

    "AWB":     [
        "awb",
        "airwaybill",
        "waybill"
    ],

    "INS":     [
        "ins",
        "insurance",
        "insurancecertificate"
    ],

    "BOE":     [
        "boe",
        "billofentry"
    ],

    "FC":      [
        "fc",
        "foreigncurrency",
        "forexcertificate"
    ],

    "GP":      [
        "gp",
        "gatepay",
        "gatepass"
    ],

    "OOC":     [
        "ooc",
        "outofcharge",
        "outofchargeorder"
    ],

    "EWAY":    [
        "eway",
        "ewaybill",
        "ewaybillcopy"
    ],

    "BOEACK":  [
        "boeack",
        "boeacknowledgement",
        "boeacknowledge",
        "billofentryacknowledgement"
    ],

    "COSTING": [
        "costing",
        "costingsheet",
        "coststatement"
    ],
}
# Required document types (same as DOCUMENT_ALIASES keys)
REQUIRED_DOCUMENTS: List[str] = list(DOCUMENT_ALIASES.keys())

# ── Google Sheet Column Configuration ────────────────────────────────────────
# Column header names to look for (case-insensitive) when reading the sheet
BRAND_COLUMN_HINTS: List[str] = ["brand", "name", "party", "importer", "exporter", "company"]
FOLDER_COLUMN_HINTS: List[str] = ["folder", "drive", "link", "url", "gdrive"]

# Column header prefix written for each document type
DOC_COLUMN_PREFIX: str = ""  # e.g. "PI", "SWIFT", etc. written as-is

# Value written when document is present / absent
FOUND_MARKER: str   = "X"
MISSING_MARKER: str = ""

# ── Scanning & Performance ────────────────────────────────────────────────────
MAX_WORKERS: int = 8          # Concurrent Drive folder scans
DRIVE_PAGE_SIZE: int = 1000   # Files fetched per Drive API page
CACHE_TTL_SECONDS: int = 300  # In-memory Drive scan cache TTL

# ── UI / Dashboard ────────────────────────────────────────────────────────────
APP_TITLE: str    = "Import Document Verification System"
APP_ICON: str     = "📦"
APP_VERSION: str  = "1.0.0"

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_FORMAT: str  = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
LOG_DATEFMT: str = "%Y-%m-%d %H:%M:%S"
