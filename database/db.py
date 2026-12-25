"""SQLite database connection, initialization, and CRUD helpers."""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from config.settings import DB_PATH, PIPELINE_STAGES

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def normalize_company_name(name: str) -> str:
    """Normalize company name for duplicate detection."""
    return " ".join((name or "").strip().lower().split())


def normalize_domain(url: str) -> str:
    """Extract normalized root domain from a URL for duplicate detection."""
    raw = (url or "").strip().lower()
    if not raw:
        return ""
    if not raw.startswith(("http://", "https://")):
        raw = f"https://{raw}"
    try:
        parsed = urlparse(raw)
        host = parsed.netloc or ""
        if host.startswith("www."):
            host = host[4:]
        return host.split(":")[0]
    except Exception:
        return ""


def get_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    """Return a SQLite connection with row_factory and foreign keys enabled."""
    target_path = db_path or DB_PATH
    conn = sqlite3.connect(target_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Optional[str] = None) -> None:
    """Initialize SQLite database tables from schema.sql."""
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with get_connection(db_path) as conn:
        conn.executescript(schema_sql)
        conn.commit()


def find_duplicate_prospect(
    company_name: str,
    website_url: str = "",
    db_path: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Return existing prospect if company name or domain matches."""
    norm_name = normalize_company_name(company_name)
    norm_domain = normalize_domain(website_url)

    with get_connection(db_path) as conn:
        if norm_name:
            row = conn.execute(
                "SELECT * FROM prospects WHERE normalized_name = ? LIMIT 1",
                (norm_name,),
            ).fetchone()
            if row:
                return dict(row)

        if norm_domain:
            row = conn.execute(
                "SELECT * FROM prospects WHERE normalized_domain = ? AND normalized_domain != '' LIMIT 1",
                (norm_domain,),
            ).fetchone()
            if row:
                return dict(row)
    return None


def create_prospect(
    data: Dict[str, Any],
    is_sample: bool = False,
    db_path: Optional[str] = None,
) -> Optional[int]:
    """Insert a new prospect if not a duplicate. Returns new prospect ID or None."""
    company_name = (data.get("company_name") or "").strip()
    if not company_name:
        return None

    website_url = (data.get("website_url") or "").strip()
    if find_duplicate_prospect(company_name, website_url, db_path=db_path):
        return None

    now = utc_now_iso()
    status = data.get("status") or "New Lead"
    if status not in PIPELINE_STAGES:
        status = "New Lead"

    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO prospects (
                company_name, normalized_name, website_url, normalized_domain,
                industry, country, contact_name, contact_email, linkedin_url,
                additional_notes, status, follow_up_date, last_interaction_at,
                is_sample, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                company_name,
                normalize_company_name(company_name),
                website_url,
                normalize_domain(website_url),
                (data.get("industry") or "").strip(),
                (data.get("country") or "").strip(),
                (data.get("contact_name") or "").strip(),
                (data.get("contact_email") or "").strip(),
                (data.get("linkedin_url") or "").strip(),
                (data.get("additional_notes") or "").strip(),
                status,
                (data.get("follow_up_date") or "").strip(),
                "",
                1 if is_sample else 0,
                now,
                now,
            ),
        )
        prospect_id = cursor.lastrowid
        conn.execute(
            """
            INSERT INTO crm_activities (prospect_id, activity_type, old_status, new_status, note, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (prospect_id, "Prospect Created", "", status, "Imported into GTM Pilot", now),
        )
        conn.commit()
        return prospect_id


def get_all_prospects(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return all prospects joined with latest score and research/outreach flags."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                p.*,
                CASE WHEN r.id IS NOT NULL THEN 1 ELSE 0 END AS has_research,
                r.website_fetch_status,
                ls.overall_score,
                ls.qualification_status,
                ls.recommended_next_action,
                CASE WHEN om.id IS NOT NULL THEN 1 ELSE 0 END AS has_outreach,
                COALESCE(om.is_approved, 0) AS outreach_approved,
                COALESCE(om.is_sent, 0) AS outreach_sent
            FROM prospects p
            LEFT JOIN research_results r ON r.prospect_id = p.id
            LEFT JOIN lead_scores ls ON ls.prospect_id = p.id
            LEFT JOIN outreach_messages om ON om.prospect_id = p.id
            ORDER BY COALESCE(ls.overall_score, -1) DESC, p.updated_at DESC, p.id DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def get_prospect_by_id(prospect_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Return a single prospect by ID."""
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM prospects WHERE id = ?", (prospect_id,)).fetchone()
        return dict(row) if row else None


def update_prospect_fields(
    prospect_id: int,
    fields: Dict[str, Any],
    db_path: Optional[str] = None,
) -> None:
    """Update editable fields on a prospect without creating duplicates."""
    allowed = {
        "company_name",
        "website_url",
        "industry",
        "country",
        "contact_name",
        "contact_email",
        "linkedin_url",
        "additional_notes",
        "follow_up_date",
        "last_interaction_at",
    }
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return

    if "company_name" in updates:
        updates["normalized_name"] = normalize_company_name(updates["company_name"])
    if "website_url" in updates:
        updates["normalized_domain"] = normalize_domain(updates["website_url"])
    updates["updated_at"] = utc_now_iso()

    set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
    values = list(updates.values()) + [prospect_id]

    with get_connection(db_path) as conn:
        conn.execute(f"UPDATE prospects SET {set_clause} WHERE id = ?", values)
        conn.commit()


def update_prospect_status(
    prospect_id: int,
    new_status: str,
    note: str = "",
    activity_type: str = "Status Updated",
    db_path: Optional[str] = None,
) -> None:
    """Update a prospect's pipeline status and log a CRM activity."""
    if new_status not in PIPELINE_STAGES:
        raise ValueError(f"Invalid pipeline stage: {new_status}")

    now = utc_now_iso()
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT status FROM prospects WHERE id = ?", (prospect_id,)).fetchone()
        if not row:
            return
        old_status = row["status"]
        conn.execute(
            "UPDATE prospects SET status = ?, last_interaction_at = ?, updated_at = ? WHERE id = ?",
            (new_status, now, now, prospect_id),
        )
        conn.execute(
            """
            INSERT INTO crm_activities (prospect_id, activity_type, old_status, new_status, note, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (prospect_id, activity_type, old_status, new_status, note.strip(), now),
        )
        conn.commit()


def add_crm_activity(
    prospect_id: int,
    activity_type: str,
    note: str,
    db_path: Optional[str] = None,
) -> None:
    """Log a CRM note or interaction without changing status."""
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT status FROM prospects WHERE id = ?", (prospect_id,)).fetchone()
        current_status = row["status"] if row else ""
        conn.execute(
            "UPDATE prospects SET last_interaction_at = ?, updated_at = ? WHERE id = ?",
            (now, now, prospect_id),
        )
        conn.execute(
            """
            INSERT INTO crm_activities (prospect_id, activity_type, old_status, new_status, note, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (prospect_id, activity_type, current_status, current_status, note.strip(), now),
        )
        conn.commit()


def get_crm_activities(
    prospect_id: Optional[int] = None,
    limit: int = 100,
    db_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Return CRM activities, optionally filtered by prospect_id."""
    with get_connection(db_path) as conn:
        if prospect_id is not None:
            rows = conn.execute(
                """
                SELECT a.*, p.company_name
                FROM crm_activities a
                JOIN prospects p ON p.id = a.prospect_id
                WHERE a.prospect_id = ?
                ORDER BY a.created_at DESC, a.id DESC
                LIMIT ?
                """,
                (prospect_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT a.*, p.company_name
                FROM crm_activities a
                JOIN prospects p ON p.id = a.prospect_id
                ORDER BY a.created_at DESC, a.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]


def save_research_result(
    prospect_id: int,
    research_data: Dict[str, Any],
    db_path: Optional[str] = None,
) -> None:
    """Insert or update research results for a prospect."""
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO research_results (
                prospect_id, source_url, website_fetch_status, website_excerpt,
                company_overview, what_company_sells, target_audience,
                industry_and_market, online_positioning, creator_marketing_signals,
                creator_commerce_opportunities, faym_benefit, suggested_partnership_angle,
                verified_facts_json, ai_hypotheses_json, missing_information_json,
                raw_response_json, model_used, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(prospect_id) DO UPDATE SET
                source_url = excluded.source_url,
                website_fetch_status = excluded.website_fetch_status,
                website_excerpt = excluded.website_excerpt,
                company_overview = excluded.company_overview,
                what_company_sells = excluded.what_company_sells,
                target_audience = excluded.target_audience,
                industry_and_market = excluded.industry_and_market,
                online_positioning = excluded.online_positioning,
                creator_marketing_signals = excluded.creator_marketing_signals,
                creator_commerce_opportunities = excluded.creator_commerce_opportunities,
                faym_benefit = excluded.faym_benefit,
                suggested_partnership_angle = excluded.suggested_partnership_angle,
                verified_facts_json = excluded.verified_facts_json,
                ai_hypotheses_json = excluded.ai_hypotheses_json,
                missing_information_json = excluded.missing_information_json,
                raw_response_json = excluded.raw_response_json,
                model_used = excluded.model_used,
                updated_at = excluded.updated_at
            """,
            (
                prospect_id,
                research_data.get("source_url", ""),
                research_data.get("website_fetch_status", "not_attempted"),
                research_data.get("website_excerpt", ""),
                research_data.get("company_overview", ""),
                research_data.get("what_company_sells", ""),
                research_data.get("target_audience", ""),
                research_data.get("industry_and_market", ""),
                research_data.get("online_positioning", ""),
                research_data.get("creator_marketing_signals", ""),
                research_data.get("creator_commerce_opportunities", ""),
                research_data.get("faym_benefit", ""),
                research_data.get("suggested_partnership_angle", ""),
                json.dumps(research_data.get("verified_facts", [])),
                json.dumps(research_data.get("ai_hypotheses", [])),
                json.dumps(research_data.get("missing_information", [])),
                json.dumps(research_data.get("raw_response", {})),
                research_data.get("model_used", ""),
                now,
                now,
            ),
        )
        conn.commit()


def get_research_result(prospect_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Retrieve saved research results for a prospect."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM research_results WHERE prospect_id = ?",
            (prospect_id,),
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        for json_col, target_key in [
            ("verified_facts_json", "verified_facts"),
            ("ai_hypotheses_json", "ai_hypotheses"),
            ("missing_information_json", "missing_information"),
        ]:
            try:
                data[target_key] = json.loads(data.get(json_col) or "[]")
            except json.JSONDecodeError:
                data[target_key] = []
        return data


def save_lead_score(
    prospect_id: int,
    score_data: Dict[str, Any],
    db_path: Optional[str] = None,
) -> None:
    """Insert or update lead score for a prospect."""
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO lead_scores (
                prospect_id, overall_score, qualification_status,
                industry_fit_score, industry_fit_reason,
                creator_commerce_score, creator_commerce_reason,
                target_market_score, target_market_reason,
                online_presence_score, online_presence_reason,
                partnership_opportunity_score, partnership_opportunity_reason,
                weights_json, insufficient_evidence, evidence_note,
                recommended_next_action, model_used, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(prospect_id) DO UPDATE SET
                overall_score = excluded.overall_score,
                qualification_status = excluded.qualification_status,
                industry_fit_score = excluded.industry_fit_score,
                industry_fit_reason = excluded.industry_fit_reason,
                creator_commerce_score = excluded.creator_commerce_score,
                creator_commerce_reason = excluded.creator_commerce_reason,
                target_market_score = excluded.target_market_score,
                target_market_reason = excluded.target_market_reason,
                online_presence_score = excluded.online_presence_score,
                online_presence_reason = excluded.online_presence_reason,
                partnership_opportunity_score = excluded.partnership_opportunity_score,
                partnership_opportunity_reason = excluded.partnership_opportunity_reason,
                weights_json = excluded.weights_json,
                insufficient_evidence = excluded.insufficient_evidence,
                evidence_note = excluded.evidence_note,
                recommended_next_action = excluded.recommended_next_action,
                model_used = excluded.model_used,
                updated_at = excluded.updated_at
            """,
            (
                prospect_id,
                float(score_data.get("overall_score", 0)),
                score_data.get("qualification_status", "Low Priority"),
                float(score_data.get("industry_fit_score", 0)),
                score_data.get("industry_fit_reason", ""),
                float(score_data.get("creator_commerce_score", 0)),
                score_data.get("creator_commerce_reason", ""),
                float(score_data.get("target_market_score", 0)),
                score_data.get("target_market_reason", ""),
                float(score_data.get("online_presence_score", 0)),
                score_data.get("online_presence_reason", ""),
                float(score_data.get("partnership_opportunity_score", 0)),
                score_data.get("partnership_opportunity_reason", ""),
                json.dumps(score_data.get("weights", {})),
                1 if score_data.get("insufficient_evidence") else 0,
                score_data.get("evidence_note", ""),
                score_data.get("recommended_next_action", ""),
                score_data.get("model_used", ""),
                now,
                now,
            ),
        )
        conn.commit()


def get_lead_score(prospect_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Retrieve saved lead score for a prospect."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM lead_scores WHERE prospect_id = ?",
            (prospect_id,),
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        try:
            data["weights"] = json.loads(data.get("weights_json") or "{}")
        except json.JSONDecodeError:
            data["weights"] = {}
        return data


def get_all_lead_scores(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return all saved lead scores joined with prospect info."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT ls.*, p.company_name, p.industry, p.country, p.status
            FROM lead_scores ls
            JOIN prospects p ON p.id = ls.prospect_id
            ORDER BY ls.overall_score DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def save_outreach_message(
    prospect_id: int,
    outreach_data: Dict[str, Any],
    db_path: Optional[str] = None,
) -> None:
    """Insert or update generated/edited outreach messages for a prospect."""
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO outreach_messages (
                prospect_id, cold_email_subject, cold_email_body,
                linkedin_connection_request, linkedin_inmail,
                follow_up_1, follow_up_2, final_follow_up,
                personalization_facts_json, personalization_explanation,
                is_approved, is_sent, sent_at, model_used, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(prospect_id) DO UPDATE SET
                cold_email_subject = excluded.cold_email_subject,
                cold_email_body = excluded.cold_email_body,
                linkedin_connection_request = excluded.linkedin_connection_request,
                linkedin_inmail = excluded.linkedin_inmail,
                follow_up_1 = excluded.follow_up_1,
                follow_up_2 = excluded.follow_up_2,
                final_follow_up = excluded.final_follow_up,
                personalization_facts_json = excluded.personalization_facts_json,
                personalization_explanation = excluded.personalization_explanation,
                is_approved = excluded.is_approved,
                is_sent = excluded.is_sent,
                sent_at = excluded.sent_at,
                model_used = excluded.model_used,
                updated_at = excluded.updated_at
            """,
            (
                prospect_id,
                outreach_data.get("cold_email_subject", ""),
                outreach_data.get("cold_email_body", ""),
                outreach_data.get("linkedin_connection_request", ""),
                outreach_data.get("linkedin_inmail", ""),
                outreach_data.get("follow_up_1", ""),
                outreach_data.get("follow_up_2", ""),
                outreach_data.get("final_follow_up", ""),
                json.dumps(outreach_data.get("personalization_facts", [])),
                outreach_data.get("personalization_explanation", ""),
                1 if outreach_data.get("is_approved") else 0,
                1 if outreach_data.get("is_sent") else 0,
                outreach_data.get("sent_at", ""),
                outreach_data.get("model_used", ""),
                now,
                now,
            ),
        )
        conn.commit()


def get_outreach_message(prospect_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Retrieve saved outreach messages for a prospect."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM outreach_messages WHERE prospect_id = ?",
            (prospect_id,),
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        try:
            data["personalization_facts"] = json.loads(data.get("personalization_facts_json") or "[]")
        except json.JSONDecodeError:
            data["personalization_facts"] = []
        return data


def mark_outreach_sent(prospect_id: int, db_path: Optional[str] = None) -> None:
    """Explicitly mark a prospect's outreach as human-approved and sent."""
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE outreach_messages
            SET is_approved = 1, is_sent = 1, sent_at = ?, updated_at = ?
            WHERE prospect_id = ?
            """,
            (now, now, prospect_id),
        )
        conn.commit()
    update_prospect_status(
        prospect_id,
        "Outreach Sent",
        note="Human-approved outreach marked as sent.",
        activity_type="Outreach Sent",
        db_path=db_path,
    )


def delete_prospect(prospect_id: int, db_path: Optional[str] = None) -> None:
    """Delete a prospect and all cascading records."""
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM prospects WHERE id = ?", (prospect_id,))
        conn.commit()


def reset_database(db_path: Optional[str] = None) -> None:
    """Delete all data from all tables (useful for demo reset)."""
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM crm_activities;")
        conn.execute("DELETE FROM outreach_messages;")
        conn.execute("DELETE FROM lead_scores;")
        conn.execute("DELETE FROM research_results;")
        conn.execute("DELETE FROM prospects;")
        conn.commit()
