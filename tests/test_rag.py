import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.rag import default_retriever


def test_retrieval_returns_citations_with_runbook_section_excerpt():
    r = default_retriever()
    results = r.search("Kafka consumer lag is growing", top_k=3)
    assert results
    top = results[0]
    assert top.runbook_id == "rb-02-kafka-lag"
    assert top.section
    assert top.excerpt
    assert top.score > 0


def test_retrieval_kafka_vs_kubernetes_are_distinct():
    r = default_retriever()
    assert r.search("CrashLoopBackOff pod restarting", top_k=1)[0].runbook_id == "rb-03-k8s-crashloop"
    assert r.search("database failover primary unreachable", top_k=1)[0].runbook_id == "rb-04-db-failover"


def test_retrieval_payment_and_cache():
    r = default_retriever()
    assert r.search("payment timeout duplicate charge", top_k=1)[0].runbook_id == "rb-05-payment-timeout"
    assert r.search("cache stampede database overloaded", top_k=1)[0].runbook_id == "rb-06-cache-stampede"


def test_retrieval_empty_query_returns_no_citations():
    r = default_retriever()
    assert r.search("", top_k=3) == []
    assert r.search("the and of", top_k=3) == []


def test_no_dense_provider_by_default():
    r = default_retriever()
    assert r.embedding_provider is None
    assert r.search("delivery delay", top_k=2)
