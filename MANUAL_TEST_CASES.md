# SLO Advisor — Manual Test Cases

## Prerequisites

The API must be running with seeded data. If you haven't set it up yet, see
the **Local Testing** section in [README.md](README.md).

Once the API is running, define these shell variables and helper in your terminal:

```bash
API_KEY="X-API-Key: demo-api-key-123"
BASE="http://localhost:8000/api/v1"
CT="Content-Type: application/json"

# Helper: pretty-print response with HTTP status code
call() {
  local resp code body
  resp=$(curl -s -w "\n%{http_code}" "$@")
  code=$(echo "$resp" | tail -1)
  body=$(echo "$resp" | sed '$d')
  echo "--- HTTP $code ---"
  echo "$body" | jq . 2>/dev/null || echo "$body"
  echo
}
```

Verify the server is healthy before proceeding:

```bash
call http://localhost:8000/health
```
**Expected:** HTTP 200 — `{"status": "ok"}`

---

## 0. Seed Data Reference

The seed loader (`python -m seed.loader`) creates the following data that all
subsequent tests rely on. **You do not need to run these commands** if you used
the setup script — they are here for reference and for anyone starting from a
blank database.

### 0.1 Register services (20 microservices)

```bash
# CRITICAL tier
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"api-gateway","tier":"CRITICAL","owner":"platform-team","type":"INTERNAL"}'
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"payment-service","tier":"CRITICAL","owner":"payments-team","type":"INTERNAL"}'
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"user-service","tier":"CRITICAL","owner":"identity-team","type":"INTERNAL"}'
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"order-service","tier":"CRITICAL","owner":"orders-team","type":"INTERNAL"}'
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"external-payment-api","tier":"CRITICAL","owner":"external","type":"EXTERNAL"}'
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"postgres-main","tier":"CRITICAL","owner":"platform-team","type":"DATASTORE"}'
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"auth-service","tier":"CRITICAL","owner":"identity-team","type":"INTERNAL"}'

# IMPORTANT tier
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"checkout-service","tier":"IMPORTANT","owner":"payments-team","type":"INTERNAL"}'
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"inventory-service","tier":"IMPORTANT","owner":"inventory-team","type":"INTERNAL"}'
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"search-service","tier":"IMPORTANT","owner":"search-team","type":"INTERNAL"}'
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"shipping-service","tier":"IMPORTANT","owner":"logistics-team","type":"INTERNAL"}'
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"external-shipping-api","tier":"IMPORTANT","owner":"external","type":"EXTERNAL"}'
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"redis-cache","tier":"IMPORTANT","owner":"platform-team","type":"DATASTORE"}'
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"elasticsearch","tier":"IMPORTANT","owner":"platform-team","type":"DATASTORE"}'
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"cdn-service","tier":"IMPORTANT","owner":"platform-team","type":"INTERNAL"}'
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"catalog-service","tier":"IMPORTANT","owner":"catalog-team","type":"INTERNAL"}'

# STANDARD tier
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"notification-service","tier":"STANDARD","owner":"comms-team","type":"INTERNAL"}'
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"recommendation-engine","tier":"STANDARD","owner":"ml-team","type":"INTERNAL"}'
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"analytics-service","tier":"STANDARD","owner":"data-team","type":"INTERNAL"}'
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" -d '{"service_name":"email-provider","tier":"STANDARD","owner":"external","type":"EXTERNAL"}'
```

### 0.2 Ingest dependencies (28 edges)

The IDs below assume the services were created in the order above (api-gateway=1,
payment-service=2, ...). If your IDs differ, adjust accordingly.

```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services/dependencies" -d '{
  "dependencies": [
    {"from_id":1, "to_id":8,  "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":1, "to_id":3,  "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":1, "to_id":10, "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":1, "to_id":15, "call_type":"SYNC",  "criticality":"SOFT"},
    {"from_id":1, "to_id":7,  "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":1, "to_id":16, "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":8, "to_id":2,  "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":8, "to_id":9,  "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":8, "to_id":17, "call_type":"ASYNC", "criticality":"SOFT"},
    {"from_id":8, "to_id":4,  "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":2, "to_id":5,  "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":2, "to_id":6,  "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":9, "to_id":6,  "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":9, "to_id":13, "call_type":"SYNC",  "criticality":"SOFT"},
    {"from_id":3, "to_id":6,  "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":3, "to_id":13, "call_type":"SYNC",  "criticality":"SOFT"},
    {"from_id":4, "to_id":6,  "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":10,"to_id":14, "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":10,"to_id":16, "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":18,"to_id":3,  "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":18,"to_id":16, "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":4, "to_id":11, "call_type":"ASYNC", "criticality":"SOFT"},
    {"from_id":11,"to_id":12, "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":17,"to_id":20, "call_type":"ASYNC", "criticality":"HARD"},
    {"from_id":7, "to_id":6,  "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":7, "to_id":13, "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":19,"to_id":6,  "call_type":"SYNC",  "criticality":"HARD"},
    {"from_id":16,"to_id":6,  "call_type":"SYNC",  "criticality":"HARD"}
  ]
}'
```

### 0.3 Run the recommendation pipeline

This generates SLO recommendations for all services. Takes ~30-60s with LLM
calls, or ~2s with template fallback (no Azure OpenAI credentials).

```bash
call -X POST -H "$API_KEY" "$BASE/pipeline/run"
```
**Expected:** HTTP 200 — `{"status": "completed", "services_processed": 20}`

After this step, the database has services, dependencies, 30 days of synthetic
metrics, knowledge chunks, and recommendations for every service. All tests
below can now be executed.

---

## 1. Authentication

### 1.1 Valid API key returns 200
```bash
call -H "$API_KEY" "$BASE/services?page_size=1"
```
**Expected:** HTTP 200 — JSON with `services` array

### 1.2 Missing API key returns 422
```bash
call "$BASE/services"
```
**Expected:** HTTP 422 — `"Field required"` (FastAPI rejects before auth check)

### 1.3 Wrong API key returns 401
```bash
call -H "X-API-Key: wrong-key" "$BASE/services"
```
**Expected:** HTTP 401 — `"Invalid API key"`

---

## 2. Services API

### 2.1 List all services (20 seeded)
```bash
call -H "$API_KEY" "$BASE/services?page_size=25"
```
**Expected:** HTTP 200 — `pagination.total` = 20, `services` array with 20 entries

### 2.2 Filter by tier
```bash
call -H "$API_KEY" "$BASE/services?tier=CRITICAL"
```
**Expected:** HTTP 200 — Only CRITICAL-tier services: api-gateway, auth-service, external-payment-api, order-service, payment-service, postgres-main, user-service

### 2.3 Filter by owner
```bash
call -H "$API_KEY" "$BASE/services?owner=payments-team"
```
**Expected:** HTTP 200 — 2 services: checkout-service, payment-service

### 2.4 Filter by type
```bash
call -H "$API_KEY" "$BASE/services?type=EXTERNAL"
```
**Expected:** HTTP 200 — 3 services: external-payment-api, external-shipping-api, email-provider

### 2.5 Pagination (page 1)
```bash
call -H "$API_KEY" "$BASE/services?page=1&page_size=5"
```
**Expected:** HTTP 200 — `services` has 5 items, `pagination`: `{"page": 1, "page_size": 5, "total": 20}`

### 2.6 Pagination (page 2)
```bash
call -H "$API_KEY" "$BASE/services?page=2&page_size=5"
```
**Expected:** HTTP 200 — `services` has 5 different items, `pagination.page` = 2

### 2.7 Register a new service
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" \
  -d '{"service_name":"test-service","tier":"STANDARD","owner":"test-team","type":"INTERNAL"}'
```
**Expected:** HTTP 201 — `service_name`: "test-service", `tier`: "STANDARD", note the returned `id`

### 2.8 Upsert (update existing service)
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" \
  -d '{"service_name":"test-service","tier":"IMPORTANT","owner":"test-team","type":"INTERNAL"}'
```
**Expected:** HTTP 201 — Same `id` as 2.7 (not a new row), `tier` updated to "IMPORTANT"

---

## 3. Dependencies API

### 3.1 Ingest a new dependency
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services/dependencies" \
  -d '{"dependencies":[{"from_id":8,"to_id":15,"call_type":"SYNC","criticality":"SOFT"}]}'
```
**Expected:** HTTP 202 — `dependencies_received`: 1, `invalid_ids`: []

### 3.2 Auto-confirm same-team dependency
```bash
# user-service (identity-team) -> auth-service (identity-team) = same team
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services/dependencies" \
  -d '{"dependencies":[{"from_id":5,"to_id":19,"call_type":"SYNC","criticality":"HARD"}]}'
```
**Expected:** HTTP 202 — `dependencies_received`: 1

Verify it was auto-confirmed:
```bash
call -H "$API_KEY" "$BASE/services/5/dependency-graph?depth=1&direction=downstream"
```
**Expected:** Edge to `to_id: 19` has `status`: "CONFIRMED"

### 3.3 Cross-team dependency starts as PENDING
```bash
# analytics-service (data-team) -> search-service (search-team) = different teams
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services/dependencies" \
  -d '{"dependencies":[{"from_id":11,"to_id":7,"call_type":"SYNC","criticality":"SOFT"}]}'
```
**Expected:** HTTP 202 — `dependencies_received`: 1

Verify it is PENDING:
```bash
call -H "$API_KEY" "$BASE/services/11/dependency-graph?depth=1&direction=downstream"
```
**Expected:** Edge to `to_id: 7` has `status`: "PENDING"

### 3.4 Confirm a cross-team dependency
```bash
call -X PATCH -H "$API_KEY" -H "$CT" "$BASE/services/dependencies" \
  -d '{"from_id":11,"to_id":7}'
```
**Expected:** HTTP 200 — `status`: "CONFIRMED", `confirmed_by`: "search-team"

### 3.5 Invalid service IDs in dependency
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services/dependencies" \
  -d '{"dependencies":[{"from_id":999,"to_id":1,"call_type":"SYNC","criticality":"HARD"}]}'
```
**Expected:** HTTP 202 — `invalid_ids`: [999], `dependencies_received`: 1

### 3.6 Delete a dependency
```bash
call -X DELETE -H "$API_KEY" -H "$CT" "$BASE/services/dependencies" \
  -d '{"from_id":11,"to_id":7}'
```
**Expected:** HTTP 200 — `{"deleted": true, "from_id": 11, "to_id": 7}`

### 3.7 Delete non-existent dependency returns 404
```bash
call -X DELETE -H "$API_KEY" -H "$CT" "$BASE/services/dependencies" \
  -d '{"from_id":11,"to_id":7}'
```
**Expected:** HTTP 404 — `"No dependency from service 11 to service 7"`

---

## 4. Dependency Graph API

### 4.1 Get graph for api-gateway (depth=2)
```bash
call -H "$API_KEY" "$BASE/services/1/dependency-graph?depth=2"
```
**Expected:** HTTP 200
- `root.service_name`: "api-gateway"
- `nodes`: many entries (api-gateway + its deps + their deps)
- `edges`: connections between them
- `analysis.fan_out` >= 6
- `analysis.cycles_detected`: false

### 4.2 Downstream only (depth=1)
```bash
call -H "$API_KEY" "$BASE/services/1/dependency-graph?depth=1&direction=downstream"
```
**Expected:** HTTP 200 — Edges only show api-gateway's direct dependencies: checkout-service(2), user-service(5), search-service(7), cdn-service(18), auth-service(19), catalog-service(20)

### 4.3 Upstream only — who depends on postgres-main?
```bash
call -H "$API_KEY" "$BASE/services/14/dependency-graph?depth=1&direction=upstream"
```
**Expected:** HTTP 200 — Edges show services pointing TO postgres-main: payment-service(3), inventory-service(4), user-service(5), order-service(9), analytics-service(11), auth-service(19), catalog-service(20)

### 4.4 Non-existent service returns 404
```bash
call -H "$API_KEY" "$BASE/services/999/dependency-graph"
```
**Expected:** HTTP 404 — `"Service 999 not found"`

### 4.5 Deep graph with analysis
```bash
call -H "$API_KEY" "$BASE/services/1/dependency-graph?depth=5"
```
**Expected:** HTTP 200
- `analysis.critical_path`: array of service IDs (longest chain from api-gateway)
- `analysis.blast_radius`: 0 (nothing depends on api-gateway)
- `analysis.fan_in`: 0 (no upstream callers)

---

## 5. Pipeline & Recommendations

### 5.1 Run the recommendation pipeline
```bash
call -X POST -H "$API_KEY" "$BASE/pipeline/run"
```
**Expected:** HTTP 200 — `status`: "completed", `services_processed`: 20 (or more if extra services were added). Takes ~30-60s with LLM, ~2s without.

### 5.2 Get recommendation for CRITICAL service (api-gateway)
```bash
call -H "$API_KEY" "$BASE/services/1/slo-recommendations"
```
**Expected:** HTTP 200
- `service_name`: "api-gateway"
- `confidence`: "HIGH", "MEDIUM", or "LOW"
- `recommendation.targets`: 3 entries (AVAILABILITY, ERROR_RATE, P95_LATENCY)
- `constraint_envelope`: min/max bounds for each metric
- `error_budget`: has `projected_consumption_pct`
- `flags`: array (may include INFEASIBLE_TIER, EXTERNAL_DEP_RISK, etc.)
- `explanation`: non-empty string with LLM-generated reasoning
- `data_sources`: array of incident/runbook references

### 5.3 Get recommendation for STANDARD service (recommendation-engine)
```bash
call -H "$API_KEY" "$BASE/services/8/slo-recommendations"
```
**Expected:** HTTP 200
- Availability target between 99.0% and 99.9% (STANDARD tier bounds)
- `constraint_envelope` shows wider ranges than CRITICAL tier

### 5.4 Recommendation for CRITICAL service with external dep (payment-service)
```bash
call -H "$API_KEY" "$BASE/services/3/slo-recommendations"
```
**Expected:** HTTP 200
- `constraint_envelope`: availability min >= 99.9 (CRITICAL tier)
- `flags` may include EXTERNAL_DEP_RISK (depends on external-payment-api)

### 5.5 Recommendation without explanation
```bash
call -H "$API_KEY" "$BASE/services/2/slo-recommendations?include_explanation=false"
```
**Expected:** HTTP 200 — Response does NOT contain `explanation` or `data_sources` keys

### 5.6 No recommendation for unknown service returns 404
```bash
call -H "$API_KEY" "$BASE/services/999/slo-recommendations"
```
**Expected:** HTTP 404 — `"Service 999 not found"`

---

## 6. SLO Actions (Accept/Modify/Reject/Report)

### 6.1 Accept a recommendation
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services/2/slos" \
  -d '{
    "action": "accept",
    "targets": [
      {"metric_type": "AVAILABILITY", "target": 99.5, "unit": "PERCENT"},
      {"metric_type": "P95_LATENCY", "target": 200, "unit": "MS"},
      {"metric_type": "ERROR_RATE", "target": 0.1, "unit": "PERCENT"}
    ],
    "reason": "Aligned with team capacity"
  }'
```
**Expected:** HTTP 200
- `slo_version`: 1 (or next version if re-running)
- `status`: "active"
- `consistency_check.passed`: true

### 6.2 Verify accepted SLO appears in recommendation
```bash
call -H "$API_KEY" "$BASE/services/2/slo-recommendations"
```
**Expected:** HTTP 200 — `current_slo` is non-null with `version`: 1 and `targets` matching what was accepted in 6.1

### 6.3 Modify an SLO (version increments)
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services/2/slos" \
  -d '{
    "action": "modify",
    "targets": [{"metric_type": "AVAILABILITY", "target": 99.6, "unit": "PERCENT"}],
    "reason": "Tightened after dependency improvement"
  }'
```
**Expected:** HTTP 200 — `slo_version`: 2 (incremented from 1)

### 6.4 Reject without reason fails
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services/9/slos" \
  -d '{"action": "reject"}'
```
**Expected:** HTTP 400 — `"Reason required for reject"`

### 6.5 Reject with reason succeeds
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services/9/slos" \
  -d '{"action": "reject", "reason": "Target too aggressive for current infra"}'
```
**Expected:** HTTP 200 — `status`: "reject"

### 6.6 Report action
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services/3/slos" \
  -d '{"action": "report", "reason": "Recommendation seems too loose for payment processing"}'
```
**Expected:** HTTP 200 — `status`: "report"

### 6.7 Invalid action
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services/1/slos" \
  -d '{"action": "invalid_action"}'
```
**Expected:** HTTP 400 — `"Invalid action"`

### 6.8 Non-existent service returns 404
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services/999/slos" \
  -d '{"action": "accept", "targets": [], "reason": "test"}'
```
**Expected:** HTTP 404 — `"Service 999 not found"`

---

## 7. Impact Analysis

### 7.1 Feasible target
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/slos/impact-analysis" \
  -d '{"service_id": 2, "proposed_targets": [{"metric_type": "AVAILABILITY", "target": 99.5, "unit": "PERCENT"}]}'
```
**Expected:** HTTP 200
- `feasibility`: "FEASIBLE"
- `reason`: "Proposed targets are within constraint envelope"
- `affected_services`: list of upstream services

### 7.2 Infeasible target (exceeds dependency ceiling)
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/slos/impact-analysis" \
  -d '{"service_id": 2, "proposed_targets": [{"metric_type": "AVAILABILITY", "target": 99.99, "unit": "PERCENT"}]}'
```
**Expected:** HTTP 200
- `feasibility`: "INFEASIBLE"
- `reason`: explains that 99.99% exceeds the dependency ceiling

### 7.3 Shows dependency bottlenecks for external deps
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/slos/impact-analysis" \
  -d '{"service_id": 3, "proposed_targets": [{"metric_type": "AVAILABILITY", "target": 99.95, "unit": "PERCENT"}]}'
```
**Expected:** HTTP 200 — `dependency_bottlenecks` includes external-payment-api (id=12) with `constraint`: "External SLA limits this service"

### 7.4 Blast radius for a core datastore
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/slos/impact-analysis" \
  -d '{"service_id": 14, "proposed_targets": [{"metric_type": "AVAILABILITY", "target": 99.99, "unit": "PERCENT"}]}'
```
**Expected:** HTTP 200 — `affected_services` is large (postgres-main is depended on by 7 services, plus their upstreams transitively)

### 7.5 Non-existent service returns 404
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/slos/impact-analysis" \
  -d '{"service_id": 999, "proposed_targets": []}'
```
**Expected:** HTTP 404 — `"Service 999 not found"`

---

## 8. Audit Log

*Run these after completing Section 6 (SLO Actions).*

### 8.1 View all audit entries
```bash
call -H "$API_KEY" "$BASE/recommendations/audit-log"
```
**Expected:** HTTP 200
- `pagination.total` >= 4
- `entries` includes actions: "accept", "modify", "reject", "report"
- Each entry has: `timestamp`, `service_id`, `service_name`, `action`, `actor`, `reason`

### 8.2 Filter by service_id
```bash
call -H "$API_KEY" "$BASE/recommendations/audit-log?service_id=2"
```
**Expected:** HTTP 200 — 2 entries (accept from 6.1, modify from 6.3), both with `service_name`: "checkout-service"

### 8.3 Filter by action
```bash
call -H "$API_KEY" "$BASE/recommendations/audit-log?action=reject"
```
**Expected:** HTTP 200 — 1 entry with `service_id`: 9, `reason`: "Target too aggressive for current infra"

### 8.4 Filter by multiple actions
```bash
call -H "$API_KEY" "$BASE/recommendations/audit-log?action=accept,modify"
```
**Expected:** HTTP 200 — entries with action "accept" or "modify" only

### 8.5 Audit log captures before/after SLO snapshots
```bash
call -H "$API_KEY" "$BASE/recommendations/audit-log?service_id=2"
```
**Expected:** HTTP 200 — The "modify" entry has:
- `slo_before`: previous SLO targets (from the accept)
- `slo_after`: new target with availability 99.6

### 8.6 Pagination
```bash
call -H "$API_KEY" "$BASE/recommendations/audit-log?page_size=2&page=1"
```
**Expected:** HTTP 200 — `entries` has 2 items, `pagination`: `{page: 1, page_size: 2, total: N}`

---

## 9. End-to-End Workflow

Full lifecycle: register -> dependencies -> graph -> pipeline -> review -> impact -> accept -> audit.

### Step 1: Register a new service
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services" \
  -d '{"service_name":"billing-service","tier":"CRITICAL","owner":"payments-team","type":"INTERNAL"}'
```
**Expected:** HTTP 201 — New service with `service_name`: "billing-service". Note the `id`.

### Step 2: Capture the billing service ID
```bash
BILLING_ID=$(curl -s -H "$API_KEY" "$BASE/services?owner=payments-team" \
  | jq '[.services[] | select(.service_name=="billing-service")][0].id')
echo "Billing service ID: $BILLING_ID"
```

### Step 3: Add dependencies
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services/dependencies" \
  -d "{\"dependencies\":[
    {\"from_id\":$BILLING_ID,\"to_id\":3,\"call_type\":\"SYNC\",\"criticality\":\"HARD\"},
    {\"from_id\":$BILLING_ID,\"to_id\":14,\"call_type\":\"SYNC\",\"criticality\":\"HARD\"}
  ]}"
```
**Expected:** HTTP 202
- `dependencies_received`: 2
- Edge to payment-service(3): auto-confirmed (same owner: payments-team)
- Edge to postgres-main(14): PENDING (different owner: platform-team)

### Step 4: View the dependency graph
```bash
call -H "$API_KEY" "$BASE/services/$BILLING_ID/dependency-graph?depth=2"
```
**Expected:** HTTP 200
- `nodes` includes billing-service, payment-service, postgres-main, and their transitive deps (external-payment-api, etc.)
- `analysis.fan_out`: 2

### Step 5: Run the pipeline
```bash
call -X POST -H "$API_KEY" "$BASE/pipeline/run"
```
**Expected:** HTTP 200 — `services_processed` includes the new billing-service

### Step 6: Review the recommendation
```bash
call -H "$API_KEY" "$BASE/services/$BILLING_ID/slo-recommendations"
```
**Expected:** HTTP 200
- CRITICAL-tier targets (availability >= 99.9%)
- `explanation` references dependencies
- `data_sources` may list relevant incidents

### Step 7: Check impact before accepting
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/slos/impact-analysis" \
  -d "{\"service_id\":$BILLING_ID,\"proposed_targets\":[{\"metric_type\":\"AVAILABILITY\",\"target\":99.95,\"unit\":\"PERCENT\"}]}"
```
**Expected:** HTTP 200 — Feasibility assessment with `dependency_bottlenecks` (may include external-payment-api via payment-service)

### Step 8: Accept the recommendation
```bash
call -X POST -H "$API_KEY" -H "$CT" "$BASE/services/$BILLING_ID/slos" \
  -d '{"action":"accept","targets":[{"metric_type":"AVAILABILITY","target":99.9,"unit":"PERCENT"},{"metric_type":"P95_LATENCY","target":200,"unit":"MS"},{"metric_type":"ERROR_RATE","target":0.05,"unit":"PERCENT"}],"reason":"Aligned with payment SLOs"}'
```
**Expected:** HTTP 200 — `slo_version`: 1, `status`: "active"

### Step 9: Verify in audit log
```bash
call -H "$API_KEY" "$BASE/recommendations/audit-log?service_id=$BILLING_ID"
```
**Expected:** HTTP 200 — 1 entry with `action`: "accept", `reason`: "Aligned with payment SLOs"

---

## Cleanup (optional)

```bash
# Remove test dependencies created during testing
curl -s -X DELETE -H "$API_KEY" -H "$CT" "$BASE/services/dependencies" \
  -d "{\"from_id\":$BILLING_ID,\"to_id\":3}" | jq .
curl -s -X DELETE -H "$API_KEY" -H "$CT" "$BASE/services/dependencies" \
  -d "{\"from_id\":$BILLING_ID,\"to_id\":14}" | jq .
curl -s -X DELETE -H "$API_KEY" -H "$CT" "$BASE/services/dependencies" \
  -d '{"from_id":8,"to_id":15}' | jq .
```
