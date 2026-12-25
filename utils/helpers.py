"""Shared UI, validation, and scoring calculation helpers."""

from typing import Any, Dict, Tuple

import pandas as pd

from config.settings import QUALIFICATION_THRESHOLDS

REQUIRED_CSV_COLUMNS = ["Company Name", "Website URL", "Industry", "Country"]
OPTIONAL_CSV_COLUMNS = [
    "Contact Name",
    "Contact Email",
    "LinkedIn URL",
    "Additional Notes",
]

COLUMN_ALIASES = {
    "company": "Company Name",
    "company_name": "Company Name",
    "brand": "Company Name",
    "brand name": "Company Name",
    "website": "Website URL",
    "website_url": "Website URL",
    "url": "Website URL",
    "industry": "Industry",
    "country": "Country",
    "market": "Country",
    "contact name": "Contact Name",
    "contact_name": "Contact Name",
    "contact email": "Contact Email",
    "contact_email": "Contact Email",
    "email": "Contact Email",
    "linkedin": "LinkedIn URL",
    "linkedin url": "LinkedIn URL",
    "linkedin_url": "LinkedIn URL",
    "notes": "Additional Notes",
    "additional notes": "Additional Notes",
    "additional_notes": "Additional Notes",
}


def standardize_prospect_dataframe(df: pd.DataFrame) -> Tuple[pd.DataFrame, list[str]]:
    """
    Normalize CSV column headers and validate required columns.
    Returns (cleaned_df, list_of_errors).
    """
    errors: list[str] = []
    if df is None or df.empty:
        return pd.DataFrame(), ["Uploaded CSV file is empty."]

    renamed = {}
    for col in df.columns:
        key = str(col).strip().lower()
        if key in COLUMN_ALIASES:
            renamed[col] = COLUMN_ALIASES[key]
        else:
            renamed[col] = str(col).strip()

    df = df.rename(columns=renamed)
    missing = [col for col in REQUIRED_CSV_COLUMNS if col not in df.columns]
    if missing:
        errors.append(f"Missing required column(s): {', '.join(missing)}")
        return df, errors

    for col in REQUIRED_CSV_COLUMNS + OPTIONAL_CSV_COLUMNS:
        if col not in df.columns:
            df[col] = ""
        df[col] = df[col].fillna("").astype(str).str.strip()

    # Drop completely blank company rows
    df = df[df["Company Name"] != ""].copy()
    if df.empty:
        errors.append("No valid rows found with a non-empty 'Company Name'.")
    return df, errors


def compute_weighted_score(
    criterion_scores: Dict[str, float],
    weights: Dict[str, float],
) -> float:
    """Calculate transparent 0-100 weighted score from criterion scores and weights."""
    total_weight = sum(float(w) for w in weights.values())
    if total_weight <= 0:
        return 0.0
    weighted_sum = sum(
        float(criterion_scores.get(k, 0.0)) * float(w)
        for k, w in weights.items()
    )
    return round(weighted_sum / total_weight, 1)


def get_qualification_status(overall_score: float) -> str:
    """Map numeric score (0-100) to qualification priority tier."""
    if overall_score >= QUALIFICATION_THRESHOLDS["high"]:
        return "High Priority"
    if overall_score >= QUALIFICATION_THRESHOLDS["medium"]:
        return "Medium Priority"
    return "Low Priority"


def status_badge_color(status: str) -> str:
    """Return a hex color for pipeline status badges."""
    palette = {
        "New Lead": "#64748B",
        "Researched": "#0EA5E9",
        "Qualified": "#6366F1",
        "Outreach Drafted": "#8B5CF6",
        "Outreach Sent": "#F59E0B",
        "Replied": "#10B981",
        "Meeting Scheduled": "#059669",
        "Pilot Opportunity": "#16A34A",
        "Not Interested": "#EF4444",
    }
    return palette.get(status, "#64748B")


def format_prospect_label(prospect: Dict[str, Any]) -> str:
    """Create a readable dropdown label for a prospect."""
    score = prospect.get("overall_score")
    score_str = f" | {score:.0f}/100" if score is not None else ""
    return f"{prospect['company_name']} ({prospect.get('country') or 'Global'} · {prospect.get('status', 'New Lead')}{score_str})"
