"""
auth.py - Google OAuth 2.0 authentication flow for Streamlit.

Strategy
--------
- On first visit the user is shown a "Sign in with Google" link.
- After redirect, the OAuth code is exchanged for credentials.
- Credentials are stored in st.session_state so they persist for
  the browser session but are never written to disk.
- Helpers return google.oauth2.credentials.Credentials that can be
  passed directly to googleapiclient.discovery.build().
"""

import os
from typing import Optional, Tuple
from urllib.parse import urlencode

import streamlit as st
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow

from config import REDIRECT_URI, SCOPES
from logger import get_logger

log = get_logger(__name__)

# ── Session-state keys ────────────────────────────────────────────────────────
_SS_CREDS   = "gauth_credentials"
_SS_USER    = "gauth_user_info"
_SS_STATE   = "gauth_oauth_state"


def _client_secrets() -> dict:
    """
    Build the client-secrets dict from Streamlit secrets.
    Expected keys under [google_oauth]:
        client_id, client_secret
    """
    cfg = st.secrets.get("google_oauth", {})
    return {
        "web": {
            "client_id":                cfg.get("client_id", ""),
            "client_secret":            cfg.get("client_secret", ""),
            "auth_uri":                 "https://accounts.google.com/o/oauth2/auth",
            "token_uri":                "https://oauth2.googleapis.com/token",
            "redirect_uris":            [REDIRECT_URI],
        }
    }


def get_flow() -> Flow:
    return Flow.from_client_config(
        _client_secrets(),
        scopes=SCOPES,
        redirect_uri=REDIRECT_URI,
    )


def get_auth_url() -> Tuple[str, str]:
    """Return (authorization_url, state)."""
    flow = get_flow()
    url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    return url, state


def exchange_code(code: str) -> Optional[Credentials]:
    """Exchange the OAuth callback code for Credentials."""
    try:
        flow = get_flow()
        flow.fetch_token(code=code)
        creds = flow.credentials
        log.info("OAuth token exchange successful.")
        return creds
    except Exception as exc:
        log.error("Token exchange failed: %s", exc)
        return None


def _creds_to_dict(creds: Credentials) -> dict:
    return {
        "token":         creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri":     creds.token_uri,
        "client_id":     creds.client_id,
        "client_secret": creds.client_secret,
        "scopes":        list(creds.scopes or SCOPES),
    }


def _dict_to_creds(d: dict) -> Credentials:
    return Credentials(
        token=d["token"],
        refresh_token=d.get("refresh_token"),
        token_uri=d.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=d.get("client_id", ""),
        client_secret=d.get("client_secret", ""),
        scopes=d.get("scopes", SCOPES),
    )


def save_credentials(creds: Credentials) -> None:
    st.session_state[_SS_CREDS] = _creds_to_dict(creds)


def load_credentials() -> Optional[Credentials]:
    d = st.session_state.get(_SS_CREDS)
    if not d:
        return None
    creds = _dict_to_creds(d)
    # Refresh if expired
    if creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            st.session_state[_SS_CREDS] = _creds_to_dict(creds)
            log.debug("Credentials refreshed automatically.")
        except Exception as exc:
            log.warning("Could not refresh credentials: %s", exc)
            return None
    return creds


def logout() -> None:
    for key in [_SS_CREDS, _SS_USER, _SS_STATE]:
        st.session_state.pop(key, None)
    log.info("User logged out.")


def is_authenticated() -> bool:
    return load_credentials() is not None


def fetch_user_info(creds: Credentials) -> dict:
    """Retrieve basic profile info and cache in session_state."""
    if _SS_USER in st.session_state:
        return st.session_state[_SS_USER]
    try:
        import requests as _req
        resp = _req.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {creds.token}"},
            timeout=10,
        )
        info = resp.json() if resp.ok else {}
    except Exception as exc:
        log.warning("Could not fetch user info: %s", exc)
        info = {}
    st.session_state[_SS_USER] = info
    return info


def handle_oauth_callback() -> bool:
    """
    Called on every Streamlit rerun.
    If a `code` query-param is present, complete the exchange and return True.
    Returns False if no callback is present.

    Fix: after saving credentials we MUST call st.rerun() so Streamlit
    re-evaluates is_authenticated() with the newly stored session-state value.
    Without the rerun the page renders once more with the old (empty) state
    and shows the login screen again even though the token was saved.
    """
    params = st.query_params
    code = params.get("code")
    if not code:
        return False

    # Already authenticated in a previous rerun – just clear stale params
    if is_authenticated():
        st.query_params.clear()
        return True

    # Exchange the one-time code for tokens
    creds = exchange_code(code)
    if creds:
        save_credentials(creds)
        # Clear the ?code=… from the URL first, then force a clean rerun
        # so the rest of the app sees is_authenticated() == True immediately.
        st.query_params.clear()
        st.rerun()          # <── this is the key fix

    # If exchange failed, fall through; the login page will be shown again
    return False