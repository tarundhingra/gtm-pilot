# GTM Pilot — AI-Powered Outbound Sales & Personalization Engine

**GTM Pilot** is an internal-grade outbound growth & personalization workspace built with **Streamlit**, **Google Gemini (`google-genai` SDK)**, **Pandas**, **Plotly**, and **SQLite**.

It is designed around the outbound acquisition workflow of a creator-commerce platform like **Faym** (`https://faym.co/`), helping Growth teams identify international fashion, beauty, and lifestyle brands, research their online presence, score lead fit transparently, generate human-sounding multi-channel outreach, and manage the entire pipeline in a persistent CRM.

---

## Key Capabilities

1. **Prospect Import & Deduplication (`Import Prospects`)**
   - Upload CSV files with schema validation (`Company Name`, `Website URL`, `Industry`, `Country`, plus optional contact/notes columns).
   - Automatic duplicate detection by normalized company name and root domain.
   - Manual prospect entry form, filtered directory search, CSV export, and a **16-brand fictional demo dataset**.
2. **AI Lead Research & Website Enrichment (`Lead Research`)**
   - Fetches accessible public website metadata/text (`requests` + `BeautifulSoup`) with graceful timeout/error handling.
   - Uses Gemini structured JSON outputs to extract products, target audience, online positioning, creator-marketing signals, creator-commerce opportunities, and a suggested Faym partnership angle.
   - Explicitly separates **Verified Facts**, **AI Hypotheses**, and **Missing Information**—never fabricating company data.
3. **Transparent AI Lead Scoring (`Lead Scoring`)**
   - Evaluates 5 criteria (0–100 each) with adjustable weights:
     - **Industry Fit** (default 25)
     - **Creator-Commerce Potential** (default 25)
     - **Target Market Fit** (default 20)
     - **Online Brand Presence** (default 15)
     - **Partnership Opportunity** (default 15)
   - Python computes the exact weighted score and maps tiers (`High Priority` 75–100, `Medium Priority` 50–74, `Low Priority` <50). Missing data is flagged rather than unfairly penalized.
4. **Human-in-the-Loop Outreach Generator (`Outreach Generator`)**
   - Generates tailored **Cold Email**, **LinkedIn Connection Request** (<= 300 chars), **LinkedIn InMail**, and a **3-Step Follow-up Sequence**.
   - Displays the exact **Personalization Facts** referenced from research.
   - Supports **Regenerate**, **Edit**, **Copy**, **Save Draft**, and **Approve & Mark as Sent**. Never sends emails automatically.
5. **Mini CRM & Activity Timeline (`CRM Pipeline`)**
   - Tracks 9 stages: `New Lead` → `Researched` → `Qualified` → `Outreach Drafted` → `Outreach Sent` → `Replied` → `Meeting Scheduled` → `Pilot Opportunity` / `Not Interested`.
   - Logs notes, follow-up dates, contact updates, and full chronological activity history in SQLite.
6. **GTM Performance Dashboard (`Analytics` & `Overview`)**
   - Displays real-time funnel metrics, conversion rates, status distribution, qualification breakdown, country/industry coverage, and CRM activity trends.
   - Strictly factual: generated drafts are never counted as sent messages.

---

## Project Structure

```text
gtm-pilot/
├── app.py                      # Streamlit entry point & sidebar navigation
├── requirements.txt            # Python dependencies
├── .env.example                # Environment variable template
├── .gitignore                  # Git ignore rules
├── config/
│   └── settings.py             # Env/secrets loading, model config, pipeline constants
├── database/
│   ├── schema.sql              # SQLite schema (5 relational tables)
│   └── db.py                   # CRUD, deduplication, and activity logging
├── modules/
│   ├── overview.py             # Executive overview page
│   ├── prospect_import.py      # Module 1: CSV/manual/sample import
│   ├── research.py             # Module 2: AI research & website extraction
│   ├── lead_scoring.py         # Module 3: Weighted lead scoring
│   ├── outreach.py             # Module 4: Multi-channel outreach generator
│   ├── crm.py                  # Module 5: Mini CRM & timeline
│   ├── analytics.py            # Module 6: GTM analytics dashboard
│   └── settings_page.py        # Session API key, model switcher, DB reset
├── services/
│   ├── gemini_service.py       # google-genai structured JSON client + retries
│   └── website_service.py      # requests + BeautifulSoup public text extractor
├── prompts/
│   ├── research_prompt.py
│   ├── scoring_prompt.py
│   └── outreach_prompt.py
├── utils/
│   └── helpers.py              # CSV validation, weighted score math, formatting
├── sample_data/
│   └── sample_prospects.csv    # 16 fictional international brands
└── tests/
    └── test_core.py            # Pytest suite for DB, scoring, validation, & guards
```

---

## Local Setup

1. **Navigate to the project directory:**
   ```bash
   cd gtm-pilot
   ```
2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Configure environment variables:**
   Copy `.env.example` to `.env` and add your Google Gemini API key:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-3.5-flash-lite
   ```
   *(You can also enter your key temporarily in the **Settings** page inside the app.)*
4. **Run the application:**
   ```bash
   streamlit run app.py
   ```
5. **Run the automated test suite:**
   ```bash
   pytest -v
   ```

---

## Deploying to Streamlit Community Cloud

1. Push the `gtm-pilot/` folder to a GitHub repository (ensure `.env` and `*.db` are ignored via `.gitignore`).
2. Go to [share.streamlit.io](https://share.streamlit.io/) and click **New app**.
3. Select your repository, branch, and set **Main file path** to `app.py`.
4. Open **Advanced settings → Secrets** and paste:
   ```toml
   GEMINI_API_KEY = "your_gemini_api_key_here"
   GEMINI_MODEL = "gemini-3.5-flash-lite"
   ```
5. Click **Deploy**. SQLite initializes automatically on startup. *(Note: On Streamlit Community Cloud's ephemeral container filesystem, SQLite persists during the active container session; for permanent multi-session cloud persistence, connect an external Postgres/Supabase database later.)*

---

## 3-Minute Interview Demo Script (for Faym AI GTM Intern)

1. **Problem Framing (20s):** *"Faym helps brands turn creators into a scalable sales channel. To acquire international fashion, beauty, and lifestyle brands, a Growth team needs to research accounts, qualify fit, and write relevant outreach without sounding like generic AI. I built GTM Pilot to automate that end-to-end workflow."*
2. **Import & Deduplication (30s):** Open **Import Prospects** → **Demo Sample Dataset** → click **Load Sample Prospects into Database**. Point out the 16 clearly labeled fictional brands and automatic duplicate detection.
3. **AI Research with Fact/Hypothesis Separation (45s):** Open **Lead Research**, select *Velour Botanics (Demo)*, and click **Research Company**. Highlight how website extraction feeds Gemini structured JSON, separating **Verified Facts** from **AI Hypotheses** and **Missing Information**.
4. **Transparent Weighted Scoring (35s):** Open **Lead Scoring**, show the 5 weighted criteria (Industry Fit 25%, Creator-Commerce Potential 25%, etc.), score the lead, and demonstrate adjusting a weight and clicking **Recalculate Existing Scores** (instant math in Python without wasting API calls).
5. **Human-in-the-Loop Outreach (35s):** Open **Outreach Generator**, generate the Cold Email, LinkedIn Connection Request, InMail, and 3-step Follow-up Sequence. Point out the **Personalization Fact Check** box and explain that drafts are never sent automatically—clicking **Approve & Mark Outreach as Sent** logs the human-approved send.
6. **CRM & Factual Analytics (25s):** Open **CRM Pipeline** to show the audit trail, then **Analytics** to show the funnel and conversion rates—emphasizing that drafts are never inflated into sent counts or fake replies.
