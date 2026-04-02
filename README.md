# SLO Advisor — AI-Assisted SLO Recommendation System

An AI-powered system that analyzes metrics and dependencies across microservices
and recommends appropriate SLOs.

## Quick Start (GitHub Codespaces)

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/beiyeqingteng/slo-advisor)

1. Click the badge above (or go to Code > Codespaces > New codespace)
2. Set two Codespace secrets (Settings > Codespaces > Secrets):
   - `AZURE_OPENAI_ENDPOINT` = `https://llm-model-and-embedding-resource.cognitiveservices.azure.com/`
   - `AZURE_OPENAI_API_KEY` = your Azure OpenAI key
   - Without these, Stage 3 falls back to template-based explanations
3. Wait for setup to complete (~2 min) — the API starts automatically
4. Open the Swagger UI at the forwarded port 8000

## Quick Start (Local Docker)

```bash
# Clone and start
git clone https://github.com/YOUR_USERNAME/slo-advisor.git
cd slo-advisor
cp .env.example .env  # Edit with your Azure OpenAI credentials

# Start PostgreSQL
docker compose up db -d

# Install and run
pip install -e ".[dev]"
bash scripts/setup.sh
```

## API Endpoints

All endpoints require `X-API-Key: demo-api-key-123` header.

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/services` | Register/update a service |
| GET | `/api/v1/services` | List services (with filters) |
| POST | `/api/v1/services/dependencies` | Ingest dependencies |
| DELETE | `/api/v1/services/dependencies` | Remove a dependency |
| PATCH | `/api/v1/services/dependencies` | Confirm cross-team dependency |
| GET | `/api/v1/services/{id}/slo-recommendations` | Get SLO recommendation |
| POST | `/api/v1/services/{id}/slos` | Accept/modify/reject SLO |
| POST | `/api/v1/slos/impact-analysis` | What-if impact analysis |
| GET | `/api/v1/services/{id}/dependency-graph` | Query dependency graph |
| GET | `/api/v1/recommendations/audit-log` | View audit trail |
| POST | `/api/v1/pipeline/run` | Trigger recommendation pipeline |

## Demo Walkthrough

```bash
API_KEY="X-API-Key: demo-api-key-123"
BASE="http://localhost:8000/api/v1"

# 1. List seeded services
curl -s -H "$API_KEY" "$BASE/services" | jq '.services | length'

# 2. View dependency graph for api-gateway (id=1)
curl -s -H "$API_KEY" "$BASE/services/1/dependency-graph?depth=2" | jq

# 3. Run the recommendation pipeline
curl -s -X POST -H "$API_KEY" "$BASE/pipeline/run" | jq

# 4. Get recommendation for checkout-service (id=2)
curl -s -H "$API_KEY" "$BASE/services/2/slo-recommendations" | jq

# 5. Accept the recommendation
curl -s -X POST -H "$API_KEY" -H "Content-Type: application/json" \
  "$BASE/services/2/slos" \
  -d '{"action":"accept","targets":[{"metric_type":"AVAILABILITY","target":99.6,"unit":"PERCENT"}],"reason":"Looks good"}' | jq

# 6. Check impact of tightening availability
curl -s -X POST -H "$API_KEY" -H "Content-Type: application/json" \
  "$BASE/slos/impact-analysis" \
  -d '{"service_id":2,"proposed_targets":[{"metric_type":"AVAILABILITY","target":99.9,"unit":"PERCENT"}]}' | jq
```

## Architecture

3-stage hybrid pipeline: **Rules > Statistics > LLM**

- **Stage 1 (Rules):** Tier-based bounds + dependency ceiling > constraint envelope
- **Stage 2 (Statistics):** 30-day percentile analysis + error budget > candidate SLO
- **Stage 3 (LLM):** RAG retrieval + structured JSON output > explanation + confidence

## Local Testing

### Prerequisites

- Python 3.12+
- Docker (for PostgreSQL)
- (Optional) Azure OpenAI credentials for LLM-powered explanations

### Setup

```bash
# 1. Start PostgreSQL with pgvector
docker compose up db -d

# 2. Install dependencies
pip install -e ".[dev]"

# 3. Set environment variables
#    If you have Azure OpenAI credentials, set them for real LLM explanations:
export AZURE_OPENAI_ENDPOINT="https://your-resource.cognitiveservices.azure.com/"
export AZURE_OPENAI_API_KEY="your-key"

#    Without credentials, the system uses template-based explanations and random embeddings.
#    To explicitly disable LLM (e.g., if .env has dummy values):
export AZURE_OPENAI_ENDPOINT=""
export AZURE_OPENAI_API_KEY=""

export DATABASE_URL="postgresql+asyncpg://slo:slo_dev_password@localhost:5432/slo_advisor"

# 4. Run database migrations and seed data
bash scripts/setup.sh

# 5. Start the API server
uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload
```

> **Port conflict?** If you have a local PostgreSQL on port 5432, change the Docker
> port mapping in `docker-compose.yml` to `"5433:5432"` and update `DATABASE_URL`
> to use port 5433.

### Verify the Setup

```bash
# Check services were seeded
curl -s -H "X-API-Key: demo-api-key-123" http://localhost:8000/api/v1/services | python3 -m json.tool

# Run the recommendation pipeline
curl -s -X POST -H "X-API-Key: demo-api-key-123" http://localhost:8000/api/v1/pipeline/run | python3 -m json.tool

# Get a recommendation
curl -s -H "X-API-Key: demo-api-key-123" http://localhost:8000/api/v1/services/2/slo-recommendations | python3 -m json.tool
```

### Manual Test Cases

See [MANUAL_TEST_CASES.md](MANUAL_TEST_CASES.md) for a comprehensive set of 38+ test cases
covering authentication, services, dependencies, graph queries, pipeline execution,
SLO actions, impact analysis, audit logs, and end-to-end workflows.

Section 0 of that document includes curl commands to seed data from scratch if you
need to start from a blank database.

## Running Tests

```bash
pytest -v
```
