import json
import logging

import openai
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.pipeline.stage1_rules import ConstraintEnvelope
from src.pipeline.stage2_stats import CandidateSlo
from src.rag.prompt import build_prompt
from src.rag.retriever import retrieve_context

logger = logging.getLogger(__name__)

REQUIRED_KEYS = {"targets", "confidence", "explanation", "data_sources", "flags"}


def parse_llm_response(raw: str) -> dict | None:
    """Parse and validate LLM JSON response. Returns None if invalid."""
    try:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            lines = [l for l in lines if not l.strip().startswith("```")]
            cleaned = "\n".join(lines)

        data = json.loads(cleaned)
    except json.JSONDecodeError:
        return None

    if not REQUIRED_KEYS.issubset(data.keys()):
        return None

    if not isinstance(data.get("targets"), dict) or len(data["targets"]) == 0:
        return None

    conf = data.get("confidence", {})
    if not isinstance(conf, dict) or "overall" not in conf or "band" not in conf:
        return None

    return data


def validate_against_envelope(parsed: dict, envelope: ConstraintEnvelope) -> bool:
    """Check that LLM-recommended targets fall within constraint envelope."""
    targets = parsed.get("targets", {})

    checks = {
        "availability": (envelope.availability_min, envelope.availability_max),
        "latency_p95": (envelope.latency_min, envelope.latency_max),
        "error_rate": (envelope.error_rate_min, envelope.error_rate_max),
    }

    for metric, (lo, hi) in checks.items():
        if metric in targets:
            value = targets[metric].get("value")
            if value is not None and (value < lo - 0.001 or value > hi + 0.001):
                return False

    return True


def _build_template_fallback(candidate: CandidateSlo, envelope: ConstraintEnvelope) -> dict:
    """Generate structured output from Stage 2 without LLM."""
    return {
        "targets": {
            "availability": {"value": candidate.availability, "unit": "percent"},
            "latency_p95": {"value": candidate.latency_p95, "unit": "ms"},
            "error_rate": {"value": candidate.error_rate, "unit": "percent"},
        },
        "confidence": {
            "overall": candidate.confidence,
            "band": candidate.confidence_band,
            "factors": ["Template-generated (LLM unavailable or failed)"],
        },
        "explanation": (
            f"Recommendation based on statistical analysis of 30-day metrics. "
            f"Availability target set at {candidate.availability}% "
            f"(constraint envelope: {envelope.availability_min}%–{envelope.availability_max}%). "
            f"Error budget consumption: {candidate.error_budget_consumption}%."
        ),
        "data_sources": [],
        "flags": candidate.flags + ["TEMPLATE_FALLBACK"],
    }


async def get_embedding(text: str) -> list[float]:
    """Get embedding from Azure OpenAI API."""
    client = openai.AsyncAzureOpenAI(
        azure_endpoint=settings.azure_openai_endpoint,
        api_key=settings.azure_openai_api_key,
        api_version=settings.azure_openai_embedding_api_version,
    )
    response = await client.embeddings.create(
        model=settings.azure_openai_embedding_deployment,
        input=text,
    )
    return response.data[0].embedding


async def run_stage3(
    session: AsyncSession,
    service_name: str,
    tier: str,
    service_type: str,
    hard_dep_names: list[str],
    envelope: ConstraintEnvelope,
    candidate: CandidateSlo,
) -> dict:
    """Run Stage 3: RAG retrieval -> prompt assembly -> LLM call -> validate."""
    query_text = (
        f"{service_name}, {tier} tier {service_type} service, "
        f"depends on {', '.join(hard_dep_names) if hard_dep_names else 'none'}, "
        f"flags: {', '.join(candidate.flags) if candidate.flags else 'none'}"
    )

    if not settings.azure_openai_endpoint or not settings.azure_openai_api_key:
        logger.warning("No Azure OpenAI credentials — using template fallback")
        return _build_template_fallback(candidate, envelope)

    try:
        query_embedding = await get_embedding(query_text)

        all_names = [service_name] + hard_dep_names
        retrieved = await retrieve_context(session, query_embedding, all_names, tier)

        prompt = build_prompt(
            service_name=service_name,
            tier=tier,
            service_type=service_type,
            hard_dep_names=hard_dep_names,
            envelope=envelope,
            candidate=candidate,
            retrieved_chunks=retrieved,
        )

        client = openai.AsyncAzureOpenAI(
            azure_endpoint=settings.azure_openai_endpoint,
            api_key=settings.azure_openai_api_key,
            api_version=settings.azure_openai_chat_api_version,
        )
        response = await client.chat.completions.create(
            model=settings.azure_openai_chat_deployment,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            response_format={"type": "json_object"},
        )
        raw = response.choices[0].message.content

        parsed = parse_llm_response(raw)
        if parsed is None:
            logger.warning(f"LLM parse failed for {service_name}, retrying once")
            response = await client.chat.completions.create(
                model=settings.azure_openai_chat_deployment,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                response_format={"type": "json_object"},
            )
            parsed = parse_llm_response(response.choices[0].message.content)

        if parsed is None:
            logger.warning(f"LLM retry failed for {service_name}, using template fallback")
            return _build_template_fallback(candidate, envelope)

        if not validate_against_envelope(parsed, envelope):
            logger.warning(f"LLM output out of bounds for {service_name}, using Stage 2 values")
            return _build_template_fallback(candidate, envelope)

        return parsed

    except Exception:
        logger.exception(f"Stage 3 failed for {service_name}")
        return _build_template_fallback(candidate, envelope)
