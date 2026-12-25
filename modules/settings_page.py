"""Settings page for API key, Gemini model selection, and demo database management."""

import streamlit as st

from config.settings import (
    get_api_key_and_source,
    get_gemini_model,
)
from database.db import reset_database
from services.gemini_service import test_gemini_connection


def _mask_key(key: str) -> str:
    """Return a safe masked preview of an API key."""
    if not key:
        return "None"
    if len(key) <= 10:
        return "***"
    return f"{key[:6]}...{key[-4:]}"


def render_settings() -> None:
    """Render the Settings page."""
    st.header("Settings & Configuration")
    st.caption(
        "Configure your Gemini API key for the current session and test connectivity."
    )

    current_key, key_source = get_api_key_and_source()
    current_model = get_gemini_model()

    st.subheader("Gemini API Configuration")
    st.markdown(
        f"For persistent local use, store `GEMINI_API_KEY` in `.env`. "
        f"For Streamlit Community Cloud, add it under **App Settings → Secrets**. "
        f"This app runs on `{current_model}`."
    )

    api_key_input = st.text_input(
        "Session Gemini API Key (optional override)",
        value=st.session_state.get("gemini_api_key_override", ""),
        type="password",
        placeholder="Paste your Google AI Studio GEMINI_API_KEY (starts with AIza...)",
    )

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Save Session Settings", type="primary"):
            st.session_state["gemini_api_key_override"] = api_key_input.strip().strip('"').strip("'")
            st.success("Session API key updated.")
            st.rerun()

    with col2:
        if st.button("Test Gemini Connection"):
            cleaned_input = api_key_input.strip().strip('"').strip("'")
            if cleaned_input:
                st.session_state["gemini_api_key_override"] = cleaned_input
            with st.spinner("Testing Gemini API..."):
                res = test_gemini_connection(api_key_override=cleaned_input)
                if res["ok"] == "true":
                    st.success(res["message"])
                else:
                    st.error(res["message"])
                    st.info(
                        "Make sure you are using a **Google AI Studio** API key (`AIza...`) from "
                        "https://aistudio.google.com/apikey with the Generative Language API enabled, "
                        "and not a placeholder or Vertex/OAuth token."
                    )

    current_key, key_source = get_api_key_and_source()
    st.markdown(
        f"**Key Status:** {'Configured' if current_key else 'Missing'} "
        f"(`{_mask_key(current_key)}` via **{key_source}**) | **Active Model:** `{current_model}`"
    )

    st.divider()
    st.subheader("Demo Database Management")
    st.warning("Resetting the database permanently removes all prospects, research, scores, outreach drafts, and CRM logs.")
    confirm_reset = st.checkbox("I understand this will delete all local SQLite data")
    if st.button("Reset Database", disabled=not confirm_reset):
        reset_database()
        st.success("Database cleared.")
        st.rerun()
