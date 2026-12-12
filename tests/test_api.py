import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient

from app.main import app
from app.store import store

client = TestClient(app)


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["mode"] == "extractive/no-LLM"
    assert len(body["runbooks"]) == 8


def test_rag_search_endpoint():
    resp = client.post("/rag/search", json={"query": "Kafka consumer lag", "top_k": 2})
    assert resp.status_code == 200
    assert resp.json()["results"][0]["runbook_id"] == "rb-02-kafka-lag"


def test_predict_endpoint():
    resp = client.post("/predict", json={"distance_km": 380, "route_congestion": 0.8, "weather_bad": 1, "prior_delays": 2, "peak_hour": 1, "vehicle_age_years": 6})
    assert resp.status_code == 200
    assert resp.json()["risk_level"] == "HIGH"


def test_agent_run_endpoint_and_incidents_list():
    store.clear()
    resp = client.post("/agent/run", json={"query": "delivery delay", "delivery_id": "DEL-1001"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["incident_id"] is not None
    assert len(body["trace"]) >= 4
    listed = client.get("/agent/incidents")
    assert listed.status_code == 200
    assert any(i["id"] == body["incident_id"] for i in listed.json()["incidents"])
