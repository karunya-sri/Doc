# 📦 Import Document Verification System

A production-grade **Streamlit** application that automatically verifies whether all required import/export documents are present inside Google Drive folders referenced by a Google Sheet.

---

## Architecture

```
import_doc_verifier/
├── app.py               # Streamlit entry point & dashboard UI
├── auth.py              # Google OAuth 2.0 flow
├── config.py            # All constants (document types, aliases, column hints …)
├── dashboard.py         # Metrics, DataFrames, filter helpers, export
├── document_matcher.py  # Filename → document-type detection
├── drive_scanner.py     # Google Drive folder scanning (concurrent + cached)
├── logger.py            # Structured logging with in-memory live buffer
├── sheet_reader.py      # Google Sheets reader (header detection, row parsing)
├── sheet_writer.py      # Batch write of verification results back to sheet
├── utils.py             # Shared helpers (ID extraction, normalisation …)
├── requirements.txt
└── .streamlit/
    └── secrets.toml.template   ← copy → secrets.toml and fill in credentials
```

---

## Quick Start

### 1 · Prerequisites

- Python 3.10+
- A Google Cloud project with these APIs enabled:
  - Google Drive API
  - Google Sheets API
  - Google People API (for user info)
- An OAuth 2.0 **Web application** credential with redirect URI `http://localhost:8501`

### 2 · Install dependencies

```bash
pip install -r requirements.txt
```

### 3 · Configure secrets

```bash
cp .streamlit/secrets.toml.template .streamlit/secrets.toml
# Edit .streamlit/secrets.toml and fill in client_id + client_secret
```

### 4 · Run

```bash
streamlit run app.py
```

Open http://localhost:8501, sign in with Google, paste your Sheet URL, and click **Run Verification**.

---

## Google Sheet Format

| Brand | Folder Link | … |
|-------|-------------|---|
| ACME Corp | https://drive.google.com/drive/folders/ABC123 | |

- The app auto-detects the **Brand** column (looks for headers: `brand`, `name`, `party`, `importer`, `exporter`, `company`).
- The app auto-detects the **Folder** column (looks for headers: `folder`, `drive`, `link`, `url`, `gdrive`).
- After scanning, document columns (`PI`, `SWIFT`, `INV`, …) are **appended automatically** and filled with `X` (found) or blank (missing).

---

## Required Document Types & Aliases

| Code | Recognised filename keywords |
|------|------------------------------|
| `PI` | pi, proformainvoice, proforma |
| `SWIFT` | swift, swiftmessage, swiftcopy |
| `INV` | inv, invoice, comminv, commercialinvoice |
| `PL` | pl, packinglist, packing |
| `AWB` | awb, airwaybill, waybill |
| `INS` | ins, insurance, insurancecertificate |
| `BOE` | boe, billofentry |
| `FC` | fc, foreigncurrency, forexcertificate |
| `GP` | gp, gatepay, gatepass |
| `OOC` | ooc, outofcharge, outofchargeorder |
| `EWAY` | eway, ewaybill, ewaybillcopy |
| `BOEACK` | boeack, boeacknowledgement, billofentryacknowledgement |
| `COSTING` | costing, costingsheet, coststatement |

Detection is **case-insensitive** and ignores spaces, underscores, and hyphens.  
A keyword match is a **substring** check, so `"SWIFT Copy 2024.pdf"` → matches `SWIFT`.

---

## Configuration

All tuneable constants live in `config.py`:

| Constant | Default | Purpose |
|----------|---------|---------|
| `MAX_WORKERS` | 8 | Concurrent Drive folder scan threads |
| `DRIVE_PAGE_SIZE` | 1000 | Files per Drive API page |
| `CACHE_TTL_SECONDS` | 300 | In-memory folder scan cache TTL |
| `FOUND_MARKER` | `"X"` | Written to sheet when doc is present |
| `MISSING_MARKER` | `""` | Written to sheet when doc is absent |

Add new document types or aliases by editing `DOCUMENT_ALIASES` in `config.py`.

---

## Features

- **Google OAuth** – sign in with your Google account; no service-account JSON required.
- **Auto column detection** – brand & folder columns identified by header keywords.
- **Concurrent scanning** – up to 8 Drive folders scanned in parallel.
- **TTL cache** – repeated scans of the same folder within 5 minutes skip the API call.
- **Batch sheet writes** – all cells updated in a single `batchUpdate` API call.
- **Live logs** – real-time scan status visible in the UI.
- **Dashboard** – KPI cards, per-doc coverage bar chart, filterable results table.
- **Export** – one-click CSV and multi-sheet Excel download.
