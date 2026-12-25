"""Module 3: AI Lead Scoring with Adjustable Transparent Weights."""

import pandas as pd
import streamlit as st

from config.settings import CRITERION_LABELS, DEFAULT_SCORING_WEIGHTS
from database.db import (
    add_crm_activity,
    get_all_lead_scores,
    get_all_prospects,
    get_lead_score,
    get_research_result,
    save_lead_score,
    update_prospect_status,
)
from prompts.scoring_prompt import SCORING_SYSTEM_INSTRUCTION, build_scoring_prompt
from services.gemini_service import (
    GeminiServiceError,
    ScoringOutput,
    generate_structured_json,
)
from utils.helpers import (
    compute_weighted_score,
    format_prospect_label,
    get_qualification_status,
)


def run_lead_scoring(prospect: dict, weights: dict) -> dict:
    """Evaluate a prospect using Gemini and calculate transparent weighted score."""
    research = get_research_result(prospect["id"])
    prompt = build_scoring_prompt(prospect, research)

    ai_result = generate_structured_json(
        prompt=prompt,
        schema_model=ScoringOutput,
        system_instruction=SCORING_SYSTEM_INSTRUCTION,
        temperature=0.2,
    )

    criterion_scores = {
        "industry_fit": float(ai_result["industry_fit"]["score"]),
        "creator_commerce_potential": float(ai_result["creator_commerce_potential"]["score"]),
        "target_market_fit": float(ai_result["target_market_fit"]["score"]),
        "online_brand_presence": float(ai_result["online_brand_presence"]["score"]),
        "partnership_opportunity": float(ai_result["partnership_opportunity"]["score"]),
    }

    overall = compute_weighted_score(criterion_scores, weights)
    qual_status = get_qualification_status(overall)

    score_payload = {
        "overall_score": overall,
        "qualification_status": qual_status,
        "industry_fit_score": criterion_scores["industry_fit"],
        "industry_fit_reason": ai_result["industry_fit"]["reason"],
        "creator_commerce_score": criterion_scores["creator_commerce_potential"],
        "creator_commerce_reason": ai_result["creator_commerce_potential"]["reason"],
        "target_market_score": criterion_scores["target_market_fit"],
        "target_market_reason": ai_result["target_market_fit"]["reason"],
        "online_presence_score": criterion_scores["online_brand_presence"],
        "online_presence_reason": ai_result["online_brand_presence"]["reason"],
        "partnership_opportunity_score": criterion_scores["partnership_opportunity"],
        "partnership_opportunity_reason": ai_result["partnership_opportunity"]["reason"],
        "weights": weights,
        "insufficient_evidence": ai_result.get("insufficient_evidence", False),
        "evidence_note": ai_result.get("evidence_note", ""),
        "recommended_next_action": ai_result.get("recommended_next_action", ""),
        "model_used": ai_result.get("_model_used", ""),
    }

    save_lead_score(prospect["id"], score_payload)

    if overall >= 50 and prospect.get("status") in ("New Lead", "Researched"):
        update_prospect_status(
            prospect["id"],
            "Qualified",
            note=f"Scored {overall}/100 ({qual_status}).",
            activity_type="Lead Scored",
        )
    else:
        add_crm_activity(
            prospect["id"],
            "Lead Scored",
            f"Scored {overall}/100 ({qual_status}).",
        )

    return get_lead_score(prospect["id"]) or score_payload


def recalculate_all_scores(weights: dict) -> int:
    """Recalculate overall weighted scores for all already-scored prospects without calling Gemini."""
    existing_scores = get_all_lead_scores()
    updated_count = 0
    for row in existing_scores:
        criterion_scores = {
            "industry_fit": float(row["industry_fit_score"]),
            "creator_commerce_potential": float(row["creator_commerce_score"]),
            "target_market_fit": float(row["target_market_score"]),
            "online_brand_presence": float(row["online_presence_score"]),
            "partnership_opportunity": float(row["partnership_opportunity_score"]),
        }
        new_overall = compute_weighted_score(criterion_scores, weights)
        new_qual = get_qualification_status(new_overall)
        row["overall_score"] = new_overall
        row["qualification_status"] = new_qual
        row["weights"] = weights
        save_lead_score(row["prospect_id"], row)
        updated_count += 1
    return updated_count


def render_lead_scoring() -> None:
    """Render the Lead Scoring page."""
    st.header("AI Lead Scoring & Qualification")
    st.caption(
        "Score prospects 0–100 using transparent, adjustable GTM weights. Missing data is flagged rather than unfairly penalized."
    )

    with st.expander("Adjust Scoring Weights", expanded=False):
        w_cols = st.columns(5)
        weights = {}
        for idx, (key, default_val) in enumerate(DEFAULT_SCORING_WEIGHTS.items()):
            with w_cols[idx]:
                weights[key] = st.number_input(
                    CRITERION_LABELS[key],
                    min_value=0,
                    max_value=100,
                    value=int(st.session_state.get(f"weight_{key}", default_val)),
                    step=5,
                    key=f"weight_{key}",
                )
        total_w = sum(weights.values())
        st.caption(f"Total weight: **{total_w}** (normalized automatically to a 0–100 scale).")
        if st.button("Recalculate Existing Scores with Current Weights"):
            if total_w <= 0:
                st.error("At least one weight must be greater than 0.")
            else:
                count = recalculate_all_scores(weights)
                st.success(f"Recalculated scores for **{count}** prospects.")
                st.rerun()
    if "weights" not in locals():
        weights = DEFAULT_SCORING_WEIGHTS.copy()

    prospects = get_all_prospects()
    if not prospects:
        st.info("No prospects found. Import prospects first.")
        return

    labels = {format_prospect_label(p): p for p in prospects}
    selected_label = st.selectbox("Select Prospect to Score", list(labels.keys()))
    prospect = labels[selected_label]

    col_btn, col_info = st.columns([1, 2])
    with col_btn:
        if st.button("Score Lead with AI", type="primary", use_container_width=True):
            if sum(weights.values()) <= 0:
                st.error("Scoring weights must sum to more than 0.")
            else:
                with st.spinner(f"Scoring {prospect['company_name']}..."):
                    try:
                        run_lead_scoring(prospect, weights)
                        st.success(f"Lead score saved for **{prospect['company_name']}**.")
                        st.rerun()
                    except GeminiServiceError as exc:
                        st.error(str(exc))
    with col_info:
        if not prospect.get("has_research"):
            st.warning(
                "Tip: Run **Lead Research** first for higher-confidence scoring."
            )

    saved_score = get_lead_score(prospect["id"])
    if saved_score:
        st.divider()
        m1, m2, m3 = st.columns(3)
        m1.metric("Overall Lead Score", f"{saved_score['overall_score']:.1f} / 100")
        m2.metric("Qualification Tier", saved_score["qualification_status"])
        m3.metric(
            "Evidence Status",
            "Insufficient Evidence" if saved_score["insufficient_evidence"] else "Sufficient",
        )

        if saved_score["insufficient_evidence"] and saved_score.get("evidence_note"):
            st.warning(f"**Evidence Note:** {saved_score['evidence_note']}")

        st.info(f"**Recommended Next Action:** {saved_score.get('recommended_next_action', '')}")

        breakdown_rows = [
            {
                "Criterion": "Industry Fit",
                "Weight": saved_score["weights"].get("industry_fit", weights["industry_fit"]),
                "Score (0-100)": saved_score["industry_fit_score"],
                "Explanation": saved_score["industry_fit_reason"],
            },
            {
                "Criterion": "Creator-Commerce Potential",
                "Weight": saved_score["weights"].get(
                    "creator_commerce_potential", weights["creator_commerce_potential"]
                ),
                "Score (0-100)": saved_score["creator_commerce_score"],
                "Explanation": saved_score["creator_commerce_reason"],
            },
            {
                "Criterion": "Target Market Fit",
                "Weight": saved_score["weights"].get(
                    "target_market_fit", weights["target_market_fit"]
                ),
                "Score (0-100)": saved_score["target_market_score"],
                "Explanation": saved_score["target_market_reason"],
            },
            {
                "Criterion": "Online Brand Presence",
                "Weight": saved_score["weights"].get(
                    "online_brand_presence", weights["online_brand_presence"]
                ),
                "Score (0-100)": saved_score["online_presence_score"],
                "Explanation": saved_score["online_presence_reason"],
            },
            {
                "Criterion": "Partnership Opportunity",
                "Weight": saved_score["weights"].get(
                    "partnership_opportunity", weights["partnership_opportunity"]
                ),
                "Score (0-100)": saved_score["partnership_opportunity_score"],
                "Explanation": saved_score["partnership_opportunity_reason"],
            },
        ]
        st.dataframe(pd.DataFrame(breakdown_rows), use_container_width=True, hide_index=True)

    all_scores = get_all_lead_scores()
    if all_scores:
        st.divider()
        st.subheader("Lead Prioritization Leaderboard")
        lb_df = pd.DataFrame(all_scores)[
            ["company_name", "industry", "country", "overall_score", "qualification_status", "status"]
        ].rename(
            columns={
                "company_name": "Company",
                "industry": "Industry",
                "country": "Country",
                "overall_score": "Score",
                "qualification_status": "Priority",
                "status": "Pipeline Stage",
            }
        )
        st.dataframe(lb_df, use_container_width=True, hide_index=True)
