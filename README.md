# logistics-ops-ai-agent

An AI operations agent for logistics — built as a practical portfolio
project to prove RAG + AI agent + automation skills for a Java Senior /
AI Engineer pivot.

It unifies three existing projects by Anderson Fernando Domingos
(github.com/andersonfdom):

| Existing project | What it proves | How it connects here |
|---|---|---|
| `enterprise-rag-platform` | FastAPI, BM25-style + hybrid TF-IDF retrieval over runbooks, extractive `/ask` with citations, Hit@1 1.0 on 8 questions | The RAG layer here: same idea, extended to 8 runbooks, with a pluggable dense-embedding provider |
| `delivery-delay-prediction` | scikit-learn HistGradientBoosting, temporal validation, ROC-AUC 0.8395, FastAPI `/predict` | The risk idea here — but as a small, transparent heuristic scorer (documented weights), NOT a copy of the ML model |
| `logistics-operations-api` | Java 21 / Spring Boot 4, delivery tracking + incidents, Docker | The domain here: deliveries, incidents, and operations — re-implemented in Python/FastAPI as the agent's tools |


## Recruiter snapshot

- **Role fit:** AI Engineer / Senior Software Engineer moving into applied AI.
- **Proof in this repo:** Python/FastAPI, RAG over runbooks with citations, transparent agent trace, automation rules, deterministic/no-LLM default and optional LLM provider.
- **Measured locally:** 15 tests; Hit@1 1.00 and Recall@3 1.00 on 8 fixed questions.
- **Honest scope:** synthetic data, heuristic risk scorer, in-memory incident drafts; not presented as production ML or as employment experience.

## Problem

A logistics operator gets a late delivery, a Kafka lag alert, or a
crashing pod — and has to decide, in minutes, what the risk is, which
runbook applies, and what to do next. This agent does that loop
transparently: check risk → retrieve the runbook → propose a plan →
automate the incident draft, notification, and escalation.

## Architecture

```
                ┌─────────────────────────┐
  POST /agent/run │   Agent (app/agent.py)  │
  POST /predict   │  get_delivery → check_  │
  POST /rag/search│  delivery_risk → search │
  GET  /health    │  _runbooks → propose_   │
                │  action_plan → [rules]  │
                └──────┬──────────┬───────┘
                       │          │
        ┌──────────────┘          └──────────────┐
        ▼                                        ▼
┌──────────────────┐                  ┌──────────────────┐
│ RAG (app/rag.py) │                  │ Rules (app/rules)│
│ TF-IDF hybrid    │                  │ p >= 0.65 →      │
│ (default, offline│                  │ incident + notify│
│ ) + optional     │                  │ + escalate       │
│ sentence-        │                  │ HIGH severity →  │
│ transformers     │                  │ incident +       │
│ Citations:       │                  │ escalate         │
│ runbook, section,│                  │ 0.35–0.65 →      │
│ excerpt, score   │                  │ notify only      │
└──────────────────┘                  └──────────────────┘
        │                                        │
        ▼                                        ▼
┌──────────────────┐                  ┌──────────────────┐
│ data/runbooks/   │                  │ IncidentStore    │
│ 8 original sample│                  │ (in-memory)      │
│ runbooks         │                  │ GET /agent/      │
│                  │                  │ incidents        │
└──────────────────┘                  └──────────────────┘

LLM layer (app/llm.py): deterministic/extractive by default.
Optional OpenAI-compatible provider via LLM_API_KEY / LLM_BASE_URL /
LLM_MODEL env vars only. No key = no LLM, and responses say so.
```

## How to run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

pytest -q
python -m scripts.evaluate

uvicorn app.main:app --port 8000
```

Requires Python 3.11+. No paid LLM key, no database, no network
(except the optional LLM provider).

## Example calls

Health:

```bash
curl localhost:8000/health
```

Expected (abridged):

```json
{"status": "ok", "mode": "extractive/no-LLM", "llm": "deterministic-extractive",
 "runbooks_chunks": 40, "embeddings_available": false, "incidents": 0}
```

Risk prediction:

```bash
curl -X POST localhost:8000/predict -H 'Content-Type: application/json' \
  -d '{"distance_km":380,"route_congestion":0.8,"weather_bad":1,"prior_delays":2,"peak_hour":1,"vehicle_age_years":6}'
```

Expected:

```json
{"probability": 0.9364, "risk_level": "HIGH",
 "factors": ["route_congestion=0.8", "bad_weather", "prior_delays=2", "peak_hour", "long_distance_km=380"],
 "note": "Heuristic demo scorer, not the full ML model."}
```

RAG search:

```bash
curl -X POST localhost:8000/rag/search -H 'Content-Type: application/json' \
  -d '{"query": "Kafka consumer lag is growing", "top_k": 2}'
```

Expected top result: `rb-02-kafka-lag`, section `Immediate actions`,
score about `0.58`, with an excerpt — a real citation, never invented.

Agent run (high-risk sample delivery `DEL-1001`):

```bash
curl -X POST localhost:8000/agent/run -H 'Content-Type: application/json' \
  -d '{"query": "delivery delay", "delivery_id": "DEL-1001"}'
```

Expected (abridged): risk `0.9364 (HIGH)`, decision
`create_incident: true, escalate: true`, `incident_id: "INC-0001"`,
citations from `rb-01-delivery-delay`, and a `trace` with the exact
tool order:
`get_delivery → check_delivery_risk → search_runbooks → propose_action_plan → create_incident_draft`.

List incident drafts:

```bash
curl localhost:8000/agent/incidents
```

## Tests and evaluation

```bash
pytest -q            # 15 tests: retrieval citations, agent trace,
                     # automation threshold boundaries, API, no-LLM fallback
python -m scripts.evaluate
```

Evaluation result on this build:

```
Hit@1: 8/8 = 1.00
Recall@3: 8/8 = 1.00
Agent scenario: DEL-1001 — PASS
  tools: get_delivery, check_delivery_risk, search_runbooks,
         propose_action_plan, create_incident_draft
  risk: 0.9364 HIGH, incident INC-0001, escalate: True
```

## Limitations

- Synthetic data only. Deliveries, runbooks, and customers are invented
  samples; no real company data.
- The `/predict` scorer is a documented heuristic, not the trained
  HistGradientBoosting model from `delivery-delay-prediction`.
- No LLM by default. Answers are extractive, from retrieved runbook
  text plus computed risk.
- In-memory storage only. Incident drafts disappear on restart.
- No auth, no Postgres, no Kafka, no vector DB, no reranker yet.

## Next steps for production

1. Postgres for incidents and deliveries; Kafka for delivery events.
2. Real vector DB (pgvector / Qdrant) + a reranker, keeping TF-IDF as fallback.
3. Auth (OAuth / API keys) and audit logging of every agent action.
4. Observability: metrics, tracing, and alerting on rule triggers.
5. A Java / Spring Boot port of the agent service, reusing the same
   runbooks, rules, and evaluation questions — the natural next proof
   point for a Java Senior profile.
6. Human approval before any incident is sent to a customer or an
   external system (drafts today are drafts on purpose).


## Interview pitch

> This is an AI operations agent for logistics. It checks delivery risk, retrieves the relevant runbook with RAG and citations, proposes an action plan and creates an incident draft only when rules require it. I kept the default deterministic and extractive, so answers are traceable to sources; an LLM provider is optional. Evaluation uses fixed questions, with Hit@1 and Recall@3 at 1.00 on that small set.

**Como apresento em português:** “Esse agente verifica risco, busca o runbook com RAG e citação, propõe plano e só cria rascunho de incidente quando a regra manda. Sem LLM por padrão, para a resposta ser rastreável. Python/FastAPI/RAG aqui são prova de projeto público, não cargo anterior.”

## License

MIT — see `LICENSE`.
