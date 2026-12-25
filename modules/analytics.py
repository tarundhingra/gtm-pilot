"""Module 6: GTM Performance Analytics Dashboard."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from config.settings import PIPELINE_STAGES
from database.db import get_all_prospects, get_crm_activities


def _safe_rate(numerator: int, denominator: int) -> str:
    """Format a conversion rate percentage safely without dividing by zero."""
    if denominator <= 0:
        return "N/A"
    return f"{(numerator / denominator) * 100:.1f}%"


def compute_gtm_metrics(prospects: list[dict]) -> dict:
    """Compute strictly factual GTM metrics from persisted database records."""
    total = len(prospects)
    researched = sum(1 for p in prospects if p.get("has_research"))
    qualified = sum(
        1
        for p in prospects
        if p.get("qualification_status") in ("High Priority", "Medium Priority")
        or p.get("status")
        in (
            "Qualified",
            "Outreach Drafted",
            "Outreach Sent",
            "Replied",
            "Meeting Scheduled",
            "Pilot Opportunity",
        )
    )
    outreach_generated = sum(1 for p in prospects if p.get("has_outreach"))

    sent_statuses = {"Outreach Sent", "Replied", "Meeting Scheduled", "Pilot Opportunity"}
    outreach_sent = sum(
        1 for p in prospects if p.get("outreach_sent") or p.get("status") in sent_statuses
    )

    replied_statuses = {"Replied", "Meeting Scheduled", "Pilot Opportunity"}
    replies = sum(1 for p in prospects if p.get("status") in replied_statuses)

    meeting_statuses = {"Meeting Scheduled", "Pilot Opportunity"}
    meetings = sum(1 for p in prospects if p.get("status") in meeting_statuses)

    pilots = sum(1 for p in prospects if p.get("status") == "Pilot Opportunity")

    return {
        "total": total,
        "researched": researched,
        "qualified": qualified,
        "outreach_generated": outreach_generated,
        "outreach_sent": outreach_sent,
        "replies": replies,
        "meetings": meetings,
        "pilots": pilots,
    }


def render_analytics_dashboard() -> None:
    """Render the GTM Analytics Dashboard page."""
    st.header("GTM Performance Dashboard")
    st.caption(
        "Real-time outbound funnel metrics and conversion rates. "
        "Generated drafts are never counted as sent; replies, meetings, and pilots reflect recorded CRM updates only."
    )

    prospects = get_all_prospects()
    if not prospects:
        st.info("No prospects imported yet. Import prospects to populate GTM analytics.")
        return

    metrics = compute_gtm_metrics(prospects)

    # Top KPI Row
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Prospects", metrics["total"])
    k2.metric("Researched Leads", metrics["researched"], delta=f"Rate: {_safe_rate(metrics['researched'], metrics['total'])}")
    k3.metric("Qualified Leads", metrics["qualified"], delta=f"Qual Rate: {_safe_rate(metrics['qualified'], metrics['researched'])}")
    k4.metric("Outreach Drafted", metrics["outreach_generated"])

    k5, k6, k7, k8 = st.columns(4)
    k5.metric("Outreach Sent (Approved)", metrics["outreach_sent"])
    k6.metric("Replies Recorded", metrics["replies"], delta=f"Reply Rate: {_safe_rate(metrics['replies'], metrics['outreach_sent'])}")
    k7.metric("Meetings Scheduled", metrics["meetings"], delta=f"Meeting Rate: {_safe_rate(metrics['meetings'], metrics['replies'])}")
    k8.metric("Pilot Opportunities", metrics["pilots"], delta=f"Pilot Rate: {_safe_rate(metrics['pilots'], metrics['meetings'])}")

    st.divider()

    df = pd.DataFrame(prospects)

    # Funnel + Status Distribution
    c_left, c_right = st.columns(2)

    with c_left:
        st.subheader("Outbound Acquisition Funnel")
        funnel_stages = [
            "Total Prospects",
            "Researched",
            "Qualified",
            "Outreach Drafted",
            "Outreach Sent",
            "Replied",
            "Meeting Scheduled",
            "Pilot Opportunity",
        ]
        funnel_values = [
            metrics["total"],
            metrics["researched"],
            metrics["qualified"],
            metrics["outreach_generated"],
            metrics["outreach_sent"],
            metrics["replies"],
            metrics["meetings"],
            metrics["pilots"],
        ]
        fig_funnel = go.Figure(
            go.Funnel(
                y=funnel_stages,
                x=funnel_values,
                textinfo="value+percent initial",
            )
        )
        fig_funnel.update_layout(margin=dict(l=10, r=10, t=20, b=10), height=360)
        st.plotly_chart(fig_funnel, use_container_width=True)

    with c_right:
        st.subheader("Prospect Status Distribution")
        status_counts = (
            df["status"]
            .value_counts()
            .reindex(PIPELINE_STAGES, fill_value=0)
            .reset_index()
        )
        status_counts.columns = ["Stage", "Count"]
        status_counts = status_counts[status_counts["Count"] > 0]
        fig_status = px.bar(
            status_counts,
            x="Stage",
            y="Count",
            color="Stage",
            text="Count",
        )
        fig_status.update_layout(showlegend=False, margin=dict(l=10, r=10, t=20, b=10), height=360)
        st.plotly_chart(fig_status, use_container_width=True)

    # Qualification + Country/Industry Distribution
    c2_left, c2_right = st.columns(2)

    with c2_left:
        st.subheader("Lead Qualification Breakdown")
        qual_series = df["qualification_status"].fillna("Unscored").replace("", "Unscored")
        qual_df = qual_series.value_counts().reset_index()
        qual_df.columns = ["Priority", "Count"]
        fig_qual = px.pie(qual_df, names="Priority", values="Count", hole=0.45)
        fig_qual.update_layout(margin=dict(l=10, r=10, t=20, b=10), height=320)
        st.plotly_chart(fig_qual, use_container_width=True)

    with c2_right:
        st.subheader("Country Distribution")
        country_series = df["country"].fillna("Unspecified").replace("", "Unspecified")
        country_df = country_series.value_counts().head(10).reset_index()
        country_df.columns = ["Country", "Count"]
        fig_country = px.bar(country_df, x="Count", y="Country", orientation="h", text="Count")
        fig_country.update_layout(margin=dict(l=10, r=10, t=20, b=10), height=320)
        st.plotly_chart(fig_country, use_container_width=True)

    # Industry + Activity Trends
    c3_left, c3_right = st.columns(2)

    with c3_left:
        st.subheader("Industry Distribution")
        ind_series = df["industry"].fillna("Unspecified").replace("", "Unspecified")
        ind_df = ind_series.value_counts().head(10).reset_index()
        ind_df.columns = ["Industry", "Count"]
        fig_ind = px.bar(ind_df, x="Count", y="Industry", orientation="h", text="Count")
        fig_ind.update_layout(margin=dict(l=10, r=10, t=20, b=10), height=320)
        st.plotly_chart(fig_ind, use_container_width=True)

    with c3_right:
        st.subheader("CRM & Outreach Activity Trend")
        activities = get_crm_activities(limit=500)
        if activities:
            act_df = pd.DataFrame(activities)
            act_df["date"] = act_df["created_at"].str.slice(0, 10)
            trend_df = (
                act_df.groupby(["date", "activity_type"])
                .size()
                .reset_index(name="Actions")
            )
            fig_trend = px.bar(
                trend_df,
                x="date",
                y="Actions",
                color="activity_type",
                barmode="stack",
            )
            fig_trend.update_layout(margin=dict(l=10, r=10, t=20, b=10), height=320)
            st.plotly_chart(fig_trend, use_container_width=True)
        else:
            st.info("No CRM activities logged yet.")
