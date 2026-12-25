"""Application settings, constants, and environment configuration."""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

APP_NAME = "GTM Pilot"
APP_SUBTITLE = "AI-Powered Outbound Sales & Personalization Engine"
APP_VERSION = "1.0.0"

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"

DB_PATH = os.getenv("DB_PATH", str(BASE_DIR / "gtm_pilot.db"))
INDIA_BRANDS_CSV_PATH = BASE_DIR / "sample_data" / "india_brands_demo.csv"

PIPELINE_STAGES = [
    "New Lead",
    "Researched",
    "Qualified",
    "Outreach Drafted",
    "Outreach Sent",
    "Replied",
    "Meeting Scheduled",
    "Pilot Opportunity",
    "Not Interested",
]

DEFAULT_SCORING_WEIGHTS = {
    "industry_fit": 25,
    "creator_commerce_potential": 25,
    "target_market_fit": 20,
    "online_brand_presence": 15,
    "partnership_opportunity": 15,
}

CRITERION_LABELS = {
    "industry_fit": "Industry Fit",
    "creator_commerce_potential": "Creator-Commerce Potential",
    "target_market_fit": "Target Market Fit",
    "online_brand_presence": "Online Brand Presence",
    "partnership_opportunity": "Partnership Opportunity",
}

QUALIFICATION_THRESHOLDS = {
    "high": 75,
    "medium": 50,
}


def _clean_secret(value: str) -> str:
    """Strip whitespace, surrounding quotes, and ignore placeholder values."""
    cleaned = (value or "").strip().strip('"').strip("'")
    if cleaned in ("your_gemini_api_key_here", "your_api_key_here"):
        return ""
    return cleaned


def get_secret_or_env(key: str, default: str = "") -> str:
    """Read a configuration value from .env, environment variables, or Streamlit secrets."""
    env_file = BASE_DIR / ".env"
    if env_file.exists():
        load_dotenv(env_file, override=True)

    env_val = _clean_secret(os.getenv(key, ""))
    if env_val:
        return env_val

    try:
        import streamlit as st
        if key in st.secrets:
            secret_val = _clean_secret(str(st.secrets[key]))
            if secret_val:
                return secret_val
    except Exception:
        pass

    return default


def get_api_key_and_source() -> tuple[str, str]:
    """Return (api_key, source_description) for transparent diagnostics."""
    try:
        import streamlit as st
        session_key = _clean_secret(st.session_state.get("gemini_api_key_override", ""))
        if session_key:
            return session_key, "Session override"
    except Exception:
        pass

    env_file = BASE_DIR / ".env"
    if env_file.exists():
        load_dotenv(env_file, override=True)
    env_val = _clean_secret(os.getenv("GEMINI_API_KEY", ""))
    if env_val:
        return env_val, ".env / environment"

    try:
        import streamlit as st
        if "GEMINI_API_KEY" in st.secrets:
            secret_val = _clean_secret(str(st.secrets["GEMINI_API_KEY"]))
            if secret_val:
                return secret_val, "Streamlit secrets"
    except Exception:
        pass

    return "", "Not configured"


def get_gemini_api_key() -> str:
    """Return configured Gemini API key (session override > .env/env > st.secrets)."""
    key, _ = get_api_key_and_source()
    return key


def get_gemini_model() -> str:
    """Return the fixed Gemini model configured for GTM Pilot."""
    return DEFAULT_GEMINI_MODEL
