from datetime import datetime
from typing import Any, Optional

from sqlmodel import Session, select

from ..models import ProjectMember, Sprint, Task, User
from .agent_runtime import tool_analyze_team_capacity, tool_calculate_historical_velocity


def predict_task_delay_risk(
    task: Task,
    sprint: Optional[Sprint],
    assignee_active_tasks: int,
    now: Optional[datetime] = None,
) -> dict[str, Any]:
    """
    Lightweight explainable ML-style scoring model (logistic-weighted heuristic)
    estimating delay probability [0.0..1.0] for an open task.
    """
    current = now or datetime.utcnow()
    score = 0.08
    reasons: list[str] = []

    if task.status == "done":
        return {"task_id": task.id, "delay_probability": 0.0, "is_delayed": False, "is_at_risk": False, "reasons": []}

    overdue_days = 0
    if task.due_date and task.due_date < current:
        overdue_days = max(1, (current - task.due_date).days)
        score += min(0.55, 0.30 + overdue_days * 0.05)
        reasons.append(f"Quá hạn {overdue_days} ngày")

    if sprint and sprint.start_date and sprint.end_date:
        total_span = max(1, (sprint.end_date - sprint.start_date).days)
        elapsed = max(0, (current - sprint.start_date).days)
        elapsed_ratio = min(1.0, elapsed / total_span)
        if elapsed_ratio >= 0.7 and task.status in ("todo", "backlog"):
            score += 0.32
            reasons.append(f"Sprint đã qua {int(elapsed_ratio * 100)}% thời gian nhưng task vẫn ở '{task.status}'")
        elif elapsed_ratio >= 0.5 and task.status == "todo":
            score += 0.18
            reasons.append(f"Sprint đã qua {int(elapsed_ratio * 100)}% nhưng task chưa bắt đầu")

    if assignee_active_tasks >= 5:
        score += 0.25
        reasons.append(f"Người phụ trách đang quá tải ({assignee_active_tasks} task mở)")
    elif assignee_active_tasks >= 3:
        score += 0.14
        reasons.append(f"Người phụ trách có tải cao ({assignee_active_tasks} task mở)")

    points = task.story_points or 3
    if points >= 8:
        score += 0.22
        reasons.append(f"Độ phức tạp lớn ({points} SP)")
    elif points >= 5:
        score += 0.12
        reasons.append(f"Độ phức tạp trung bình-cao ({points} SP)")

    if task.risk_level >= 0.6:
        score += 0.18
        reasons.append(f"Risk level sẵn có cao ({task.risk_level:.2f})")

    if task.assignee_id is None:
        score += 0.20
        reasons.append("Task chưa có người phụ trách")

    prob = round(min(0.98, max(0.05, score)), 2)
    is_delayed = overdue_days > 0 or prob >= 0.72
    is_at_risk = prob >= 0.50

    return {
        "task_id": task.id,
        "title": task.title,
        "status": task.status,
        "assignee_id": task.assignee_id,
        "story_points": points,
        "overdue_days": overdue_days,
        "delay_probability": prob,
        "is_delayed": is_delayed,
        "is_at_risk": is_at_risk,
        "reasons": reasons or ["Theo dõi bình thường"],
    }


def find_best_reassignment_candidate(
    session: Session,
    project_id: int,
    excluded_user_id: Optional[int] = None,
) -> Optional[dict[str, Any]]:
    """Scores project members to pick the least-loaded eligible developer."""
    team = tool_analyze_team_capacity(session, project_id)
    candidates = [
        m for m in team
        if m["role"] in ("developer", "dev") and m["user_id"] != excluded_user_id
    ]
    if not candidates:
        candidates = [
            m for m in team
            if m["role"] != "viewer" and m["user_id"] != excluded_user_id
        ]
    if not candidates:
        return None

    candidates.sort(key=lambda m: (m["active_tasks_count"], m["active_points_assigned"]))
    best = candidates[0]
    return {
        "user_id": best["user_id"],
        "username": best["username"],
        "full_name": best["full_name"],
        "active_tasks_count": best["active_tasks_count"],
        "active_points_assigned": best["active_points_assigned"],
        "workload_status": best["workload_status"],
        "rationale": f"Ứng viên tối ưu: {best['full_name']} ({best['active_tasks_count']} task mở, {best['active_points_assigned']} SP — trạng thái {best['workload_status']}).",
    }


def predict_change_request_impact(
    session: Session,
    project_id: int,
    estimated_hours: float,
    requested_budget_delta: float,
    hourly_rate_usd: float = 45.0,
) -> dict[str, Any]:
    """
    Combines historical project velocity and team capacity to estimate budget delta,
    schedule slippage (days), sprint spillover probability, and composite risk score.
    """
    vel_data = tool_calculate_historical_velocity(session, project_id)
    avg_velocity = max(1.0, float(vel_data.get("average_velocity", 15.0)))
    team = tool_analyze_team_capacity(session, project_id)
    dev_count = max(1, len([m for m in team if m["role"] in ("developer", "dev", "pm")]))

    # Active sprint load
    open_tasks = session.exec(
        select(Task).where(Task.project_id == project_id, Task.status != "done", Task.deleted_at.is_(None))
    ).all()
    open_points = sum(t.story_points or 2 for t in open_tasks)

    # Convert hours -> approximate SP (1 SP ~ 6 engineering hours)
    added_points = round(max(1.0, estimated_hours / 6.0), 1)
    capacity_per_day_hours = dev_count * 6.0  # productive hrs/day
    schedule_impact_days = round(max(0.5, estimated_hours / capacity_per_day_hours), 1)

    engineering_cost = round(estimated_hours * hourly_rate_usd, 2)
    budget_impact_usd = round(max(engineering_cost, engineering_cost + requested_budget_delta), 2)

    utilization_after = (open_points + added_points) / max(1.0, avg_velocity)
    spillover_prob = round(min(0.97, max(0.08, (utilization_after - 0.55) * 0.85)), 2)

    risk_score = round(
        min(
            0.98,
            (0.45 * spillover_prob)
            + (0.30 * min(1.0, budget_impact_usd / 5000.0))
            + (0.25 * min(1.0, schedule_impact_days / 7.0)),
        ),
        2,
    )

    return {
        "added_story_points": added_points,
        "historical_velocity": avg_velocity,
        "active_team_size": dev_count,
        "open_story_points": open_points,
        "schedule_impact_days": schedule_impact_days,
        "budget_impact_usd": budget_impact_usd,
        "ml_delay_probability": spillover_prob,
        "risk_score": risk_score,
        "confidence": vel_data.get("reliability_score", 0.65),
    }
