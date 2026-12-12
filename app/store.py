"""In-memory storage for incident drafts and sample deliveries.

Synthetic data only. Nothing here is persisted to disk and nothing
is a real customer or company record.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# Deterministic sample deliveries (synthetic).
SAMPLE_DELIVERIES: dict[str, dict] = {
    "DEL-1001": {
        "delivery_id": "DEL-1001", "route": "Londrina -> Curitiba",
        "distance_km": 380, "route_congestion": 0.8, "weather_bad": 1,
        "prior_delays": 2, "peak_hour": 1, "vehicle_age_years": 6,
        "customer": "ACME Retail (sample)", "status": "in_transit",
    },
    "DEL-1002": {
        "delivery_id": "DEL-1002", "route": "Londrina -> Maringa",
        "distance_km": 95, "route_congestion": 0.2, "weather_bad": 0,
        "prior_delays": 0, "peak_hour": 0, "vehicle_age_years": 2,
        "customer": "Beta Foods (sample)", "status": "in_transit",
    },
    "DEL-1003": {
        "delivery_id": "DEL-1003", "route": "Londrina -> Sao Paulo",
        "distance_km": 540, "route_congestion": 0.6, "weather_bad": 0,
        "prior_delays": 1, "peak_hour": 1, "vehicle_age_years": 4,
        "customer": "Gamma Pharma (sample)", "status": "in_transit",
    },
}


@dataclass
class IncidentDraft:
    id: str
    delivery_id: str | None
    title: str
    severity: str
    summary: str
    citations: list[dict] = field(default_factory=list)


class IncidentStore:
    def __init__(self):
        self._incidents: list[IncidentDraft] = []
        self._counter = 0

    def create(self, delivery_id, title, severity, summary, citations) -> IncidentDraft:
        self._counter += 1
        draft = IncidentDraft(f"INC-{self._counter:04d}", delivery_id, title, severity, summary, citations)
        self._incidents.append(draft)
        return draft

    def list(self) -> list[IncidentDraft]:
        return list(self._incidents)

    def clear(self) -> None:
        self._incidents.clear()
        self._counter = 0


# Process-wide store used by the API; tests use fresh stores.
store = IncidentStore()
