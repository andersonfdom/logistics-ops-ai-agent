"""Transparent agent layer.

No hidden magic: the agent is an explicit, ordered tool-calling loop.
Every step is logged in the trace, with the tool name, its input,
the reasoning, and — for retrieval — the exact citations returned.
The agent NEVER invents a runbook citation: citations in the final
answer come only from ``search_runbooks`` results.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .llm import DeterministicProvider, get_llm_provider, mode_label
from .predict import DeliveryFeatures, score_delivery
from .rag import Citation, Retriever
from .rules import RuleConfig, evaluate_rules
from .store import SAMPLE_DELIVERIES, IncidentStore


@dataclass
class TraceStep:
    step: int
    tool: str
    input: dict
    reasoning: str
    output: dict
    citations: list[dict] = field(default_factory=list)


@dataclass
class AgentResult:
    answer: str
    mode: str
    risk: dict
    decision: dict
    incident_id: str | None
    notification: str
    citations: list[dict]
    trace: list[dict]


class Agent:
    def __init__(self, retriever: Retriever, incident_store: IncidentStore | None = None):
        self.retriever = retriever
        self.store = incident_store or IncidentStore()
        self.llm = get_llm_provider()
        self._trace: list[TraceStep] = []

    # -- tools ---------------------------------------------------------
    def _log(self, tool, input_data, reasoning, output, citations=None):
        self._trace.append(TraceStep(
            step=len(self._trace) + 1, tool=tool, input=input_data,
            reasoning=reasoning, output=output, citations=citations or [],
        ))

    def tool_get_delivery(self, delivery_id: str) -> dict:
        delivery = SAMPLE_DELIVERIES.get(delivery_id)
        out = {"found": delivery is not None, "delivery": delivery}
        self._log("get_delivery", {"delivery_id": delivery_id},
                  "Need the delivery record before scoring risk.", out)
        return out

    def tool_check_delivery_risk(self, delivery: dict) -> dict:
        features = DeliveryFeatures(
            distance_km=delivery.get("distance_km", 100),
            route_congestion=delivery.get("route_congestion", 0),
            weather_bad=delivery.get("weather_bad", 0),
            prior_delays=delivery.get("prior_delays", 0),
            peak_hour=delivery.get("peak_hour", 0),
            vehicle_age_years=delivery.get("vehicle_age_years", 3),
        )
        risk = score_delivery(features)
        out = {"probability": risk.probability, "risk_level": risk.risk_level, "factors": risk.factors}
        self._log("check_delivery_risk", {"delivery_id": delivery.get("delivery_id")},
                  "Score delay risk from delivery features with the documented heuristic.", out)
        return out

    def tool_search_runbooks(self, query: str, top_k: int = 3) -> list[Citation]:
        results = self.retriever.search(query, top_k=top_k)
        cites = [{"runbook_id": c.runbook_id, "section": c.section, "excerpt": c.excerpt, "score": c.score} for c in results]
        self._log("search_runbooks", {"query": query, "top_k": top_k},
                  "Retrieve the runbooks relevant to the risk factors; citations come only from here.", {"count": len(results)}, cites)
        return results

    def tool_propose_action_plan(self, citations: list[Citation], risk: dict) -> dict:
        steps = []
        for c in citations:
            steps.append(f"[{c.runbook_id} / {c.section}] {c.excerpt[:160]}")
        out = {"steps": steps, "risk_level": risk.get("risk_level")}
        self._log("propose_action_plan", {"citation_count": len(citations)},
                  "Build the plan only from retrieved runbook excerpts, not from memory.", out, [
                      {"runbook_id": c.runbook_id, "section": c.section} for c in citations])
        return out

    def tool_create_incident_draft(self, delivery_id, title, severity, summary, citations) -> dict:
        draft = self.store.create(delivery_id, title, severity, summary, citations)
        out = {"incident_id": draft.id, "title": title, "severity": severity}
        self._log("create_incident_draft", {"delivery_id": delivery_id, "severity": severity},
                  "Automation rule triggered: draft an incident for a human to review.", out, citations)
        return out

    # -- main loop -----------------------------------------------------
    def run(self, query: str, delivery_id: str | None = None, severity: str = "LOW") -> AgentResult:
        self._trace = []
        delivery = None
        risk = {"probability": 0.0, "risk_level": "LOW", "factors": []}
        if delivery_id:
            got = self.tool_get_delivery(delivery_id)
            delivery = got["delivery"]
            if delivery:
                risk = self.tool_check_delivery_risk(delivery)

        search_query = query or "delivery delay"
        if delivery and risk["factors"]:
            search_query = f"{search_query} {' '.join(risk['factors'])}"
        citations = self.tool_search_runbooks(search_query)
        cite_dicts = [{"runbook_id": c.runbook_id, "section": c.section, "excerpt": c.excerpt, "score": c.score} for c in citations]
        plan = self.tool_propose_action_plan(citations, risk)

        decision = evaluate_rules(risk["probability"], severity, RuleConfig())
        incident_id = None
        if decision.create_incident:
            sev = "HIGH" if risk["probability"] >= 0.65 or severity == "HIGH" else "MEDIUM"
            created = self.tool_create_incident_draft(
                delivery_id, f"Delivery risk {risk['risk_level']} for {delivery_id or 'unknown'}",
                sev, "; ".join(plan["steps"][:2]) or "See retrieved runbooks.", cite_dicts)
            incident_id = created["incident_id"]

        mode = mode_label(self.llm)
        # Extractive answer: only retrieved text + computed risk, never invented.
        lines = [
            f"Mode: {mode} (no LLM by default).",
            f"Delivery risk: {risk['probability']:.2f} ({risk['risk_level']}). Factors: {', '.join(risk['factors'])}.",
            "Action plan (from retrieved runbooks):",
        ]
        for step in plan["steps"]:
            lines.append(f"- {step}")
        if incident_id:
            lines.append(f"Incident draft created: {incident_id}. Escalation needed: {decision.escalate}.")
        if decision.notification:
            lines.append(f"Notification: {decision.notification}")
        if not citations:
            lines.append("No runbook matched this query; no citation was invented.")
        answer = "\n".join(lines)
        # Deterministic provider returns the extractive text unchanged.
        if isinstance(self.llm, DeterministicProvider):
            answer = self.llm.complete(answer)

        return AgentResult(
            answer=answer, mode=mode, risk=risk,
            decision={"create_incident": decision.create_incident, "notify_customer": decision.notify_customer,
                      "escalate": decision.escalate, "reasons": decision.reasons},
            incident_id=incident_id, notification=decision.notification,
            citations=cite_dicts,
            trace=[{"step": t.step, "tool": t.tool, "input": t.input, "reasoning": t.reasoning,
                    "output": t.output, "citations": t.citations} for t in self._trace],
        )
