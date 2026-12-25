"""Overview page & Interactive Pipeline Runner for GTM Pilot."""

from pathlib import Path
import pandas as pd
import streamlit as st

from config.settings import (
    DEFAULT_SCORING_WEIGHTS,
    INDIA_BRANDS_CSV_PATH,
    get_gemini_api_key,
    get_gemini_model,
)
from database.db import get_all_prospects
from modules.analytics import compute_gtm_metrics
from modules.lead_scoring import run_lead_scoring
from modules.outreach import generate_outreach_for_prospect
from modules.prospect_import import import_dataframe_to_db
from modules.research import run_company_research
from services.gemini_service import GeminiServiceError
from utils.helpers import format_prospect_label, standardize_prospect_dataframe


def render_overview() -> None:
    """Render the Overview landing dashboard with Indian Brands CSV or Custom CSV test options."""
    st.title("GTM Pilot")
    st.markdown("##### AI-Powered Outbound Sales & Personalization Engine for Creator Commerce")

    api_ok = bool(get_gemini_api_key())
    model_name = get_gemini_model()

    if api_ok:
        st.success(f"Gemini AI connected · Active model: `{model_name}`")
    else:
        st.warning(
            "Gemini API key not configured yet. Add `GEMINI_API_KEY` in `.env` or configure it on the **Settings** page to run AI research, scoring, and outreach."
        )

    prospects = get_all_prospects()
    metrics = compute_gtm_metrics(prospects)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Prospects", metrics["total"])
    c2.metric("Researched Leads", metrics["researched"])
    c3.metric("Qualified Leads", metrics["qualified"])
    c4.metric("Pilot Opportunities", metrics["pilots"])

    st.divider()

    # Interactive Pipeline Runner: Real Indian Brands CSV or User's Own CSV
    with st.expander("Run Interactive Test (Indian Brands CSV or Your Own CSV)", expanded=True):
        st.caption(
            "Load the 15 real Indian brands CSV or upload your own CSV, then run the full AI pipeline end-to-end on any company."
        )
        source_mode = st.radio(
            "1. Choose Data Source",
            [
                "Use Real Indian Brands CSV (15 Brands)",
                "Upload Your Own CSV",
            ],
            horizontal=True,
            key="overview_source_mode",
        )

        if source_mode.startswith("Use Real Indian"):
            if st.button("Load 15 Real Indian Brands", type="secondary"):
                csv_path = Path(INDIA_BRANDS_CSV_PATH)
                df_raw = pd.read_csv(csv_path)
                cleaned_df, errors = standardize_prospect_dataframe(df_raw)
                if errors:
                    st.error("; ".join(errors))
                else:
                    summary = import_dataframe_to_db(cleaned_df, is_sample=True)
                    st.success(
                        f"Loaded **{summary['inserted']}** Indian brands "
                        f"(skipped **{summary['duplicates']}** duplicates)."
                    )
                    st.rerun()
        else:
            custom_csv = st.file_uploader(
                "Upload your CSV (`Company Name`, `Website URL`, `Industry`, `Country`)",
                type=["csv"],
                key="overview_custom_csv",
            )
            if custom_csv is not None:
                try:
                    raw_df = pd.read_csv(custom_csv)
                    cleaned_df, errors = standardize_prospect_dataframe(raw_df)
                    if errors:
                        for err in errors:
                            st.error(err)
                    else:
                        st.success(f"Validated {len(cleaned_df)} rows from `{custom_csv.name}`.")
                        if st.button("Import Uploaded CSV into Database", type="secondary"):
                            summary = import_dataframe_to_db(cleaned_df, is_sample=False)
                            st.success(
                                f"Imported **{summary['inserted']}** prospects "
                                f"(skipped **{summary['duplicates']}** duplicates)."
                            )
                            st.rerun()
                except Exception as exc:
                    st.error(f"Could not parse CSV: {exc}")

        prospects = get_all_prospects()
        if prospects:
            labels = {format_prospect_label(p): p for p in prospects}
            p_col1, p_col2 = st.columns([2, 1])
            with p_col1:
                selected_label = st.selectbox(
                    "2. Select a Brand to Run Full AI Pipeline",
                    list(labels.keys()),
                    key="overview_demo_prospect",
                )
                selected_prospect = labels[selected_label]
            with p_col2:
                st.markdown("<br>", unsafe_allow_html=True)
                run_demo_btn = st.button(
                    "Run Full AI Pipeline (Research → Score → Outreach)",
                    type="primary",
                    disabled=not api_ok,
                    use_container_width=True,
                )

            if not api_ok:
                st.caption("Configure your Gemini API key in **Settings** to enable Step 2.")

            if run_demo_btn:
                with st.status(
                    f"Running full GTM pipeline for {selected_prospect['company_name']}...",
                    expanded=True,
                ) as status:
                    try:
                        st.write("1/3 Fetching public website & running AI research...")
                        research_res = run_company_research(selected_prospect, fetch_website=True)

                        st.write("2/3 Evaluating 5-criterion lead score...")
                        score_res = run_lead_scoring(selected_prospect, DEFAULT_SCORING_WEIGHTS)

                        st.write("3/3 Generating personalized cold email, LinkedIn & follow-ups...")
                        outreach_res = generate_outreach_for_prospect(selected_prospect)

                        status.update(
                            label=f"Pipeline complete for {selected_prospect['company_name']}!",
                            state="complete",
                        )

                        st.success(
                            f"**{selected_prospect['company_name']}** scored **{score_res['overall_score']:.1f}/100** "
                            f"({score_res['qualification_status']}). Website fetch: `{research_res.get('website_fetch_status')}`."
                        )
                        st.markdown(f"**Partnership Angle:** {research_res.get('suggested_partnership_angle', '')}")
                        st.code(
                            f"Subject: {outreach_res.get('cold_email_subject', '')}\n\n{outreach_res.get('cold_email_body', '')}",
                            language="text",
                        )
                    except GeminiServiceError as exc:
                        status.update(label="Pipeline paused due to Gemini error", state="error")
                        st.error(str(exc))

    st.divider()
    st.subheader("End-to-End Outbound GTM Workflow")
    st.markdown(
        """
1. **Import Prospects** — Upload your own CSV or load the 15 real Indian brands CSV.
2. **AI Lead Research** — Extract public website context and generate structured creator-commerce intelligence.
3. **AI Lead Scoring** — Rank leads 0–100 across 5 transparent criteria with adjustable weights.
4. **Outreach Generator** — Draft tailored cold emails, LinkedIn connection notes, InMails, and 3-step follow-ups (human approval required).
5. **CRM Pipeline** — Track stages, log notes, set follow-up dates, and inspect lead history in SQLite.
6. **Analytics** — Monitor funnel conversion rates, priority tiers, and market coverage.
        """
    )

    if prospects:
        st.divider()
        st.subheader("Top Prioritized Prospects")
        df = pd.DataFrame(prospects)
        top_df = df[
            ["company_name", "industry", "country", "overall_score", "qualification_status", "status"]
        ].head(10).rename(
            columns={
                "company_name": "Company",
                "industry": "Industry",
                "country": "Country",
                "overall_score": "Score",
                "qualification_status": "Priority",
                "status": "Stage",
            }
        )
        st.dataframe(top_df, use_container_width=True, hide_index=True)
