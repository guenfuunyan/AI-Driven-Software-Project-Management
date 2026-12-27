import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.policy_engine import PolicyEngine


def test_policy_engine_returns_hitl_for_hitl_thresholds():
    engine = PolicyEngine()

    assert engine.evaluate(0.8, 0.6, 0.2).mode == "HITL"
    assert engine.evaluate(0.3, 0.2, 0.2).mode == "HITL"
    assert engine.evaluate(0.8, 0.2, 1.0).mode == "HITL"


def test_policy_engine_returns_hool_only_for_low_risk_high_automation_low_cost():
    engine = PolicyEngine()

    assert engine.evaluate(0.8, 0.2, 0.2).mode == "HOOL"
    assert engine.evaluate(0.69, 0.2, 0.2).mode == "HOTL"
    assert engine.evaluate(0.8, 0.3, 0.2).mode == "HOTL"


def test_policy_engine_applies_change_request_budget_and_schedule_constraints():
    engine = PolicyEngine()

    decision = engine.evaluate(
        0.65,
        0.2,
        0.15,
        budget_impact_usd=1200,
        schedule_impact_days=1,
    )
    assert decision.mode == "HITL"
    assert decision.reason == "budget impact threshold"

    decision = engine.evaluate(
        0.65,
        0.2,
        0.15,
        budget_impact_usd=200,
        schedule_impact_days=3,
    )
    assert decision.mode == "HITL"
    assert decision.reason == "schedule impact threshold"
