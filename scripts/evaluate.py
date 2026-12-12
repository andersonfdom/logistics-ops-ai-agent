"""Evaluation: fixed RAG questions (Hit@1 / Recall@3) + an agent scenario.

Run:  python -m scripts.evaluate   (from the project root)
All data is synthetic. Expected runbooks are defined here, not in the
retriever, so the metric cannot be gamed by the retrieval code.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agent import Agent
from app.rag import default_retriever
from app.store import IncidentStore

QUESTIONS = [
    ("Kafka consumer lag is growing and messages are ageing", "rb-02-kafka-lag"),
    ("Kubernetes pod keeps restarting with CrashLoopBackOff", "rb-03-k8s-crashloop"),
    ("Database primary is unreachable and connections time out", "rb-04-db-failover"),
    ("Payment requests time out and orders stay pending", "rb-05-payment-timeout"),
    ("Cache hit rate dropped and the database is overloaded", "rb-06-cache-stampede"),
    ("Multiple deliveries on the same route are late with traffic congestion", "rb-07-route-congestion"),
    ("Errors spiked after a release and we need to roll back the deployment", "rb-08-deployment-rollback"),
    ("Delivery ETA slipped by more than 60 minutes", "rb-01-delivery-delay"),
]


def main() -> int:
    retriever = default_retriever()
    hit1 = recall3 = 0
    print("RAG evaluation (8 fixed questions)")
    for question, expected in QUESTIONS:
        results = retriever.search(question, top_k=3)
        ids = [r.runbook_id for r in results]
        h1 = bool(ids) and ids[0] == expected
        r3 = expected in ids
        hit1 += h1
        recall3 += r3
        print(f"  {'PASS' if h1 else 'FAIL'}  expected={expected}  got={ids}")
    print(f"Hit@1: {hit1}/{len(QUESTIONS)} = {hit1 / len(QUESTIONS):.2f}")
    print(f"Recall@3: {recall3}/{len(QUESTIONS)} = {recall3 / len(QUESTIONS):.2f}")

    print("\nAgent scenario: DEL-1001 (high-risk delivery)")
    agent = Agent(retriever, IncidentStore())
    result = agent.run("delivery delay", delivery_id="DEL-1001")
    tools = [t["tool"] for t in result.trace]
    print(f"  tools called: {tools}")
    print(f"  risk: {result.risk}")
    print(f"  incident_id: {result.incident_id}  escalate: {result.decision['escalate']}")
    expected_tools = ["get_delivery", "check_delivery_risk", "search_runbooks", "propose_action_plan", "create_incident_draft"]
    ok = tools == expected_tools and result.incident_id is not None
    print(f"  scenario {'PASS' if ok else 'FAIL'} (expected tools {expected_tools})")
    return 0 if (hit1 == len(QUESTIONS) and ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
