"""Prompt template for AI Personalized Outreach Generation."""

from typing import Any, Dict

OUTREACH_SYSTEM_INSTRUCTION = """You are a Senior Growth & Partnerships Lead at Faym (https://faym.co/), writing outbound messages to fashion, beauty, and lifestyle brands.

Strict quality & truthfulness rules:
1. Sound human, concise, and commercially thoughtful—never robotic or hype-filled.
2. Reference ONLY genuine, verified details from the prospect's record and research.
3. NEVER fabricate metrics, case studies, past Faym client results, or personal details about the recipient.
4. Explain clearly why creator commerce is relevant to THIS specific brand.
5. Avoid generic AI clichés ("I hope this email finds you well", "revolutionize", "synergy", "game-changer").
6. Keep the LinkedIn connection request under 300 characters.
7. List the exact facts used for personalization in `personalization_facts`."""


def build_outreach_prompt(
    prospect: Dict[str, Any],
    research: Dict[str, Any] | None,
    score: Dict[str, Any] | None,
) -> str:
    """Build the prompt for generating multi-channel personalized outreach."""
    contact_name = prospect.get("contact_name") or "there"
    research_summary = (
        f"""- Overview: {research.get('company_overview', '')}
- What They Sell: {research.get('what_company_sells', '')}
- Target Audience: {research.get('target_audience', '')}
- Online Positioning: {research.get('online_positioning', '')}
- Creator Signals: {research.get('creator_marketing_signals', '')}
- Creator-Commerce Opportunity: {research.get('creator_commerce_opportunities', '')}
- Faym Benefit: {research.get('faym_benefit', '')}
- Partnership Angle: {research.get('suggested_partnership_angle', '')}
- Verified Facts: {', '.join(research.get('verified_facts', [])) or 'See prospect record'}"""
        if research
        else "No AI research saved yet. Use only the basic prospect record below and keep observations conservative."
    )

    score_summary = (
        f"Lead Score: {score.get('overall_score', 0):.0f}/100 ({score.get('qualification_status', '')}) | Next Action: {score.get('recommended_next_action', '')}"
        if score
        else "Not yet scored."
    )

    return f"""Generate a complete outbound sequence for this prospect:

PROSPECT:
- Company Name: {prospect.get('company_name', '')}
- Contact Name: {contact_name}
- Industry: {prospect.get('industry', '') or 'Consumer Brand'}
- Country: {prospect.get('country', '') or 'International'}
- Website: {prospect.get('website_url', '') or 'Not provided'}
- Notes: {prospect.get('additional_notes', '') or 'None'}

RESEARCH CONTEXT:
{research_summary}

QUALIFICATION:
{score_summary}

Generate:
A. Cold Email (subject line + body with personalized opening, business observation, creator-commerce opportunity, concise Faym value prop, and discovery call CTA)
B. LinkedIn Connection Request (short, natural, <= 300 characters)
C. LinkedIn InMail (slightly longer, tailored partnership message with clear CTA)
D. 3-step Follow-up Sequence (follow_up_1, follow_up_2, final_follow_up)
E. `personalization_facts` and `personalization_explanation`"""
