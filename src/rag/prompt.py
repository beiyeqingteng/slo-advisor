from src.pipeline.stage1_rules import ConstraintEnvelope
from src.pipeline.stage2_stats import CandidateSlo

OUTPUT_SCHEMA = """{
  "targets": {
    "<metric_type>": { "value": <number>, "unit": "<unit>" }
  },
  "confidence": {
    "overall": <0.0-1.0>,
    "band": "HIGH|MEDIUM|LOW",
    "factors": ["<string>", ...]
  },
  "explanation": "<string>",
  "data_sources": [
    { "type": "INCIDENT|RUNBOOK|SLO_TEMPLATE", "id": "<string>", "source": "<string>", "relevance": "<string>" }
  ],
  "flags": ["<string>", ...]
}"""


def build_prompt(
    service_name: str,
    tier: str,
    service_type: str,
    hard_dep_names: list[str],
    envelope: ConstraintEnvelope,
    candidate: CandidateSlo,
    retrieved_chunks: list[dict],
) -> str:
    deps_str = ", ".join(hard_dep_names) if hard_dep_names else "none"

    if retrieved_chunks:
        knowledge_lines = []
        for chunk in retrieved_chunks:
            tag = chunk.get("type", "UNKNOWN")
            text = chunk.get("text", "")
            knowledge_lines.append(f"[{tag}] {text}")
        knowledge_section = "\n\n".join(knowledge_lines)
    else:
        knowledge_section = "No relevant documents found. Generate explanation from Stage 1 & 2 outputs only."

    return f"""You are an SRE advisor. Given the following data for {service_name}, generate
an explanation for the recommended SLO and assess confidence.

## Service Context
- Name: {service_name}
- Tier: {tier}
- Type: {service_type}
- HARD dependencies: [{deps_str}]

## Stage 1 Output (Constraint Envelope)
- Availability: {envelope.availability_min}% – {envelope.availability_max}%
- P95 Latency: {envelope.latency_min}ms – {envelope.latency_max}ms
- Error Rate: {envelope.error_rate_min}% – {envelope.error_rate_max}%
{"- Flags: " + ", ".join(envelope.flags) if envelope.flags else ""}

## Stage 2 Output (Statistical Recommendation)
- Availability: {candidate.availability}% (confidence: {candidate.confidence})
- P95 Latency: {candidate.latency_p95}ms
- Error Rate: {candidate.error_rate}%
- Error budget consumption: {candidate.error_budget_consumption}%

## Retrieved Knowledge
{knowledge_section}

## Instructions
Respond ONLY with a JSON object matching the Output Schema below. No text outside the JSON.

Within the JSON fields:
- "explanation": Explain why the Stage 2 recommendation is appropriate (or suggest
  adjustment within the constraint envelope). Cite specific data points from the
  retrieved knowledge (metric values with time windows, incident IDs, runbook names).
- "confidence": Assess overall confidence (HIGH/MEDIUM/LOW) and list contributing
  factors as strings in the "factors" array.
- "flags": List any warnings or risks (e.g., "EXTERNAL_DEP_RISK", "RECENT_INCIDENT").
- "data_sources": Reference every retrieved document used in your reasoning.

## Output Schema
{OUTPUT_SCHEMA}"""
