import json

from src.pipeline.stage1_rules import ConstraintEnvelope
from src.pipeline.stage3_llm import parse_llm_response, validate_against_envelope


VALID_LLM_JSON = json.dumps({
    "targets": {
        "availability": {"value": 99.6, "unit": "percent"},
        "latency_p95": {"value": 450, "unit": "ms"},
        "error_rate": {"value": 0.15, "unit": "percent"},
    },
    "confidence": {
        "overall": 0.78,
        "band": "MEDIUM",
        "factors": ["30 days of stable metrics"],
    },
    "explanation": "checkout-service is recommended at 99.6% availability.",
    "data_sources": [
        {"type": "INCIDENT", "id": "PROD-1234", "relevance": "Affected this service"}
    ],
    "flags": ["EXTERNAL_DEP_RISK"],
})


def test_parse_valid_response():
    result = parse_llm_response(VALID_LLM_JSON)
    assert result is not None
    assert result["targets"]["availability"]["value"] == 99.6
    assert result["confidence"]["band"] == "MEDIUM"


def test_parse_invalid_json():
    result = parse_llm_response("not json at all")
    assert result is None


def test_parse_missing_required_field():
    incomplete = json.dumps({"targets": {}, "confidence": {}})
    result = parse_llm_response(incomplete)
    assert result is None


def test_validate_within_envelope():
    envelope = ConstraintEnvelope(
        availability_min=99.5, availability_max=99.7,
        latency_min=100, latency_max=530,
        error_rate_min=0.05, error_rate_max=0.5,
    )
    parsed = json.loads(VALID_LLM_JSON)
    assert validate_against_envelope(parsed, envelope) is True


def test_validate_out_of_bounds():
    envelope = ConstraintEnvelope(
        availability_min=99.5, availability_max=99.7,
        latency_min=100, latency_max=530,
        error_rate_min=0.05, error_rate_max=0.5,
    )
    parsed = json.loads(VALID_LLM_JSON)
    parsed["targets"]["availability"]["value"] = 99.99
    assert validate_against_envelope(parsed, envelope) is False


def test_parse_markdown_fenced():
    """LLM sometimes wraps JSON in markdown code fences."""
    fenced = "```json\n" + VALID_LLM_JSON + "\n```"
    result = parse_llm_response(fenced)
    assert result is not None
    assert result["targets"]["availability"]["value"] == 99.6
