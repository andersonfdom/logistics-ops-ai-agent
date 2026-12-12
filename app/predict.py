"""Transparent heuristic delivery-risk scorer (demo only).

This is NOT the full ML model from delivery-delay-prediction
(HistGradientBoosting, ROC-AUC 0.8395). It is a small, documented
linear scorer so the agent can run offline with no model file.
Weights are explicit and auditable; see README for the rationale.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

# Documented weights (log-odds contributions). Positive = more delay risk.
WEIGHTS = {
    "intercept": -1.60,
    "distance_km_per_100": 0.35,   # +0.35 per 100 km
    "route_congestion": 0.90,      # 0..1 scale
    "weather_bad": 0.70,           # 0 or 1
    "prior_delays": 0.45,          # per prior delay on this route
    "peak_hour": 0.40,             # 0 or 1
    "vehicle_age_per_5y": 0.20,    # +0.20 per 5 years of vehicle age
}


@dataclass
class DeliveryFeatures:
    distance_km: float = 100.0
    route_congestion: float = 0.0  # 0..1
    weather_bad: int = 0           # 0 or 1
    prior_delays: int = 0
    peak_hour: int = 0             # 0 or 1
    vehicle_age_years: float = 3.0


@dataclass
class RiskResult:
    probability: float
    risk_level: str  # LOW | MEDIUM | HIGH
    factors: list[str]
    weights_used: dict = None  # type: ignore


def score_delivery(features: DeliveryFeatures) -> RiskResult:
    z = (
        WEIGHTS["intercept"]
        + WEIGHTS["distance_km_per_100"] * (features.distance_km / 100.0)
        + WEIGHTS["route_congestion"] * features.route_congestion
        + WEIGHTS["weather_bad"] * features.weather_bad
        + WEIGHTS["prior_delays"] * features.prior_delays
        + WEIGHTS["peak_hour"] * features.peak_hour
        + WEIGHTS["vehicle_age_per_5y"] * (features.vehicle_age_years / 5.0)
    )
    prob = 1.0 / (1.0 + math.exp(-z))
    prob = round(prob, 4)
    level = "HIGH" if prob >= 0.65 else "MEDIUM" if prob >= 0.35 else "LOW"
    factors: list[str] = []
    if features.route_congestion >= 0.5:
        factors.append(f"route_congestion={features.route_congestion}")
    if features.weather_bad:
        factors.append("bad_weather")
    if features.prior_delays:
        factors.append(f"prior_delays={features.prior_delays}")
    if features.peak_hour:
        factors.append("peak_hour")
    if features.distance_km >= 300:
        factors.append(f"long_distance_km={features.distance_km:g}")
    if not factors:
        factors.append("no_major_risk_factors")
    return RiskResult(prob, level, factors, dict(WEIGHTS))
