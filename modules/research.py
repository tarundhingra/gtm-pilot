"""Module 2: AI Lead Research & Website Enrichment."""

import streamlit as st

from database.db import (
    add_crm_activity,
    get_all_prospects,
    get_research_result,
    save_research_result,
    update_prospect_status,
)
from prompts.research_prompt import RESEARCH_SYSTEM_INSTRUCTION, build_research_prompt
from services.gemini_service import (
    GeminiServiceError,
    ResearchOutput,
    generate_structured_json,
)
from services.website_service import fetch_website_content
from utils.helpers import format_prospect_label


def run_company_research(prospect: dict, fetch_website: bool = True) -> dict:
    """Execute website extraction + Gemini structured research and persist to SQLite."""
    if fetch_website and prospect.get("website_url"):
        website_data = fetch_website_content(prospect["website_url"])
    else:
        website_data = {
            "status": "not_attempted" if prospect.get("website_url") else "not_provided",
            "source_url": prospect.get("website_url") or "",
            "title": "",
            "meta_description": "",
            "text_excerpt": "",
            "error": "",
        }

    prompt = build_research_prompt(prospect, website_data)
    ai_result = generate_structured_json(
        prompt=prompt,
        schema_model=ResearchOutput,
        system_instruction=RESEARCH_SYSTEM_INSTRUCTION,
        temperature=0.25,
    )

    research_payload = {
        "source_url": website_data.get("source_url") or prospect.get("website_url", ""),
        "website_fetch_status": website_data.get("status", "not_attempted"),
        "website_excerpt": website_data.get("text_excerpt", "")[:1500],
        "company_overview": ai_result.get("company_overview", ""),
        "what_company_sells": ai_result.get("what_company_sells", ""),
        "target_audience": ai_result.get("target_audience", ""),
        "industry_and_market": ai_result.get("industry_and_market", ""),
        "online_positioning": ai_result.get("online_positioning", ""),
        "creator_marketing_signals": ai_result.get("creator_marketing_signals", ""),
        "creator_commerce_opportunities": ai_result.get("creator_commerce_opportunities", ""),
        "faym_benefit": ai_result.get("faym_benefit", ""),
        "suggested_partnership_angle": ai_result.get("suggested_partnership_angle", ""),
        "verified_facts": ai_result.get("verified_facts", []),
        "ai_hypotheses": ai_result.get("ai_hypotheses", []),
        "missing_information": ai_result.get("missing_information", []),
        "raw_response": ai_result,
        "model_used": ai_result.get("_model_used", ""),
    }

    save_research_result(prospect["id"], research_payload)
    if prospect.get("status") == "New Lead":
        update_prospect_status(
            prospect["id"],
            "Researched",
            note="AI company research completed.",
            activity_type="AI Research",
        )
    else:
        add_crm_activity(
            prospect["id"],
            "AI Research",
            "Refreshed AI company research.",
        )

    return get_research_result(prospect["id"]) or research_payload


def render_lead_research() -> None:
    """Render the Lead Research page."""
    st.header("AI Lead Research & Enrichment")
    st.caption(
        "Analyze prospect websites and generate structured creator-commerce intelligence with clear fact vs. hypothesis separation."
    )

    prospects = get_all_prospects()
    if not prospects:
        st.info("No prospects found. Import prospects first on the **Import Prospects** page.")
        return

    labels = {format_prospect_label(p): p for p in prospects}
    selected_label = st.selectbox("Select a Prospect", list(labels.keys()))
    prospect = labels[selected_label]

    col_opt1, col_opt2 = st.columns([2, 1])
    with col_opt1:
        fetch_web = st.checkbox(
            "Attempt to fetch public website content (requests + BeautifulSoup)",
            value=True,
        )
    with col_opt2:
        research_btn = st.button("Research Company", type="primary", use_container_width=True)

    if research_btn:
        with st.spinner(f"Researching {prospect['company_name']} with Gemini..."):
            try:
                run_company_research(prospect, fetch_website=fetch_web)
                st.success(f"Research saved for **{prospect['company_name']}**.")
                st.rerun()
            except GeminiServiceError as exc:
                st.error(str(exc))

    saved = get_research_result(prospect["id"])
    if not saved:
        st.info("No saved research yet for this prospect. Click **Research Company** to run AI analysis.")
        return

    st.divider()
    meta_col1, meta_col2, meta_col3 = st.columns(3)
    meta_col1.markdown(f"**Source URL:** {saved.get('source_url') or 'Unavailable'}")
    meta_col2.markdown(f"**Website Fetch:** `{saved.get('website_fetch_status', 'unknown')}`")
    meta_col3.markdown(f"**Model:** `{saved.get('model_used') or 'N/A'}`")

    st.subheader("Commercial Intelligence")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Company Overview**")
        st.write(saved.get("company_overview", ""))
        st.markdown("**What the Company Sells**")
        st.write(saved.get("what_company_sells", ""))
        st.markdown("**Target Audience**")
        st.write(saved.get("target_audience", ""))
        st.markdown("**Industry & Market**")
        st.write(saved.get("industry_and_market", ""))

    with c2:
        st.markdown("**Online Positioning**")
        st.write(saved.get("online_positioning", ""))
        st.markdown("**Creator / Influencer Marketing Signals**")
        st.write(saved.get("creator_marketing_signals", ""))
        st.markdown("**Creator-Commerce Opportunities**")
        st.write(saved.get("creator_commerce_opportunities", ""))
        st.markdown("**Why Faym Could Benefit This Brand**")
        st.write(saved.get("faym_benefit", ""))

    st.info(f"**Suggested Partnership Angle:** {saved.get('suggested_partnership_angle', '')}")

    v_col, h_col, m_col = st.columns(3)
    with v_col:
        st.markdown("**Verified Facts (Source-Backed)**")
        facts = saved.get("verified_facts", [])
        if facts:
            for item in facts:
                st.markdown(f"- {item}")
        else:
            st.caption("No verified website facts extracted.")

    with h_col:
        st.markdown("**AI Hypotheses (To Validate)**")
        hyps = saved.get("ai_hypotheses", [])
        if hyps:
            for item in hyps:
                st.markdown(f"- {item}")
        else:
            st.caption("None listed.")

    with m_col:
        st.markdown("**Missing / Unverified Information**")
        missing = saved.get("missing_information", [])
        if missing:
            for item in missing:
                st.markdown(f"- {item}")
        else:
            st.caption("None flagged.")
