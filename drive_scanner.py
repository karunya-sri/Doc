"""
drive_scanner.py - Scan Google Drive folders and return filenames.
Supports concurrent scanning and in-memory TTL caching.
"""

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional, Tuple

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config import DRIVE_PAGE_SIZE, MAX_WORKERS, CACHE_TTL_SECONDS
from logger import get_logger

log = get_logger(__name__)

# ── Simple in-memory TTL cache ────────────────────────────────────────────────
_cache: Dict[str, Tuple[float, List[str]]] = {}   # folder_id → (timestamp, filenames)


def _cache_get(folder_id: str) -> Optional[List[str]]:
    entry = _cache.get(folder_id)
    if entry and (time.time() - entry[0]) < CACHE_TTL_SECONDS:
        return entry[1]
    return None


def _cache_set(folder_id: str, filenames: List[str]) -> None:
    _cache[folder_id] = (time.time(), filenames)


def clear_cache() -> None:
    _cache.clear()
    log.debug("Drive scan cache cleared.")


# ── Core Drive helper ─────────────────────────────────────────────────────────

def _build_service(creds: Credentials):
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def list_files_in_folder(
    folder_id: str,
    creds: Credentials,
    use_cache: bool = True,
) -> List[str]:
    """
    Return a list of all file names inside *folder_id* (non-recursive).
    Results are cached in memory for CACHE_TTL_SECONDS.
    """
    if use_cache:
        cached = _cache_get(folder_id)
        if cached is not None:
            log.debug("Cache hit for folder %s (%d files).", folder_id, len(cached))
            return cached

    service = _build_service(creds)
    filenames: List[str] = []
    page_token: Optional[str] = None
    query = f"'{folder_id}' in parents and trashed = false"

    try:
        while True:
            kwargs = dict(
                q=query,
                pageSize=DRIVE_PAGE_SIZE,
                fields="nextPageToken, files(id, name, mimeType)",
                supportsAllDrives=True,
                includeItemsFromAllDrives=True,
            )
            if page_token:
                kwargs["pageToken"] = page_token

            response = service.files().list(**kwargs).execute()
            files = response.get("files", [])
            for f in files:
                if f.get("mimeType") != "application/vnd.google-apps.folder":
                    filenames.append(f["name"])

            page_token = response.get("nextPageToken")
            if not page_token:
                break

    except HttpError as exc:
        log.error("Drive API error for folder %s: %s", folder_id, exc)

    log.info("Folder %s → %d files found.", folder_id, len(filenames))
    _cache_set(folder_id, filenames)
    return filenames


# ── Batch / concurrent scanning ───────────────────────────────────────────────

def scan_folders_concurrent(
    folder_ids: List[str],
    creds: Credentials,
    progress_callback=None,
) -> Dict[str, List[str]]:
    """
    Scan multiple Drive folders concurrently.

    Returns dict: folder_id → list of filenames.
    progress_callback(completed, total) is called after each folder finishes.
    """
    results: Dict[str, List[str]] = {}
    total = len(folder_ids)
    completed = 0

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        future_map = {
            executor.submit(list_files_in_folder, fid, creds): fid
            for fid in folder_ids
        }
        for future in as_completed(future_map):
            folder_id = future_map[future]
            try:
                results[folder_id] = future.result()
            except Exception as exc:
                log.error("Error scanning folder %s: %s", folder_id, exc)
                results[folder_id] = []
            completed += 1
            if progress_callback:
                try:
                    progress_callback(completed, total)
                except Exception:
                    pass

    return results
