"""Core unit and integration tests for GTM Pilot."""

import os
import sys
from pathlib import Path

import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import DEFAULT_SCORING_WEIGHTS, INDIA_BRANDS_CSV_PATH  # noqa: E402
from database.db import (  # noqa: E402
    create_prospect,
    find_duplicate_prospect,
    get_all_prospects,
    get_crm_activities,
    get_lead_score,
    get_outreach_message,
    get_research_result,
    init_db,
    mark_outreach_sent,
    save_lead_score,
    save_outreach_message,
    save_research_result,
    update_prospect_status,
)
from modules.analytics import compute_gtm_metrics  # noqa: E402
from services.gemini_service import GeminiServiceError, generate_structured_json, ResearchOutput  # noqa: E402
from services.website_service import fetch_website_content  # noqa: E402
from utils.helpers import (  # noqa: E402
    compute_weighted_score,
    get_qualification_status,
    standardize_prospect_dataframe,
)


@pytest.fixture
def temp_db(tmp_path):
    """Create an isolated temporary SQLite database for each test."""
    db_file = str(tmp_path / "test_gtm_pilot.db")
    init_db(db_path=db_file)
    return db_file


def test_india_brands_csv_is_valid_and_unique(temp_db):
    """Verify the original Indian brands CSV loads with zero duplicate domains."""
    df = pd.read_csv(INDIA_BRANDS_CSV_PATH)
    cleaned, errors = standardize_prospect_dataframe(df)
    assert errors == []
    assert len(cleaned) == 15

    inserted = 0
    for _, row in cleaned.iterrows():
        pid = create_prospect(
            {
                "company_name": row["Company Name"],
                "website_url": row["Website URL"],
                "industry": row["Industry"],
                "country": row["Country"],
                "additional_notes": row["Additional Notes"],
            },
            is_sample=True,
            db_path=temp_db,
        )
        if pid:
            inserted += 1
    assert inserted == 15


def test_csv_validation_catches_missing_columns():
    """Verify missing required columns are reported cleanly."""
    bad_df = pd.DataFrame({"Company Name": ["Acme"], "Country": ["UK"]})
    _, errors = standardize_prospect_dataframe(bad_df)
    assert len(errors) == 1
    assert "Website URL" in errors[0]


def test_duplicate_detection_and_db_lifecycle(temp_db):
    """Test full prospect lifecycle in SQLite without duplicates or fabricated metrics."""
    p1 = create_prospect(
        {
            "company_name": "Velour Botanics (Demo)",
            "website_url": "https://velour-botanics.example",
            "industry": "Beauty & Skincare",
            "country": "United Kingdom",
        },
        db_path=temp_db,
    )
    assert p1 is not None

    # Duplicate by name or domain should be blocked
    dup_by_name = create_prospect(
        {"company_name": "  velour botanics (demo)  ", "website_url": "https://other.example"},
        db_path=temp_db,
    )
    assert dup_by_name is None
    assert find_duplicate_prospect("Different", "www.velour-botanics.example", db_path=temp_db) is not None

    # Save research
    save_research_result(
        p1,
        {
            "source_url": "https://velour-botanics.example",
            "website_fetch_status": "unavailable",
            "company_overview": "Clean skincare D2C brand.",
            "verified_facts": ["Industry: Beauty & Skincare"],
            "ai_hypotheses": ["Could scale creator storefronts"],
            "missing_information": ["Website unreachable"],
        },
        db_path=temp_db,
    )
    update_prospect_status(p1, "Researched", db_path=temp_db)
    assert get_research_result(p1, db_path=temp_db)["company_overview"] == "Clean skincare D2C brand."

    # Save score
    save_lead_score(
        p1,
        {
            "overall_score": 82.5,
            "qualification_status": "High Priority",
            "industry_fit_score": 90,
            "creator_commerce_score": 85,
            "target_market_score": 80,
            "online_presence_score": 75,
            "partnership_opportunity_score": 80,
            "weights": DEFAULT_SCORING_WEIGHTS,
            "insufficient_evidence": True,
            "evidence_note": "Website unreachable.",
            "recommended_next_action": "Send personalized cold email.",
        },
        db_path=temp_db,
    )
    update_prospect_status(p1, "Qualified", db_path=temp_db)
    assert get_lead_score(p1, db_path=temp_db)["qualification_status"] == "High Priority"

    # Save outreach draft — must NOT count as sent!
    save_outreach_message(
        p1,
        {
            "cold_email_subject": "Creator commerce for Velour Botanics",
            "cold_email_body": "Hi Clara...",
            "personalization_facts": ["Clean skincare D2C"],
        },
        db_path=temp_db,
    )
    update_prospect_status(p1, "Outreach Drafted", db_path=temp_db)

    prospects_before_send = get_all_prospects(db_path=temp_db)
    metrics_before = compute_gtm_metrics(prospects_before_send)
    assert metrics_before["outreach_generated"] == 1
    assert metrics_before["outreach_sent"] == 0
    assert metrics_before["replies"] == 0

    # Explicitly mark as sent
    mark_outreach_sent(p1, db_path=temp_db)
    assert get_outreach_message(p1, db_path=temp_db)["is_sent"] == 1
    metrics_after = compute_gtm_metrics(get_all_prospects(db_path=temp_db))
    assert metrics_after["outreach_sent"] == 1

    activities = get_crm_activities(prospect_id=p1, db_path=temp_db)
    assert len(activities) >= 4


def test_weighted_scoring_math():
    """Verify transparent weighted score calculation and tier mapping."""
    scores = {
        "industry_fit": 80,
        "creator_commerce_potential": 90,
        "target_market_fit": 70,
        "online_brand_presence": 60,
        "partnership_opportunity": 80,
    }
    overall = compute_weighted_score(scores, DEFAULT_SCORING_WEIGHTS)
    # (80*25 + 90*25 + 70*20 + 60*15 + 80*15) / 100 = (2000+2250+1400+900+1200)/100 = 77.5
    assert overall == 77.5
    assert get_qualification_status(overall) == "High Priority"
    assert get_qualification_status(60.0) == "Medium Priority"
    assert get_qualification_status(40.0) == "Low Priority"


def test_website_service_handles_missing_and_invalid_urls():
    """Verify website fetcher handles empty and malformed URLs gracefully."""
    res_empty = fetch_website_content("")
    assert res_empty["status"] == "not_provided"

    res_bad = fetch_website_content("not-a-valid-url")
    assert res_bad["status"] == "invalid_url"


def test_gemini_service_raises_clean_error_without_key(monkeypatch):
    """Verify missing API key raises GeminiServiceError with clear guidance."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr("services.gemini_service.get_gemini_api_key", lambda: "")
    with pytest.raises(GeminiServiceError, match="GEMINI_API_KEY"):
        generate_structured_json("Test prompt", ResearchOutput)
