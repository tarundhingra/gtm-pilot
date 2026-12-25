"""Prompt template for AI Lead Scoring."""

from typing import Any, Dict

SCORING_SYSTEM_INSTRUCTION = """You are a Senior GTM Strategist at Faym evaluating brand prospects for creator-commerce fit.

Scoring rules:
1. Score each of the 5 criteria on a 0–100 scale based on the available evidence.
2. Do NOT treat missing information as proof that a company is unsuitable. If evidence is missing (for example, website unavailable), give a neutral/conservative mid-range score where appropriate, set `insufficient_evidence` to true, and explain what needs verification in `evidence_note`.
3. Never invent facts to justify a high or low score."""


def build_scoring_prompt(prospect: Dict[str, Any], research: Dict[str, Any] | None) -> str:
    """Build the structured prompt for scoring a prospect across 5 GTM criteria."""
    if research:
        research_block = f"""SAVED RESEARCH:
- Overview: {research.get('company_overview', '')}
- Products/Services: {research.get('what_company_sells', '')}
- Target Audience: {research.get('target_audience', '')}
- Industry & Market: {research.get('industry_and_market', '')}
- Online Positioning: {research.get('online_positioning', '')}
- Creator Marketing Signals: {research.get('creator_marketing_signals', '')}
- Creator-Commerce Opportunities: {research.get('creator_commerce_opportunities', '')}
- Faym Benefit: {research.get('faym_benefit', '')}
- Missing Information: {', '.join(research.get('missing_information', [])) or 'None noted'}"""
    else:
        research_block = "SAVED RESEARCH: Not yet researched. Rely only on the prospect record and flag insufficient_evidence=true."

    return f"""Evaluate this brand prospect for Faym across the 5 criteria (0–100 each):
1. industry_fit (Fashion, Beauty, Lifestyle, D2C consumer brands fit best)
2. creator_commerce_potential (Suitability for creator-led product discovery & sales)
3. target_market_fit (International consumer market alignment & digital shopping maturity)
4. online_brand_presence (D2C storefront, marketplace presence, digital positioning)
5. partnership_opportunity (Clarity of commercial angle for a creator-commerce pilot)

PROSPECT:
- Company Name: {prospect.get('company_name', '')}
- Website URL: {prospect.get('website_url', '') or 'Not provided'}
- Industry: {prospect.get('industry', '') or 'Not provided'}
- Country: {prospect.get('country', '') or 'Not provided'}
- Notes: {prospect.get('additional_notes', '') or 'None'}

{research_block}

Return individual criterion scores (0–100), concise explanations, `insufficient_evidence`, `evidence_note`, and `recommended_next_action`."""
