"""GTM Pilot — Main Streamlit Application Entry Point."""

import streamlit as st

from config.settings import APP_NAME, APP_SUBTITLE
from database.db import init_db
from modules.analytics import render_analytics_dashboard
from modules.crm import render_crm_pipeline
from modules.lead_scoring import render_lead_scoring
from modules.outreach import render_outreach_generator
from modules.overview import render_overview
from modules.prospect_import import render_prospect_import
from modules.research import render_lead_research
from modules.settings_page import render_settings

st.set_page_config(
    page_title=f"{APP_NAME} · {APP_SUBTITLE}",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Subtle SaaS styling
st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }
    div[data-testid="stMetric"] {
        background-color: rgba(148, 163, 184, 0.08);
        border: 1px solid rgba(148, 163, 184, 0.2);
        border-radius: 10px;
        padding: 12px 16px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Initialize SQLite database automatically on startup
init_db()

PAGES = {
    "Overview": render_overview,
    "Import Prospects": render_prospect_import,
    "Lead Research": render_lead_research,
    "Lead Scoring": render_lead_scoring,
    "Outreach Generator": render_outreach_generator,
    "CRM Pipeline": render_crm_pipeline,
    "Analytics": render_analytics_dashboard,
    "Settings": render_settings,
}

with st.sidebar:
    st.markdown(f"## {APP_NAME}")
    st.caption(APP_SUBTITLE)
    st.divider()
    selected_page = st.radio(
        "Navigation",
        list(PAGES.keys()),
        label_visibility="collapsed",
    )
    st.divider()
    st.caption("Built for Faym Growth & AI GTM")
    st.caption("Human-in-the-loop outbound · SQLite + Gemini")

PAGES[selected_page]()
