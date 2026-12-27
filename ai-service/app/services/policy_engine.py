from dataclasses import dataclass


@dataclass(frozen=True)
class PolicyDecision:
    mode: str
    reason: str
    policy_version: str = "pm-governance-v1"


class PolicyEngine:
    def __init__(
        self,
        hitl_risk_threshold: float = 0.60,
        hitl_automation_threshold: float = 0.40,
        hitl_ai_cost_threshold: float = 1.0,
        hool_risk_threshold: float = 0.30,
        hool_automation_threshold: float = 0.70,
        hool_ai_cost_threshold: float = 0.50,
        hitl_budget_threshold: float = 1000.0,
        hitl_schedule_threshold: float = 3.0,
        hool_budget_threshold: float = 300.0,
    ) -> None:
        self.hitl_risk_threshold = hitl_risk_threshold
        self.hitl_automation_threshold = hitl_automation_threshold
        self.hitl_ai_cost_threshold = hitl_ai_cost_threshold
        self.hool_risk_threshold = hool_risk_threshold
        self.hool_automation_threshold = hool_automation_threshold
        self.hool_ai_cost_threshold = hool_ai_cost_threshold
        self.hitl_budget_threshold = hitl_budget_threshold
        self.hitl_schedule_threshold = hitl_schedule_threshold
        self.hool_budget_threshold = hool_budget_threshold

    def evaluate(
        self,
        automation_level: float,
        risk_level: float,
        ai_cost_estimate: float,
        *,
        budget_impact_usd: float | None = None,
        schedule_impact_days: float | None = None,
    ) -> PolicyDecision:
        if risk_level >= self.hitl_risk_threshold:
            return PolicyDecision("HITL", "risk threshold")
        if automation_level < self.hitl_automation_threshold:
            return PolicyDecision("HITL", "automation threshold")
        if ai_cost_estimate >= self.hitl_ai_cost_threshold:
            return PolicyDecision("HITL", "AI cost threshold")
        if budget_impact_usd is not None and budget_impact_usd >= self.hitl_budget_threshold:
            return PolicyDecision("HITL", "budget impact threshold")
        if schedule_impact_days is not None and schedule_impact_days >= self.hitl_schedule_threshold:
            return PolicyDecision("HITL", "schedule impact threshold")

        hool_budget_ok = budget_impact_usd is None or budget_impact_usd < self.hool_budget_threshold
        hool_schedule_ok = schedule_impact_days is None or schedule_impact_days < self.hitl_schedule_threshold
        if (
            risk_level < self.hool_risk_threshold
            and automation_level >= self.hool_automation_threshold
            and ai_cost_estimate < self.hool_ai_cost_threshold
            and hool_budget_ok
            and hool_schedule_ok
        ):
            return PolicyDecision("HOOL", "all low-risk, high-automation thresholds")

        return PolicyDecision("HOTL", "outside HITL and HOOL thresholds")


default_policy_engine = PolicyEngine()


def evaluate_governance(
    automation_level: float,
    risk_level: float,
    ai_cost_estimate: float,
    *,
    budget_impact_usd: float | None = None,
    schedule_impact_days: float | None = None,
) -> PolicyDecision:
    return default_policy_engine.evaluate(
        automation_level,
        risk_level,
        ai_cost_estimate,
        budget_impact_usd=budget_impact_usd,
        schedule_impact_days=schedule_impact_days,
    )
