"""Automation rule engine — explicit, tested, configurable.

Rules (defaults):
- R1: predicted delay probability >= delay_threshold (0.65) -> create
  incident draft + notify customer + escalate.
- R2: severity HIGH (e.g. DB failover, duplicate payment) -> create
  incident draft + escalate, even at low delay probability.
- R3: MEDIUM risk (0.35 <= p < 0.65) -> notify only, no incident.
- R4: LOW risk -> monitor only, no action.

Thresholds are constructor arguments / env-overridable, never hidden.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class RuleConfig:
    delay_threshold: float = float(os.environ.get("RULE_DELAY_THRESHOLD", "0.65"))
    medium_threshold: float = float(os.environ.get("RULE_MEDIUM_THRESHOLD", "0.35"))


@dataclass
class AutomationDecision:
    create_incident: bool
    notify_customer: bool
    escalate: bool
    reasons: list[str] = field(default_factory=list)
    notification: str = ""


def evaluate_rules(probability: float, severity: str = "LOW", config: RuleConfig | None = None) -> AutomationDecision:
    cfg = config or RuleConfig()
    severity = severity.upper()
    reasons: list[str] = []
    create = notify = escalate = False

    if probability >= cfg.delay_threshold:
        create = notify = escalate = True
        reasons.append(f"delay_probability {probability:.2f} >= threshold {cfg.delay_threshold:.2f}")
    if severity == "HIGH":
        create = escalate = True
        reasons.append("severity HIGH")
    if not create and probability >= cfg.medium_threshold:
        notify = True
        reasons.append(f"delay_probability {probability:.2f} in MEDIUM band")
    if not reasons:
        reasons.append("low risk: monitor only")

    notification = ""
    if notify:
        notification = (
            "Your delivery may be delayed. We are monitoring it and will "
            "send a revised ETA as soon as it is confirmed."
        )
    return AutomationDecision(create, notify, escalate, reasons, notification)
