"""FastAPI app: /health, /rag/search, /agent/run, /predict, /agent/incidents."""
from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel, Field

from .agent import Agent
from .llm import get_llm_provider, mode_label
from .predict import DeliveryFeatures, score_delivery
from .rag import default_retriever
from .store import store

app = FastAPI(title="logistics-ops-ai-agent", version="0.1.0")
_retriever = default_retriever()
_agent = Agent(_retriever, store)


class RagSearchRequest(BaseModel):
    query: str
    top_k: int = Field(default=3, ge=1, le=10)


class AgentRunRequest(BaseModel):
    query: str = "delivery delay"
    delivery_id: str | None = None
    severity: str = "LOW"


class PredictRequest(BaseModel):
    distance_km: float = 100.0
    route_congestion: float = 0.0
    weather_bad: int = 0
    prior_delays: int = 0
    peak_hour: int = 0
    vehicle_age_years: float = 3.0


@app.get("/health")
def health():
    provider = get_llm_provider()
    return {
        "status": "ok",
        "mode": mode_label(provider),
        "llm": provider.name,
        "runbooks_chunks": len(_retriever.chunks),
        "runbooks": sorted({c.runbook_id for c in _retriever.chunks}),
        "embeddings_available": _retriever.embedding_provider is not None,
        "incidents": len(store.list()),
    }


@app.post("/rag/search")
def rag_search(req: RagSearchRequest):
    results = _retriever.search(req.query, top_k=req.top_k)
    return {"query": req.query, "results": [
        {"runbook_id": c.runbook_id, "section": c.section, "excerpt": c.excerpt, "score": c.score}
        for c in results]}


@app.post("/agent/run")
def agent_run(req: AgentRunRequest):
    result = _agent.run(req.query, delivery_id=req.delivery_id, severity=req.severity)
    return {
        "answer": result.answer, "mode": result.mode, "risk": result.risk,
        "decision": result.decision, "incident_id": result.incident_id,
        "notification": result.notification, "citations": result.citations,
        "trace": result.trace,
    }


@app.post("/predict")
def predict(req: PredictRequest):
    risk = score_delivery(DeliveryFeatures(**req.model_dump()))
    return {"probability": risk.probability, "risk_level": risk.risk_level,
            "factors": risk.factors, "weights_used": risk.weights_used,
            "note": "Heuristic demo scorer, not the full ML model."}


@app.get("/agent/incidents")
def list_incidents():
    return {"incidents": [
        {"id": i.id, "delivery_id": i.delivery_id, "title": i.title,
         "severity": i.severity, "summary": i.summary, "citations": i.citations}
        for i in store.list()]}
