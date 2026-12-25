"""Reusable Google Gemini API client using the official google-genai SDK."""

import json
import time
from typing import Any, Dict, List, Optional, Type

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from config.settings import get_gemini_api_key, get_gemini_model


class GeminiServiceError(Exception):
    """Raised when a Gemini API call fails or configuration is missing."""


# --- Structured Output Schemas ---

class ResearchOutput(BaseModel):
    company_overview: str = Field(description="Concise 2-3 sentence overview of the brand.")
    what_company_sells: str = Field(description="Products or services the company sells.")
    target_audience: str = Field(description="Primary customer demographic and segments.")
    industry_and_market: str = Field(description="Industry vertical and geographic market.")
    online_positioning: str = Field(description="E-commerce, D2C, marketplace, or brand positioning.")
    creator_marketing_signals: str = Field(
        description="Whether the brand appears to use influencer/creator marketing, or state if unverified."
    )
    creator_commerce_opportunities: str = Field(
        description="Concrete creator-commerce opportunities (e.g., creator storefronts, shoppable content, affiliate scale)."
    )
    faym_benefit: str = Field(
        description="Why this brand could benefit from Faym's creator-commerce platform."
    )
    suggested_partnership_angle: str = Field(
        description="Specific, commercially thoughtful partnership pitch angle for Faym's Growth team."
    )
    verified_facts: List[str] = Field(
        default_factory=list,
        description="Facts directly observed in the provided prospect record or fetched website text.",
    )
    ai_hypotheses: List[str] = Field(
        default_factory=list,
        description="Reasonable commercial hypotheses inferred by AI, clearly marked as hypotheses.",
    )
    missing_information: List[str] = Field(
        default_factory=list,
        description="Important facts that were unavailable or could not be verified.",
    )


class CriterionAssessment(BaseModel):
    score: float = Field(ge=0, le=100, description="Score from 0 to 100 for this criterion.")
    reason: str = Field(description="Concise, evidence-based explanation for the score.")


class ScoringOutput(BaseModel):
    industry_fit: CriterionAssessment
    creator_commerce_potential: CriterionAssessment
    target_market_fit: CriterionAssessment
    online_brand_presence: CriterionAssessment
    partnership_opportunity: CriterionAssessment
    insufficient_evidence: bool = Field(
        description="True if missing website or company data limits confidence."
    )
    evidence_note: str = Field(
        description="Note explaining any missing evidence without penalizing the brand unfairly."
    )
    recommended_next_action: str = Field(
        description="Concrete next GTM step for the Growth team."
    )


class OutreachOutput(BaseModel):
    cold_email_subject: str = Field(description="Relevant, non-clickbait subject line.")
    cold_email_body: str = Field(
        description="Concise, human-sounding cold email with personalized opening, observation, opportunity, Faym value, and discovery call CTA."
    )
    linkedin_connection_request: str = Field(
        description="Short, natural LinkedIn connection note under 300 characters."
    )
    linkedin_inmail: str = Field(
        description="Personalized LinkedIn InMail with business context, partnership proposition, and clear CTA."
    )
    follow_up_1: str = Field(description="Polite first follow-up email/message adding a fresh angle.")
    follow_up_2: str = Field(description="Second follow-up referencing creator-commerce value briefly.")
    final_follow_up: str = Field(description="Respectful breakup / final follow-up message.")
    personalization_facts: List[str] = Field(
        default_factory=list,
        description="Exact facts from the prospect research used to personalize these messages.",
    )
    personalization_explanation: str = Field(
        description="Clear explanation of why these messages are tailored to this specific brand."
    )


def _extract_json_text(raw_text: str) -> str:
    """Strip markdown code fences if present."""
    text = (raw_text or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def generate_structured_json(
    prompt: str,
    schema_model: Type[BaseModel],
    system_instruction: Optional[str] = None,
    max_retries: int = 3,
    temperature: float = 0.3,
) -> Dict[str, Any]:
    """
    Call Gemini API with structured JSON output and automatic retries for transient errors.
    Returns parsed dictionary + '_model_used'.
    """
    api_key = get_gemini_api_key()
    if not api_key:
        raise GeminiServiceError(
            "GEMINI_API_KEY is not configured. Add it in `.env`, Streamlit secrets, or the Settings page."
        )

    model_name = get_gemini_model()
    client = genai.Client(api_key=api_key)

    config_kwargs: Dict[str, Any] = {
        "response_mime_type": "application/json",
        "response_schema": schema_model,
        "temperature": temperature,
        "automatic_function_calling": types.AutomaticFunctionCallingConfig(disable=True),
    }
    if system_instruction:
        config_kwargs["system_instruction"] = system_instruction

    config = types.GenerateContentConfig(**config_kwargs)

    last_error: Optional[Exception] = None
    for attempt in range(1, max_retries + 1):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=config,
            )

            # Prefer SDK-parsed Pydantic object when available
            if getattr(response, "parsed", None) is not None:
                parsed_obj = response.parsed
                if isinstance(parsed_obj, BaseModel):
                    result = parsed_obj.model_dump()
                    result["_model_used"] = model_name
                    return result

            raw_text = _extract_json_text(getattr(response, "text", "") or "")
            if not raw_text:
                raise GeminiServiceError("Gemini returned an empty response.")

            parsed_json = json.loads(raw_text)
            validated = schema_model.model_validate(parsed_json)
            result = validated.model_dump()
            result["_model_used"] = model_name
            return result

        except GeminiServiceError:
            raise
        except Exception as exc:
            last_error = exc
            err_str = str(exc).lower()
            is_auth_error = any(
                token in err_str for token in ("api_key", "permission", "unauthorized", "401", "403")
            )
            if is_auth_error:
                raise GeminiServiceError(
                    f"Gemini authentication failed: {exc}"
                ) from exc

            if attempt < max_retries:
                time.sleep(1.5 * attempt)

    raise GeminiServiceError(
        f"Gemini API request failed after {max_retries} attempts: {last_error}"
    )


def test_gemini_connection(api_key_override: str = "") -> Dict[str, str]:
    """Run a lightweight check to verify Gemini API key and model connectivity."""
    api_key = (api_key_override or "").strip().strip('"').strip("'") or get_gemini_api_key()
    model_name = get_gemini_model()
    if not api_key:
        return {"ok": "false", "message": "GEMINI_API_KEY is missing or still set to placeholder."}
    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents="Reply with OK.",
            config=types.GenerateContentConfig(
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            ),
        )
        text = (getattr(response, "text", "") or "").strip()
        return {
            "ok": "true",
            "message": f"Connected to `{model_name}` successfully (response: {text[:40]}).",
        }
    except Exception as exc:
        return {"ok": "false", "message": f"Connection failed: {exc}"}
