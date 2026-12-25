"""Module 4: AI Personalized Outreach Generator (Human-in-the-Loop)."""

import streamlit as st

from database.db import (
    add_crm_activity,
    get_all_prospects,
    get_lead_score,
    get_outreach_message,
    get_research_result,
    mark_outreach_sent,
    save_outreach_message,
    update_prospect_status,
)
from prompts.outreach_prompt import OUTREACH_SYSTEM_INSTRUCTION, build_outreach_prompt
from services.gemini_service import (
    GeminiServiceError,
    OutreachOutput,
    generate_structured_json,
)
from utils.helpers import format_prospect_label


def generate_outreach_for_prospect(prospect: dict) -> dict:
    """Call Gemini to generate multi-channel outreach and save as draft in SQLite."""
    research = get_research_result(prospect["id"])
    score = get_lead_score(prospect["id"])
    prompt = build_outreach_prompt(prospect, research, score)

    ai_result = generate_structured_json(
        prompt=prompt,
        schema_model=OutreachOutput,
        system_instruction=OUTREACH_SYSTEM_INSTRUCTION,
        temperature=0.45,
    )

    payload = {
        "cold_email_subject": ai_result.get("cold_email_subject", ""),
        "cold_email_body": ai_result.get("cold_email_body", ""),
        "linkedin_connection_request": ai_result.get("linkedin_connection_request", ""),
        "linkedin_inmail": ai_result.get("linkedin_inmail", ""),
        "follow_up_1": ai_result.get("follow_up_1", ""),
        "follow_up_2": ai_result.get("follow_up_2", ""),
        "final_follow_up": ai_result.get("final_follow_up", ""),
        "personalization_facts": ai_result.get("personalization_facts", []),
        "personalization_explanation": ai_result.get("personalization_explanation", ""),
        "is_approved": False,
        "is_sent": False,
        "sent_at": "",
        "model_used": ai_result.get("_model_used", ""),
    }

    save_outreach_message(prospect["id"], payload)
    if prospect.get("status") in ("New Lead", "Researched", "Qualified"):
        update_prospect_status(
            prospect["id"],
            "Outreach Drafted",
            note="AI personalized outreach sequence drafted (awaiting human approval).",
            activity_type="Outreach Drafted",
        )
    else:
        add_crm_activity(
            prospect["id"],
            "Outreach Regenerated",
            "Regenerated AI outreach drafts.",
        )

    return get_outreach_message(prospect["id"]) or payload


def render_outreach_generator() -> None:
    """Render the Outreach Generator page."""
    st.header("AI Personalized Outreach Generator")
    st.caption(
        "Generate human-sounding cold emails, LinkedIn messages, and follow-ups grounded in verified prospect research. "
        "No messages are sent automatically—human approval is always required."
    )

    prospects = get_all_prospects()
    if not prospects:
        st.info("No prospects found. Import prospects first.")
        return

    labels = {format_prospect_label(p): p for p in prospects}
    selected_label = st.selectbox("Select Prospect", list(labels.keys()))
    prospect = labels[selected_label]

    if not prospect.get("has_research"):
        st.warning(
            "This prospect has not been researched yet. Run **Lead Research** first for stronger personalization."
        )

    saved = get_outreach_message(prospect["id"])

    col_gen, col_regen, col_status = st.columns([1, 1, 2])
    with col_gen:
        gen_clicked = st.button(
            "Generate Outreach",
            type="primary",
            disabled=saved is not None,
            use_container_width=True,
        )
    with col_regen:
        regen_clicked = st.button(
            "Regenerate",
            disabled=saved is None,
            use_container_width=True,
        )
    with col_status:
        if saved:
            state_txt = (
                f"Sent at {saved['sent_at']}"
                if saved.get("is_sent")
                else "Draft saved (not sent)"
            )
            st.info(f"**Outreach Status:** {state_txt}")

    if gen_clicked or regen_clicked:
        with st.spinner(f"Crafting personalized outreach for {prospect['company_name']}..."):
            try:
                generate_outreach_for_prospect(prospect)
                st.success("Personalized outreach sequence generated and saved as draft.")
                st.rerun()
            except GeminiServiceError as exc:
                st.error(str(exc))

    if not saved:
        st.info("Click **Generate Outreach** to create a tailored multi-channel sequence.")
        return

    st.divider()

    # Personalization Rationale
    with st.expander("Why This Outreach Is Personalized (Fact Check)", expanded=True):
        st.write(saved.get("personalization_explanation", ""))
        facts = saved.get("personalization_facts", [])
        if facts:
            st.markdown("**Facts Referenced:**")
            for fact in facts:
                st.markdown(f"- {fact}")

    # Editable & Copyable Tabs
    tab_email, tab_li_conn, tab_li_inmail, tab_followups = st.tabs(
        ["A. Cold Email", "B. LinkedIn Connection", "C. LinkedIn InMail", "D. Follow-up Sequence"]
    )

    with tab_email:
        subj = st.text_input(
            "Subject Line",
            value=saved.get("cold_email_subject", ""),
            key=f"subj_{prospect['id']}",
        )
        body = st.text_area(
            "Email Body (Editable)",
            value=saved.get("cold_email_body", ""),
            height=220,
            key=f"body_{prospect['id']}",
        )
        st.caption("Quick Copy:")
        st.code(f"Subject: {subj}\n\n{body}", language="text")

    with tab_li_conn:
        li_conn = st.text_area(
            "LinkedIn Connection Request (<= 300 chars recommended)",
            value=saved.get("linkedin_connection_request", ""),
            height=110,
            key=f"li_conn_{prospect['id']}",
        )
        st.caption(f"Character count: **{len(li_conn)}** / 300")
        st.code(li_conn, language="text")

    with tab_li_inmail:
        li_inmail = st.text_area(
            "LinkedIn InMail (Editable)",
            value=saved.get("linkedin_inmail", ""),
            height=190,
            key=f"li_inmail_{prospect['id']}",
        )
        st.code(li_inmail, language="text")

    with tab_followups:
        fu1 = st.text_area(
            "Follow-up 1 (Day 3–4)",
            value=saved.get("follow_up_1", ""),
            height=120,
            key=f"fu1_{prospect['id']}",
        )
        fu2 = st.text_area(
            "Follow-up 2 (Day 7–9)",
            value=saved.get("follow_up_2", ""),
            height=120,
            key=f"fu2_{prospect['id']}",
        )
        fu3 = st.text_area(
            "Final Follow-up (Day 14)",
            value=saved.get("final_follow_up", ""),
            height=120,
            key=f"fu3_{prospect['id']}",
        )

    st.divider()
    act_col1, act_col2 = st.columns(2)
    with act_col1:
        if st.button("Save Draft Edits", type="primary", use_container_width=True):
            updated = {
                **saved,
                "cold_email_subject": subj,
                "cold_email_body": body,
                "linkedin_connection_request": li_conn,
                "linkedin_inmail": li_inmail,
                "follow_up_1": fu1,
                "follow_up_2": fu2,
                "final_follow_up": fu3,
            }
            save_outreach_message(prospect["id"], updated)
            add_crm_activity(prospect["id"], "Draft Edited", "Saved manual edits to outreach drafts.")
            st.success("Outreach draft edits saved to SQLite.")
            st.rerun()

    with act_col2:
        if not saved.get("is_sent"):
            if st.button("Approve & Mark Outreach as Sent", use_container_width=True):
                mark_outreach_sent(prospect["id"])
                st.success(
                    f"Outreach for **{prospect['company_name']}** marked as sent and CRM updated."
                )
                st.rerun()
        else:
            st.success("Marked as Sent (Human-Approved).")
