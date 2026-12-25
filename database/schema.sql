-- GTM Pilot SQLite Schema

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS prospects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_name TEXT NOT NULL,
    normalized_name TEXT NOT NULL,
    website_url TEXT DEFAULT '',
    normalized_domain TEXT DEFAULT '',
    industry TEXT DEFAULT '',
    country TEXT DEFAULT '',
    contact_name TEXT DEFAULT '',
    contact_email TEXT DEFAULT '',
    linkedin_url TEXT DEFAULT '',
    additional_notes TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'New Lead',
    follow_up_date TEXT DEFAULT '',
    last_interaction_at TEXT DEFAULT '',
    is_sample INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_prospects_normalized_name ON prospects(normalized_name);
CREATE INDEX IF NOT EXISTS idx_prospects_status ON prospects(status);

CREATE TABLE IF NOT EXISTS research_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prospect_id INTEGER NOT NULL UNIQUE,
    source_url TEXT DEFAULT '',
    website_fetch_status TEXT DEFAULT 'not_attempted',
    website_excerpt TEXT DEFAULT '',
    company_overview TEXT DEFAULT '',
    what_company_sells TEXT DEFAULT '',
    target_audience TEXT DEFAULT '',
    industry_and_market TEXT DEFAULT '',
    online_positioning TEXT DEFAULT '',
    creator_marketing_signals TEXT DEFAULT '',
    creator_commerce_opportunities TEXT DEFAULT '',
    faym_benefit TEXT DEFAULT '',
    suggested_partnership_angle TEXT DEFAULT '',
    verified_facts_json TEXT DEFAULT '[]',
    ai_hypotheses_json TEXT DEFAULT '[]',
    missing_information_json TEXT DEFAULT '[]',
    raw_response_json TEXT DEFAULT '{}',
    model_used TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (prospect_id) REFERENCES prospects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS lead_scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prospect_id INTEGER NOT NULL UNIQUE,
    overall_score REAL NOT NULL DEFAULT 0,
    qualification_status TEXT NOT NULL DEFAULT 'Low Priority',
    industry_fit_score REAL NOT NULL DEFAULT 0,
    industry_fit_reason TEXT DEFAULT '',
    creator_commerce_score REAL NOT NULL DEFAULT 0,
    creator_commerce_reason TEXT DEFAULT '',
    target_market_score REAL NOT NULL DEFAULT 0,
    target_market_reason TEXT DEFAULT '',
    online_presence_score REAL NOT NULL DEFAULT 0,
    online_presence_reason TEXT DEFAULT '',
    partnership_opportunity_score REAL NOT NULL DEFAULT 0,
    partnership_opportunity_reason TEXT DEFAULT '',
    weights_json TEXT NOT NULL DEFAULT '{}',
    insufficient_evidence INTEGER NOT NULL DEFAULT 0,
    evidence_note TEXT DEFAULT '',
    recommended_next_action TEXT DEFAULT '',
    model_used TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (prospect_id) REFERENCES prospects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS outreach_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prospect_id INTEGER NOT NULL UNIQUE,
    cold_email_subject TEXT DEFAULT '',
    cold_email_body TEXT DEFAULT '',
    linkedin_connection_request TEXT DEFAULT '',
    linkedin_inmail TEXT DEFAULT '',
    follow_up_1 TEXT DEFAULT '',
    follow_up_2 TEXT DEFAULT '',
    final_follow_up TEXT DEFAULT '',
    personalization_facts_json TEXT DEFAULT '[]',
    personalization_explanation TEXT DEFAULT '',
    is_approved INTEGER NOT NULL DEFAULT 0,
    is_sent INTEGER NOT NULL DEFAULT 0,
    sent_at TEXT DEFAULT '',
    model_used TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (prospect_id) REFERENCES prospects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS crm_activities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prospect_id INTEGER NOT NULL,
    activity_type TEXT NOT NULL,
    old_status TEXT DEFAULT '',
    new_status TEXT DEFAULT '',
    note TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (prospect_id) REFERENCES prospects(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_crm_activities_prospect ON crm_activities(prospect_id);
