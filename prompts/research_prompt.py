"""Prompt template for AI Lead Research & Enrichment."""

from typing import Any, Dict

RESEARCH_SYSTEM_INSTRUCTION = """You are a Senior GTM Research Analyst at Faym (https://faym.co/), a creator-commerce platform that helps brands turn creators into a scalable sales channel.

Strict truthfulness rules:
1. NEVER invent company facts, revenue, funding, customer counts, or partnerships.
2. Separate verified information (directly present in the provided prospect record or website text) from AI-generated hypotheses.
3. If website content is unavailable or sparse, explicitly list what could not be verified in `missing_information`.
4. Keep every field concise, commercial, and actionable for a B2B Growth team."""


def build_research_prompt(prospect: Dict[str, Any], website_data: Dict[str, Any]) -> str:
    """Build the structured prompt for researching a brand prospect."""
    website_section = (
        f"Website Fetch Status: {website_data.get('status')}\n"
        f"Source URL: {website_data.get('source_url') or 'None'}\n"
        f"Page Title: {website_data.get('title') or 'Unavailable'}\n"
        f"Meta Description: {website_data.get('meta_description') or 'Unavailable'}\n"
        f"Website Text Excerpt:\n{website_data.get('text_excerpt') or 'Unavailable (website could not be fetched or was not provided).'}"
    )

    return f"""Analyze the following brand prospect for Faym's outbound Growth team.

PROSPECT RECORD:
- Company Name: {prospect.get('company_name', '')}
- Website URL: {prospect.get('website_url', '') or 'Not provided'}
- Industry: {prospect.get('industry', '') or 'Not provided'}
- Country / Market: {prospect.get('country', '') or 'Not provided'}
- Contact Name: {prospect.get('contact_name', '') or 'Not provided'}
- Additional Notes: {prospect.get('additional_notes', '') or 'None'}

PUBLIC WEBSITE DATA:
{website_section}

Provide a structured commercial analysis covering:
1. Company overview and what the company sells.
2. Target audience and industry/market.
3. Online positioning.
4. Whether it appears to use influencer or creator marketing (only claim if evidenced, otherwise state unverified).
5. Potential creator-commerce opportunities (e.g., creator storefronts, shoppable video/social, affiliate-to-commerce conversion).
6. Why it might benefit from Faym's creator-commerce platform.
7. A suggested partnership angle for outreach.
8. Lists separating `verified_facts`, `ai_hypotheses`, and `missing_information`."""
