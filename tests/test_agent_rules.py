import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agent import Agent
from app.predict import DeliveryFeatures, score_delivery
from app.rag import default_retriever
from app.rules import RuleConfig, evaluate_rules
from app.store import IncidentStore


def test_predict_high_risk_delivery():
    risk = score_delivery(DeliveryFeatures(distance_km=380, route_congestion=0.8, weather_bad=1, prior_delays=2, peak_hour=1, vehicle_age_years=6))
    assert risk.probability >= 0.65
    assert risk.risk_level == "HIGH"


def test_predict_low_risk_delivery():
    risk = score_delivery(DeliveryFeatures(distance_km=95, route_congestion=0.2, weather_bad=0, prior_delays=0, peak_hour=0, vehicle_age_years=2))
    assert risk.probability < 0.35
    assert risk.risk_level == "LOW"


def test_rules_threshold_boundaries():
    cfg = RuleConfig()
    # Exactly at threshold -> incident + escalate
    d = evaluate_rules(0.65, "LOW", cfg)
    assert d.create_incident and d.escalate and d.notify_customer
    # Just below threshold, in MEDIUM band -> notify only
    d = evaluate_rules(0.64, "LOW", cfg)
    assert not d.create_incident and d.notify_customer and not d.escalate
    # Below medium -> monitor only
    d = evaluate_rules(0.34, "LOW", cfg)
    assert not d.create_incident and not d.notify_customer and not d.escalate
    # HIGH severity overrides low probability
    d = evaluate_rules(0.10, "HIGH", cfg)
    assert d.create_incident and d.escalate


def test_agent_trace_and_citations_are_real():
    agent = Agent(default_retriever(), IncidentStore())
    result = agent.run("delivery delay", delivery_id="DEL-1001")
    tools = [t["tool"] for t in result.trace]
    assert tools == ["get_delivery", "check_delivery_risk", "search_runbooks", "propose_action_plan", "create_incident_draft"]
    assert result.incident_id is not None
    assert result.citations
    # Every citation in the answer must come from retrieval (trace).
    trace_cites = {c["runbook_id"] for t in result.trace for c in t["citations"]}
    assert {c["runbook_id"] for c in result.citations} <= trace_cites
    assert "extractive/no-LLM" in result.mode


def test_agent_low_risk_creates_no_incident():
    agent = Agent(default_retriever(), IncidentStore())
    result = agent.run("delivery delay", delivery_id="DEL-1002")
    assert result.incident_id is None
    assert result.risk["risk_level"] == "LOW"


def test_agent_no_llm_fallback_label():
    import os
    assert "LLM_API_KEY" not in os.environ or not os.environ["LLM_API_KEY"]
    agent = Agent(default_retriever(), IncidentStore())
    result = agent.run("Kafka consumer lag")
    assert result.mode == "extractive/no-LLM"
    assert "no LLM" in result.answer
