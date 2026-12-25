"""Module 5: Mini CRM and Outbound Acquisition Pipeline."""

from datetime import date
import pandas as pd
import streamlit as st

from config.settings import PIPELINE_STAGES
from database.db import (
    add_crm_activity,
    get_all_prospects,
    get_crm_activities,
    get_lead_score,
    get_outreach_message,
    get_prospect_by_id,
    get_research_result,
    update_prospect_fields,
    update_prospect_status,
)
from utils.helpers import format_prospect_label


def render_crm_pipeline() -> None:
    """Render the Mini CRM & Pipeline page."""
    st.header("CRM Pipeline & Activity Tracker")
    st.caption(
        "Manage prospect stages, log notes, schedule follow-up dates, and review complete lead history."
    )

    prospects = get_all_prospects()
    if not prospects:
        st.info("No prospects in CRM yet. Import prospects first.")
        return

    # Pipeline Stage Summary Strip
    stage_counts = {stage: 0 for stage in PIPELINE_STAGES}
    for p in prospects:
        st_name = p.get("status", "New Lead")
        stage_counts[st_name] = stage_counts.get(st_name, 0) + 1

    cols = st.columns(5)
    highlight_stages = [
        "New Lead",
        "Qualified",
        "Outreach Sent",
        "Replied",
        "Pilot Opportunity",
    ]
    for idx, stage in enumerate(highlight_stages):
        cols[idx].metric(stage, stage_counts.get(stage, 0))

    st.divider()

    # Search & Filter
    f1, f2, f3 = st.columns([2, 1, 1])
    with f1:
        query = st.text_input("Search prospects", placeholder="Company, contact, or industry...")
    with f2:
        stage_filter = st.selectbox("Filter by Stage", ["All"] + PIPELINE_STAGES)
    with f3:
        priority_filter = st.selectbox(
            "Filter by Priority",
            ["All", "High Priority", "Medium Priority", "Low Priority", "Unscored"],
        )

    filtered = prospects
    if query:
        q = query.lower()
        filtered = [
            p
            for p in filtered
            if q in (p.get("company_name") or "").lower()
            or q in (p.get("industry") or "").lower()
            or q in (p.get("contact_name") or "").lower()
        ]
    if stage_filter != "All":
        filtered = [p for p in filtered if p.get("status") == stage_filter]
    if priority_filter != "All":
        if priority_filter == "Unscored":
            filtered = [p for p in filtered if not p.get("qualification_status")]
        else:
            filtered = [
                p for p in filtered if p.get("qualification_status") == priority_filter
            ]

    if not filtered:
        st.warning("No prospects match your current filters.")
        return

    table_df = pd.DataFrame(filtered)[
        [
            "id",
            "company_name",
            "industry",
            "country",
            "status",
            "overall_score",
            "qualification_status",
            "follow_up_date",
            "last_interaction_at",
        ]
    ].rename(
        columns={
            "id": "ID",
            "company_name": "Company",
            "industry": "Industry",
            "country": "Country",
            "status": "Stage",
            "overall_score": "Score",
            "qualification_status": "Priority",
            "follow_up_date": "Follow-up Date",
            "last_interaction_at": "Last Interaction",
        }
    )
    st.dataframe(table_df, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("Prospect Workspace & History")
    labels = {format_prospect_label(p): p["id"] for p in filtered}
    selected_label = st.selectbox("Select Prospect to Manage", list(labels.keys()))
    prospect_id = labels[selected_label]
    prospect = get_prospect_by_id(prospect_id)
    if not prospect:
        return

    left_col, right_col = st.columns([1.2, 1])

    with left_col:
        st.markdown(f"### {prospect['company_name']}")
        with st.form(f"crm_update_{prospect_id}"):
            current_stage_idx = (
                PIPELINE_STAGES.index(prospect["status"])
                if prospect["status"] in PIPELINE_STAGES
                else 0
            )
            new_stage = st.selectbox("Pipeline Stage", PIPELINE_STAGES, index=current_stage_idx)

            existing_fup = prospect.get("follow_up_date") or ""
            default_date = None
            if existing_fup:
                try:
                    default_date = date.fromisoformat(existing_fup[:10])
                except ValueError:
                    default_date = None

            use_fup = st.checkbox("Set Follow-up Date", value=default_date is not None)
            fup_date = st.date_input(
                "Follow-up Date",
                value=default_date or date.today(),
                disabled=not use_fup,
            )

            c_name = st.text_input("Contact Name", value=prospect.get("contact_name", ""))
            c_email = st.text_input("Contact Email", value=prospect.get("contact_email", ""))
            c_li = st.text_input("LinkedIn URL", value=prospect.get("linkedin_url", ""))
            note_input = st.text_area("Log Interaction / Note", placeholder="e.g., Sent LinkedIn InMail, awaiting reply...")

            if st.form_submit_button("Save CRM Update", type="primary"):
                update_prospect_fields(
                    prospect_id,
                    {
                        "contact_name": c_name,
                        "contact_email": c_email,
                        "linkedin_url": c_li,
                        "follow_up_date": fup_date.isoformat() if use_fup else "",
                    },
                )
                if new_stage != prospect["status"]:
                    update_prospect_status(
                        prospect_id,
                        new_stage,
                        note=note_input or f"Stage changed to {new_stage}.",
                        activity_type="Stage Updated",
                    )
                elif note_input.strip():
                    add_crm_activity(prospect_id, "Note Added", note_input.strip())
                st.success("CRM record updated.")
                st.rerun()

    with right_col:
        research = get_research_result(prospect_id)
        score = get_lead_score(prospect_id)
        outreach = get_outreach_message(prospect_id)

        st.markdown("**Snapshot**")
        st.write(f"- **Website:** {prospect.get('website_url') or 'N/A'}")
        st.write(f"- **Score:** {score['overall_score']:.1f}/100 ({score['qualification_status']})" if score else "- **Score:** Not scored")
        st.write(f"- **Research:** {'Saved' if research else 'Not run'}")
        st.write(
            f"- **Outreach:** {'Sent' if outreach and outreach.get('is_sent') else ('Drafted' if outreach else 'Not generated')}"
        )

        st.markdown("**Activity Timeline**")
        activities = get_crm_activities(prospect_id=prospect_id, limit=25)
        if not activities:
            st.caption("No CRM activities recorded yet.")
        else:
            for act in activities:
                transition = (
                    f" ({act['old_status']} → {act['new_status']})"
                    if act.get("old_status") and act.get("new_status") and act["old_status"] != act["new_status"]
                    else ""
                )
                st.markdown(
                    f"- **{act['activity_type']}**{transition} · _{act['created_at']}_"
                    + (f"\n  {act['note']}" if act.get("note") else "")
                )
