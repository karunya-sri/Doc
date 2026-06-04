"""
app.py - Import Document Verification System (No Auth version)
Upload documents directly and verify them instantly.
"""

import io
import re
from typing import Dict, List
from openpyxl import load_workbook
from auth import load_credentials
from drive_scanner import list_files_in_folder

import pandas as pd
import streamlit as st

from config import APP_ICON, APP_TITLE, APP_VERSION, REQUIRED_DOCUMENTS, FOUND_MARKER, MISSING_MARKER
from document_matcher import match_document_types, documents_found, documents_missing, is_complete
from logger import get_logger
from utils import safe_pct
from auth import (
    get_auth_url,
    handle_oauth_callback,
    is_authenticated,
    load_credentials,
)

log = get_logger(__name__)

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title=APP_TITLE,
    page_icon=APP_ICON,
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=DM+Mono:wght@400;500&display=swap');

html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }

.brand-header {
    background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 60%, #0f4c81 100%);
    border-radius: 16px;
    padding: 1.8rem 2.5rem;
    margin-bottom: 1.5rem;
    display: flex;
    align-items: center;
    gap: 1.5rem;
    box-shadow: 0 4px 24px rgba(15,76,129,0.25);
}
.brand-header h1 { color: #f0f9ff; font-size: 1.7rem; font-weight: 700; margin: 0; }
.brand-header p  { color: #94c8e8; font-size: 0.85rem; margin: 0.2rem 0 0; }

.metric-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 1.1rem 1.2rem;
    text-align: center;
    box-shadow: 0 1px 6px rgba(0,0,0,0.06);
}
.metric-card .val { font-size: 2rem; font-weight: 700; color: #0f4c81; line-height: 1; }
.metric-card .lbl { font-size: 0.74rem; color: #64748b; margin-top: 0.3rem; text-transform: uppercase; letter-spacing: 0.05em; }

.section-title {
    font-size: 1rem; font-weight: 700; color: #1e293b;
    border-left: 4px solid #0f4c81;
    padding-left: 0.7rem; margin: 1.5rem 0 0.8rem;
}

.doc-chip-found   { display:inline-block; background:#dbeafe; color:#1e40af; border-radius:6px; padding:2px 9px; font-size:.75rem; font-weight:600; margin:2px; }
.doc-chip-missing { display:inline-block; background:#fee2e2; color:#991b1b; border-radius:6px; padding:2px 9px; font-size:.75rem; font-weight:600; margin:2px; }

.upload-zone {
    border: 2px dashed #94a3b8;
    border-radius: 12px;
    padding: 2rem;
    text-align: center;
    background: #f8fafc;
    color: #64748b;
    margin-bottom: 1rem;
}

div[data-testid="stProgress"] > div > div { background-color: #0f4c81 !important; }
.stButton > button {
    background: #0f4c81; color: white; border: none;
    border-radius: 8px; font-weight: 600; padding: 0.5rem 1.4rem;
}
.stButton > button:hover { background: #1e3a5f; }
</style>
""", unsafe_allow_html=True)

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown(f"""
<div class="brand-header">
    <div style="font-size:2.8rem">📦</div>
    <div>
        <h1>{APP_TITLE}</h1>
        <p>Upload documents and verify instantly — no login required &nbsp;·&nbsp; v{APP_VERSION}</p>
    </div>
</div>
""", unsafe_allow_html=True)


# Handle OAuth callback
handle_oauth_callback()

# Login check
if not is_authenticated():

    auth_url, state = get_auth_url()

    st.warning("🔐 Google Login Required")

    st.markdown(
        f"""
        <a href="{auth_url}" target="_self">
            <button style="
                background:#4285F4;
                color:white;
                border:none;
                padding:12px 24px;
                border-radius:8px;
                cursor:pointer;
                font-size:16px;">
                Sign in with Google
            </button>
        </a>
        """,
        unsafe_allow_html=True
    )

    st.stop()

    
# ── Sidebar: required docs list ───────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 📋 Required Documents")
    st.caption("All 13 document types checked:")
    for doc in REQUIRED_DOCUMENTS:
        st.markdown(f"- `{doc}`")
    st.divider()
    st.markdown("### ℹ️ How it works")
    st.markdown("""
1. Enter a **Brand / Party name**
2. Upload **all document files** for that brand
3. Click **Verify**
4. See which docs are ✅ found or ❌ missing
5. Add more brands or export results
""")

# ── Session state ─────────────────────────────────────────────────────────────
if "all_results" not in st.session_state:
    st.session_state.all_results = []   # list of dicts


def extract_folder_id(url):
    match = re.search(r"/folders/([a-zA-Z0-9_-]+)", url)
    return match.group(1) if match else None
# ═══════════════════════════════════════════════════════════════════════════════
# UPLOAD & VERIFY SECTION
# ═══════════════════════════════════════════════════════════════════════════════
st.markdown('<div class="section-title">📂 Upload Documents</div>', unsafe_allow_html=True)

col_name, col_upload = st.columns([1, 2])

with col_name:
    brand_name = st.text_input(
        "Brand / Party Name",
        placeholder="e.g. ACME Imports Pvt Ltd",
    )

with col_upload:
    uploaded_files = st.file_uploader(
        "Upload document files (any format)",
        accept_multiple_files=True,
        type=None,
        label_visibility="visible",
        help="Upload PDFs, images, Word docs, Excel files — any file. Detection is based on filename.",
    )

col_btn, col_clear = st.columns([1, 5])
with col_btn:
    verify_clicked = st.button("🔍 Verify Documents", use_container_width=True)
with col_clear:
    if st.button("🗑️ Clear All Results", use_container_width=False):
        st.session_state.all_results = []
        st.rerun()

# ── Verification logic ────────────────────────────────────────────────────────
if verify_clicked:
    if not brand_name.strip():
        st.warning("⚠️ Please enter a Brand / Party name.")

    elif not uploaded_files:
        st.warning("⚠️ Please upload at least one file.")

    else:

        excel_file = uploaded_files[0]

        wb = load_workbook(excel_file)

        ws = wb["25-26 RECORDS"]

        drive_links = []

        for row in ws.iter_rows():

            brand_cell = row[3]   # Column D

            if (
                brand_cell.value
                and str(brand_cell.value).strip().upper()
                == brand_name.strip().upper()
            ):

                if brand_cell.hyperlink:
                    drive_links.append(
                        brand_cell.hyperlink.target
                    )

        folder_url = drive_links[0]

folder_id = extract_folder_id(folder_url)

creds = load_credentials()

if not creds:
    st.error("Google login required.")
    st.stop()

filenames = list_files_in_folder(
    folder_id,
    creds
)

st.write("FILES FOUND:", filenames)

match = match_document_types(filenames)

found = documents_found(match)
missing = documents_missing(match)
complete = is_complete(match)

result = {
    "brand": brand_name.strip(),
    "filenames": filenames,
    "match": match,
    "found": found,
    "missing": missing,
    "complete": complete,
}

existing = [
    r for r in st.session_state.all_results
    if r["brand"] != brand_name.strip()
]

existing.append(result)
st.session_state.all_results = existing

if complete:
    st.success(
        f"✅ {brand_name} — All {len(REQUIRED_DOCUMENTS)} documents found!"
    )
else:
    st.error(
        f"❌ {brand_name} — {len(missing)} document(s) missing: {', '.join(missing)}"
    )
if not all_results:
    st.markdown("""
    <div style="text-align:center;padding:3rem 0;color:#94a3b8;">
        <div style="font-size:3.5rem;margin-bottom:1rem">📁</div>
        <p style="font-size:1.05rem">Upload files above and click <strong>Verify Documents</strong> to get started.</p>
    </div>
    """, unsafe_allow_html=True)
    st.stop()

# ── KPI metrics ───────────────────────────────────────────────────────────────
st.markdown('<div class="section-title">📊 Summary</div>', unsafe_allow_html=True)

total     = len(all_results)
completed = sum(1 for r in all_results if r["complete"])
incomplete = total - completed
total_found   = sum(len(r["found"])   for r in all_results)
total_missing = sum(len(r["missing"]) for r in all_results)
total_possible = total * len(REQUIRED_DOCUMENTS)
success_pct = safe_pct(total_found, total_possible)

c1,c2,c3,c4,c5,c6 = st.columns(6)
kpis = [
    (c1, total,          "Total Brands",  "#0f4c81"),
    (c2, completed,      "Complete",      "#166534"),
    (c3, incomplete,     "Incomplete",    "#991b1b"),
    (c4, total_found,    "Docs Found",    "#0369a1"),
    (c5, total_missing,  "Docs Missing",  "#b45309"),
    (c6, f"{success_pct}%", "Success Rate", "#4f46e5"),
]
for col, val, label, color in kpis:
    with col:
        st.markdown(
            f'<div class="metric-card">'
            f'<div class="val" style="color:{color}">{val}</div>'
            f'<div class="lbl">{label}</div>'
            f'</div>', unsafe_allow_html=True
        )

st.progress(success_pct / 100)
st.caption(f"Overall document coverage: **{success_pct}%** ({total_found} of {total_possible} expected documents found)")

st.divider()

# ── Filters ───────────────────────────────────────────────────────────────────
st.markdown('<div class="section-title">🔍 Filter & Search</div>', unsafe_allow_html=True)
f1, f2, f3, f4 = st.columns([3,1,1,2])
with f1:
    search = st.text_input("Search brand", placeholder="Type to filter…", label_visibility="collapsed")
with f2:
    show_complete   = st.checkbox("✅ Complete",   value=True)
with f3:
    show_incomplete = st.checkbox("❌ Incomplete", value=True)
with f4:
    missing_filter = st.selectbox("Missing doc", ["All"] + REQUIRED_DOCUMENTS, label_visibility="collapsed")

filtered = all_results
if search.strip():
    filtered = [r for r in filtered if search.lower() in r["brand"].lower()]
if not show_complete:
    filtered = [r for r in filtered if not r["complete"]]
if not show_incomplete:
    filtered = [r for r in filtered if r["complete"]]
if missing_filter != "All":
    filtered = [r for r in filtered if missing_filter in r["missing"]]

st.caption(f"Showing **{len(filtered)}** of **{len(all_results)}** brands")

# ── Per-brand cards ───────────────────────────────────────────────────────────
st.markdown('<div class="section-title">📋 Brand Results</div>', unsafe_allow_html=True)

for r in filtered:
    status_color = "#166534" if r["complete"] else "#991b1b"
    status_bg    = "#dcfce7" if r["complete"] else "#fee2e2"
    status_text  = "✅ Complete" if r["complete"] else f"❌ {len(r['missing'])} missing"

    with st.expander(f"{'✅' if r['complete'] else '❌'}  {r['brand']}  —  {status_text}", expanded=not r["complete"]):
        col_l, col_r = st.columns([3, 2])

        with col_l:
            st.markdown("**Document Status:**")
            chips = ""
            for doc in REQUIRED_DOCUMENTS:
                if r["match"].get(doc):
                    chips += f'<span class="doc-chip-found">✓ {doc}</span>'
                else:
                    chips += f'<span class="doc-chip-missing">✗ {doc}</span>'
            st.markdown(chips, unsafe_allow_html=True)

        with col_r:
            st.markdown("**Uploaded files:**")
            for fname in r["filenames"]:
                st.markdown(f"- `{fname}`")

        # Delete button
        if st.button(f"🗑️ Remove {r['brand']}", key=f"del_{r['brand']}"):
            st.session_state.all_results = [x for x in st.session_state.all_results if x["brand"] != r["brand"]]
            st.rerun()

# ── Results table ─────────────────────────────────────────────────────────────
st.markdown('<div class="section-title">📊 Full Results Table</div>', unsafe_allow_html=True)

table_rows = []
for r in filtered:
    row = {
        "Brand":        r["brand"],
        "Status":       "✅ Complete" if r["complete"] else "❌ Incomplete",
        "Found":        len(r["found"]),
        "Missing":      len(r["missing"]),
        "Missing Docs": ", ".join(r["missing"]) if r["missing"] else "—",
    }
    for doc in REQUIRED_DOCUMENTS:
        row[doc] = FOUND_MARKER if r["match"].get(doc) else MISSING_MARKER
    table_rows.append(row)

df = pd.DataFrame(table_rows)

def _status_style(val):
    if "Complete" in str(val):
        return "background-color:#dcfce7;color:#166534;font-weight:600"
    return "background-color:#fee2e2;color:#991b1b;font-weight:600"

def _doc_style(val):
    if val == "X":
        return "background-color:#dbeafe;color:#1e40af;font-weight:700;text-align:center"
    return "color:#cbd5e1;text-align:center"

styled = df.style.applymap(_status_style, subset=["Status"])
for doc in REQUIRED_DOCUMENTS:
    if doc in df.columns:
        styled = styled.applymap(_doc_style, subset=[doc])

st.dataframe(styled, use_container_width=True, height=400)

# ── Export ────────────────────────────────────────────────────────────────────
st.divider()
st.markdown('<div class="section-title">💾 Export Results</div>', unsafe_allow_html=True)

# Summary df
summary_rows = []
for doc in REQUIRED_DOCUMENTS:
    found_count = sum(1 for r in all_results if r["match"].get(doc))
    summary_rows.append({
        "Document": doc,
        "Found":    found_count,
        "Missing":  len(all_results) - found_count,
        "Coverage": f"{safe_pct(found_count, len(all_results))}%",
    })
summary_df = pd.DataFrame(summary_rows)

e1, e2 = st.columns(2)

with e1:
    st.download_button(
        "⬇️ Download CSV",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name="verification_results.csv",
        mime="text/csv",
        use_container_width=True,
    )

with e2:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Verification Results", index=False)
        summary_df.to_excel(writer, sheet_name="Summary", index=False)
    st.download_button(
        "⬇️ Download Excel",
        data=buf.getvalue(),
        file_name="verification_results.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )