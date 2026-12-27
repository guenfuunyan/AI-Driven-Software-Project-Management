import json
import re
from datetime import datetime
from typing import Any, Optional

from sqlmodel import Session, select

from ..config import get_settings
from ..models import (
    AgentDeliberation,
    AgentThought,
    DeliberationResolution,
    Project,
    Sprint,
    User,
    UserStory,
)
from ..prompts.library import AGENT_PROMPTS
from .agent_bus import AgentBus, serialize_message
from .ai_service import _record_usage

settings = get_settings()

FIBONACCI_POINTS = [1, 2, 3, 5, 8, 13, 21]


def _nearest_fibonacci(value: float) -> int:
    return min(FIBONACCI_POINTS, key=lambda x: abs(x - value))


def _clean_json_response(raw: str) -> dict[str, Any]:
    try:
        clean = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.MULTILINE)
        clean = re.sub(r"\s*```$", "", clean, flags=re.MULTILINE)
        return json.loads(clean)
    except Exception:
        # Fallback extraction if LLM outputs markdown wrappers
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except Exception:
                pass
        return {}


# ==============================================================================
# MOCK INDEPENDENT REASONING ENGINE (Preserve Offline Capability)
# ==============================================================================
def _mock_po_reasoning(user_story: str, context: Optional[dict] = None) -> dict[str, Any]:
    text_lower = user_story.lower()
    is_urgent = any(k in text_lower for k in ["gấp", "urgent", "critical", "ưu tiên cao", "ngay lập tức", "khách hàng yêu cầu"])
    is_feature = any(k in text_lower for k in ["tính năng", "kpi", "dashboard", "báo cáo", "thanh toán", "login", "ai"])
    
    score = round(min(9.8, 6.5 + (2.5 if is_urgent else 1.0 if is_feature else 0.5)), 1)
    estimated_points = 3 if len(user_story.split()) < 15 else 5
    
    verdict = "ACCEPT_IMMEDIATELY" if is_urgent or score >= 8.5 else "PRIORITIZE_MVP"
    
    return {
        "agent_role": "po_agent",
        "agent_name": "Product & Business Value Agent",
        "role_title": "Product Owner",
        "verdict": verdict,
        "thinking_process": (
            f"Dưới góc độ Product Owner, tính năng '{user_story[:60]}...' mang lại giá trị kinh doanh rất rõ rệt "
            f"cho người dùng cuối và đối tác. {'Đây là yêu cầu có độ cấp thiết thị trường cao, cần đưa vào Sprint ngay để nắm bắt thời cơ.' if is_urgent else 'Tính năng giúp gia tăng trải nghiệm người dùng và hoàn thiện luồng nghiệp vụ cốt lõi.'} "
            "Chúng ta không nên để những rào cản kỹ thuật làm trì hoãn giá trị giao tới khách hàng."
        ),
        "score": score,
        "score_label": "Business Value Score",
        "estimated_points": estimated_points,
        "risk_level": "MEDIUM" if is_urgent else "LOW",
        "key_arguments": [
            "Tối đa hóa giá trị sản phẩm và đáp ứng kỳ vọng cấp bách của người dùng.",
            "Tăng năng lực cạnh tranh và tỷ lệ kích hoạt tính năng (Feature Adoption Rate).",
            "Sẵn sàng đơn giản hóa các giao diện thứ cấp để release phiên bản đầu tiên nhanh nhất.",
        ],
        "concerns_and_tradeoffs": (
            "Có thể chấp nhận bỏ qua các hiệu ứng giao diện phụ hoặc phân tích nâng cao trong giai đoạn 1, "
            "nhưng bắt buộc phải có luồng trải nghiệm chính hoạt động được trong Sprint này."
        ),
    }


def _mock_tech_lead_reasoning(user_story: str, context: Optional[dict] = None) -> dict[str, Any]:
    text_lower = user_story.lower()
    has_complex_tech = any(k in text_lower for k in ["bảo mật", "jwt", "database", "tích hợp", "microservice", "ai", "realtime", "thanh toán", "migration"])
    words = len(user_story.split())
    
    tech_score = round(min(9.5, 5.0 + (3.0 if has_complex_tech else 1.5) + (1.0 if words > 20 else 0.0)), 1)
    risk_level = "CRITICAL" if has_complex_tech and words > 20 else "HIGH" if has_complex_tech else "MEDIUM"
    
    # Tech lead realistically estimates higher story points to include testing, migration & architecture
    base_points = 8 if has_complex_tech else (5 if words > 15 else 3)
    estimated_points = _nearest_fibonacci(base_points)
    
    verdict = "REQUIRE_SPIKE_REFACTOR" if has_complex_tech or tech_score >= 8.0 else "APPROVE_FEASIBLE"
    
    return {
        "agent_role": "tech_lead_agent",
        "agent_name": "Architecture & Engineering Guardian",
        "role_title": "Tech Lead / Architect",
        "verdict": verdict,
        "thinking_process": (
            f"Từ góc nhìn Kỹ thuật & Kiến trúc, yêu cầu '{user_story[:60]}...' ẩn chứa nhiều yếu tố phức tạp "
            f"về mặt thiết kế hệ thống, mô hình dữ liệu và kiểm thử tiêu chí hoàn thành (DoD). "
            f"{'Cảnh báo: Tích hợp này đụng chạm tới các tầng nhạy cảm (DB schema/Security/API contracts), nguy cơ phát sinh nợ kỹ thuật và lỗi hồi quy (regression) rất lớn nếu làm vội.' if has_complex_tech else 'Kiến trúc tương đối rõ ràng nhưng vẫn cần kiểm thử tích hợp và xử lý các ca biên ngoại lệ.'} "
            "Tôi không ủng hộ việc rút ngắn kiểm thử hoặc làm tắt chỉ để kịp tiến độ."
        ),
        "score": tech_score,
        "score_label": "Technical Complexity Score",
        "estimated_points": estimated_points,
        "risk_level": risk_level,
        "key_arguments": [
            "Bắt buộc tuân thủ tiêu chuẩn thiết kế API chuẩn mực và bảo vệ toàn vẹn dữ liệu.",
            "Cần dành thời gian viết Unit/Integration Tests đầy đủ để ngăn chặn lỗi hồi quy.",
            "Cần xây dựng tài liệu kỹ thuật và kịch bản Rollback an toàn trước khi deploy.",
        ],
        "concerns_and_tradeoffs": (
            "Kiên quyết không thỏa hiệp về bảo mật và kiểm thử tự động. "
            "Nếu cần ra mắt sớm, phải cắt gọn phạm vi API xuống mức tối giản (Minimal API) thay vì làm ẩu toàn bộ."
        ),
    }


def _mock_scrum_master_reasoning(user_story: str, context: Optional[dict] = None) -> dict[str, Any]:
    text_lower = user_story.lower()
    words = len(user_story.split())
    
    # Simulate team velocity and capacity constraints
    capacity_score = 6.0  # Moderate capacity remaining
    schedule_risk = "HIGH" if words > 20 or "gấp" in text_lower else "MEDIUM"
    
    estimated_points = 5 if words > 15 else 3
    verdict = "SPLIT_ACROSS_SPRINTS" if schedule_risk in ["HIGH", "CRITICAL"] else "COMMITTED_IN_SPRINT"
    
    return {
        "agent_role": "scrum_master_agent",
        "agent_name": "Delivery, Capacity & Velocity Stabilizer",
        "role_title": "Scrum Master",
        "verdict": verdict,
        "thinking_process": (
            f"Về khía cạnh Quản lý Tiến độ và Năng lực Đội ngũ (Sprint Capacity), Sprint hiện tại đã cam kết nhiều hạng mục quan trọng. "
            f"Nếu đưa trọn vẹn yêu cầu này vào mà không loại bỏ bớt task khác, Velocity của nhóm sẽ bị vượt ngưỡng an toàn (Over-allocation), "
            f"dẫn tới nguy cơ vỡ cam kết Sprint (Spillover) và gây áp lực quá tải (Burnout) cho các lập trình viên. "
            "Giải pháp an toàn là phân kỳ triển khai hoặc hoán đổi task tương đương ra khỏi Sprint."
        ),
        "score": capacity_score,
        "score_label": "Sprint Capacity Fit Score",
        "estimated_points": estimated_points,
        "risk_level": schedule_risk,
        "key_arguments": [
            "Bảo vệ cam kết Sprint Goal và đường Burndown ổn định.",
            "Tránh hiện tượng Scope Creep (phình phạm vi) làm trễ deadline toàn đội.",
            "Đề xuất chia nhỏ story thành 2 phần: Core MVP trong Sprint này, phần mở rộng ở Sprint sau.",
        ],
        "concerns_and_tradeoffs": (
            "Chỉ chấp nhận tối đa 5 Story Points cho hạng mục này trong Sprint hiện tại. "
            "Mọi phần công việc vượt quá 5 SP phải được chuyển sang Sprint kế tiếp."
        ),
    }


# ==============================================================================
# CONFLICT DETECTION & ARBITRATION LOGIC
# ==============================================================================
def detect_conflicts(po_result: dict, tech_result: dict, scrum_result: dict) -> tuple[float, str, list[dict]]:
    conflicts = []
    
    po_points = po_result.get("estimated_points", 3)
    tech_points = tech_result.get("estimated_points", 8)
    scrum_points = scrum_result.get("estimated_points", 5)
    
    # 1. Effort Estimation Variance Conflict
    point_diff = abs(tech_points - po_points)
    if point_diff >= 3:
        severity = "HIGH" if point_diff >= 5 else "MEDIUM"
        conflicts.append({
            "id": "conf_effort_variance",
            "category": "Mâu thuẫn Ước lượng Điểm Story Point (Effort Variance)",
            "severity": severity,
            "opposing_agents": ["po_agent", "tech_lead_agent"],
            "description": f"Tech Lead ước lượng {tech_points} SP (tính cả kiến trúc và kiểm thử) trong khi PO chỉ kỳ vọng {po_points} SP (chênh lệch {point_diff} điểm).",
            "impact_analysis": "Dẫn đến bất đồng khi lập kế hoạch Sprint; nếu theo PO sẽ thiếu thời gian kiểm thử, nếu theo Tech Lead sẽ chiếm quá nhiều capacity.",
        })
    
    # 2. Scope vs Capacity Conflict
    po_verdict = po_result.get("verdict", "")
    scrum_verdict = scrum_result.get("verdict", "")
    if po_verdict == "ACCEPT_IMMEDIATELY" and scrum_verdict in ["SPLIT_ACROSS_SPRINTS", "DEFER_NEXT_SPRINT"]:
        conflicts.append({
            "id": "conf_scope_capacity",
            "category": "Mâu thuẫn Phạm vi vs Năng lực Sprint (Scope vs Capacity)",
            "severity": "HIGH",
            "opposing_agents": ["po_agent", "scrum_master_agent"],
            "description": "Product Owner muốn đưa toàn bộ tính năng vào Sprint ngay lập tức, nhưng Scrum Master cảnh báo Sprint không đủ capacity trống.",
            "impact_analysis": "Nguy cơ trễ hạn giao hàng Sprint (Slippage) và gây kiệt sức (Burnout) cho đội ngũ phát triển.",
        })
        
    # 3. Business Urgency vs Technical Debt Conflict
    tech_risk = tech_result.get("risk_level", "LOW")
    tech_verdict = tech_result.get("verdict", "")
    if tech_verdict == "REQUIRE_SPIKE_REFACTOR" or tech_risk in ["HIGH", "CRITICAL"]:
        conflicts.append({
            "id": "conf_urgency_tech_debt",
            "category": "Mâu thuẫn Cấp bách Nghiệp vụ vs Nợ Kỹ thuật (Urgency vs Tech Debt)",
            "severity": "HIGH" if tech_risk == "CRITICAL" else "MEDIUM",
            "opposing_agents": ["po_agent", "tech_lead_agent"],
            "description": "PO thúc đẩy release nhanh để lấy giá trị kinh doanh, nhưng Tech Lead kiên quyết yêu cầu refactor và hoàn thiện kiểm thử an toàn trước.",
            "impact_analysis": "Nếu thỏa hiệp vội vã, hệ thống sẽ gánh nợ kỹ thuật nghiêm trọng, dễ phát sinh lỗi crash trên môi trường Production.",
        })
        
    # Calculate overall conflict severity (0.0 to 1.0)
    if not conflicts:
        severity_score = 0.15
        level = "NONE"
    elif any(c["severity"] == "HIGH" for c in conflicts) or len(conflicts) >= 2:
        severity_score = round(min(0.95, 0.65 + len(conflicts) * 0.1), 2)
        level = "CRITICAL"
    else:
        severity_score = round(min(0.60, 0.35 + len(conflicts) * 0.1), 2)
        level = "MODERATE"
        
    return severity_score, level, conflicts


def formulate_arbitration(
    user_story: str,
    po_res: dict,
    tech_res: dict,
    scrum_res: dict,
    conflict_severity: float,
    conflict_level: str,
    conflicts: list[dict],
) -> dict[str, Any]:
    po_points = po_res.get("estimated_points", 3)
    tech_points = tech_res.get("estimated_points", 8)
    scrum_points = scrum_res.get("estimated_points", 5)
    
    # Weighted reconciliation formula
    weighted_points = (tech_points * 0.45) + (scrum_points * 0.35) + (po_points * 0.20)
    reconciled_points = _nearest_fibonacci(weighted_points)
    
    # Determine governance mode according to GEMINI.md protocol
    if conflict_severity >= 0.65:
        governance_mode = "HITL"  # Human approval required
    elif conflict_severity >= 0.25:
        governance_mode = "HOTL"  # Human monitoring with override
    else:
        governance_mode = "HOOL"  # Full auto with rollback
        
    final_verdict = "PHASED_DELIVERY"
    if conflict_level == "NONE":
        final_verdict = "FULL_COMMIT_IN_SPRINT"
    elif "conf_urgency_tech_debt" in [c["id"] for c in conflicts] and tech_res.get("risk_level") == "CRITICAL":
        final_verdict = "SPIKE_FIRST_THEN_BUILD"
    else:
        final_verdict = "SCOPE_TRIMMED_COMMIT"
        
    summary = (
        f"Phán quyết Điều phối Đa Agent (Consensus Arbiter): Đạt thỏa thuận hòa giải theo chiến lược '{final_verdict}'. "
        f"Dung hòa điểm Story Points ở mức {reconciled_points} SP (thay vì {po_points} SP của PO hay {tech_points} SP của Tech Lead). "
        "Chiến lược thực thi: Triển khai 2 giai đoạn (Phased Delivery). Nhóm sẽ phát triển Core MVP logic trong Sprint hiện tại "
        "với tiêu chuẩn kiểm thử tự động bắt buộc của Tech Lead, đồng thời dời phần giao diện mở rộng và báo cáo nâng cao sang Sprint kế tiếp để giữ đúng cam kết thời gian của Scrum Master."
    )
    
    actionable_plan = [
        f"Bước 1 (Tech Lead): Khởi tạo Technical Spike (1-2 SP) để hoàn thiện Data Schema và API Contract an toàn.",
        f"Bước 2 (Product Owner): Thống nhất phạm vi Core MVP (giới hạn trong {reconciled_points} SP), lược bỏ các màn hình mở rộng chưa thiết yếu.",
        f"Bước 3 (Scrum Master): Đưa hạng mục {reconciled_points} SP vào Sprint Backlog và theo dõi sát sao biểu đồ Burndown 3 ngày đầu.",
        f"Bước 4 (Đội ngũ Dev): Viết Unit Tests đạt độ bao phủ tối thiểu 80% trước khi mở Pull Request.",
    ]
    
    tradeoff_analysis = (
        "- Product Owner nhượng bộ: Chấp nhận cắt giảm một số giao diện phụ để kịp deadline Sprint.\n"
        "- Tech Lead nhượng bộ: Đồng ý cho phép triển khai phiên bản tinh gọn trước, sau đó refactor mở rộng ở Sprint sau.\n"
        "- Scrum Master nhượng bộ: Đồng ý chèn thêm Story Points trong giới hạn dung sai cho phép (Buffer Capacity)."
    )
    
    hitl_options = [
        {
            "option_id": "opt_balanced_phased",
            "title": "Phương án 1 (Khuyến nghị): Triển khai Phân kỳ 2 Giai đoạn",
            "description": f"Chỉ làm phần Core MVP trong Sprint này ({reconciled_points} SP), chuyển các tính năng nâng cao sang Sprint sau.",
            "pros": ["Đảm bảo không vỡ Sprint", "Đáp ứng được nhu cầu người dùng cốt lõi", "Giữ vững chất lượng mã nguồn"],
            "cons": ["Người dùng phải chờ Sprint sau để có trải nghiệm trọn vẹn 100%"],
            "points": reconciled_points,
            "target_sprint": "Sprint hiện tại (Core MVP) + Sprint sau (Full)",
            "favored_agent": "Consensus Arbiter (Cân bằng)",
        },
        {
            "option_id": "opt_po_fasttrack",
            "title": "Phương án 2: Tối đa hóa Giá trị Nghiệp vụ (Ưu tiên PO)",
            "description": f"Cố gắng làm toàn bộ tính năng với điểm ước tính rút gọn ({po_points} SP), chỉ kiểm thử các luồng cơ bản.",
            "pros": ["Người dùng có toàn bộ tính năng ngay lập tức", "Thời gian ra thị trường nhanh nhất"],
            "cons": ["Tăng nguy cơ nợ kỹ thuật", "Khả năng cao gây quá tải cho team và trễ hạn Sprint"],
            "points": po_points,
            "target_sprint": "Sprint hiện tại",
            "favored_agent": "Product Owner",
        },
        {
            "option_id": "opt_tech_lead_spike",
            "title": "Phương án 3: Ưu tiên Kiến trúc & Chất lượng (Ưu tiên Tech Lead)",
            "description": f"Thực hiện nghiên cứu Spike kiến trúc ({tech_points} SP) trong Sprint này, hoãn việc xây dựng tính năng sang Sprint kế.",
            "pros": ["Hệ thống cực kỳ bền vững, an toàn", "Tránh hoàn toàn nợ kỹ thuật và lỗi phát sinh"],
            "cons": ["Khách hàng chưa nhận được tính năng người dùng trong Sprint này"],
            "points": tech_points,
            "target_sprint": "Sprint kế tiếp",
            "favored_agent": "Tech Lead",
        },
    ]
    
    return {
        "conflict_severity": conflict_severity,
        "conflict_level": conflict_level,
        "conflicts_detected": conflicts,
        "governance_mode": governance_mode,
        "final_verdict": final_verdict,
        "reconciled_points": reconciled_points,
        "consensus_summary": summary,
        "actionable_plan": actionable_plan,
        "tradeoff_analysis": tradeoff_analysis,
        "hitl_options": hitl_options,
    }


# ==============================================================================
# CROSS-AGENT CRITIQUE GENERATOR (Round 2+ Multi-Agent Debate)
# ==============================================================================
def _build_critique_prompt(
    agent_role: str,
    role_title: str,
    user_story: str,
    own_prev: dict[str, Any],
    peer_messages: list[dict[str, Any]],
) -> str:
    peers_text = json.dumps(peer_messages, ensure_ascii=False)
    own_text = json.dumps(own_prev, ensure_ascii=False)
    return (
        f"You are the {role_title} ({agent_role}) participating in Round 2 of an Agile multi-agent debate.\n"
        f"User Story: {user_story}\n\n"
        f"Your previous position:\n{own_text}\n\n"
        f"Peer agents' positions to respond to:\n{peers_text}\n\n"
        "Respond directly to your peers in Vietnamese. Acknowledge valid concerns, challenge unrealistic points, "
        "and adjust your story point estimate ONLY if justified.\n"
        "Return ONLY valid JSON with keys:\n"
        '{"agent_role": "' + agent_role + '", "target_agent": "broadcast", "critique_summary": "string", '
        '"counter_arguments": ["string", "string"], "concession": "string", '
        '"revised_points": int, "revised_verdict": "string"}'
    )


def _mock_agent_critique(
    agent_role: str,
    own_prev: dict[str, Any],
    peers: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    own_pts = int(own_prev.get("estimated_points", 5))
    po_pts = int(peers.get("po_agent", own_prev).get("estimated_points", 3))
    tl_pts = int(peers.get("tech_lead_agent", own_prev).get("estimated_points", 8))
    sm_pts = int(peers.get("scrum_master_agent", own_prev).get("estimated_points", 5))

    if agent_role == "po_agent":
        revised = _nearest_fibonacci((own_pts + sm_pts) / 2)
        return {
            "agent_role": "po_agent",
            "target_agent": "tech_lead_agent",
            "critique_summary": (
                f"Phản hồi Tech Lead ({tl_pts} SP) và Scrum Master ({sm_pts} SP): "
                "Tôi đồng ý không được bỏ qua kiểm thử bảo mật, nhưng đề xuất cắt gọn giao diện phụ để giữ Core MVP ra mắt sớm."
            ),
            "counter_arguments": [
                f"Nếu chờ đủ {tl_pts} SP mới phát hành sẽ bỏ lỡ phản hồi người dùng thực tế.",
                "Có thể tách dashboard/báo cáo phụ sang Sprint tiếp theo để không tăng tải.",
            ],
            "concession": f"Chấp nhận điều chỉnh kỳ vọng từ {own_pts} SP lên {revised} SP cho Core MVP.",
            "revised_points": revised,
            "revised_verdict": "PRIORITIZE_MVP",
        }
    if agent_role == "tech_lead_agent":
        revised = _nearest_fibonacci(max(5, (own_pts + sm_pts) / 2))
        return {
            "agent_role": "tech_lead_agent",
            "target_agent": "po_agent",
            "critique_summary": (
                f"Phản hồi PO ({po_pts} SP) và Scrum Master ({sm_pts} SP): "
                "Đồng ý với hướng triển khai phân kỳ (Core MVP), miễn là Schema DB và Unit Test tự động được ưu tiên ngay từ đầu."
            ),
            "counter_arguments": [
                f"Ước lượng {po_pts} SP của PO không đủ để bao phủ xử lý lỗi biên và regression test.",
                "Cần một Technical Spike ngắn để chốt API Contract trước khi Dev triển khai song song.",
            ],
            "concession": f"Chấp nhận giảm từ {own_pts} SP xuống {revised} SP nếu phạm vi chỉ gồm Core API.",
            "revised_points": revised,
            "revised_verdict": "REQUIRE_SPIKE_REFACTOR" if tl_pts >= 8 else "APPROVE_FEASIBLE",
        }
    # scrum_master_agent
    revised = _nearest_fibonacci((po_pts + tl_pts + own_pts) / 3)
    return {
        "agent_role": "scrum_master_agent",
        "target_agent": "broadcast",
        "critique_summary": (
            f"Phản hồi PO ({po_pts} SP) và Tech Lead ({tl_pts} SP): "
            f"Cả hai bên đã xích lại gần nhau. Với dung sai buffer hiện tại, mức {revised} SP là khả thi để không vỡ Sprint Goal."
        ),
        "counter_arguments": [
            "Nếu tổng phạm vi vượt quá 5 SP trong Sprint này, bắt buộc phải đưa 1 task độ ưu tiên thấp ra backlog.",
            "Theo dõi chặt Burndown 3 ngày đầu để kịp can thiệp (HOTL).",
        ],
        "concession": f"Sẵn sàng linh hoạt dung sai lên {revised} SP nếu PO xác nhận đóng băng phạm vi Core MVP.",
        "revised_points": revised,
        "revised_verdict": "SPLIT_ACROSS_SPRINTS" if revised >= 8 else "COMMITTED_IN_SPRINT",
    }


def _merge_critique_into_thought(thought: dict[str, Any], critique: dict[str, Any]) -> dict[str, Any]:
    merged = dict(thought)
    if critique.get("revised_points"):
        try:
            merged["estimated_points"] = _nearest_fibonacci(float(critique["revised_points"]))
        except Exception:
            pass
    if critique.get("revised_verdict"):
        merged["verdict"] = critique["revised_verdict"]
    if critique.get("critique_summary"):
        merged["thinking_process"] = (
            f"{thought.get('thinking_process', '')}\n\n"
            f"**[Phản biện Vòng 2]**: {critique['critique_summary']}"
        )
    if critique.get("concession"):
        merged["concerns_and_tradeoffs"] = f"{thought.get('concerns_and_tradeoffs', '')} | Nhượng bộ: {critique['concession']}"
    return merged


# ==============================================================================
# MAIN MULTI-AGENT DELIBERATION ORCHESTRATOR (A2A Message Bus)
# ==============================================================================
async def execute_multi_agent_deliberation(
    session: Session,
    user_story: str,
    project_id: Optional[int] = None,
    sprint_id: Optional[int] = None,
    acceptance_criteria: Optional[str] = None,
    context: Optional[dict] = None,
    user_id: Optional[int] = None,
    rounds: int = 2,
) -> dict[str, Any]:
    """
    Coordinates 3 Autonomous Reasoning Agents (PO, Tech Lead, Scrum Master) via A2A AgentBus,
    performs multi-round cross-agent critique, detects conflicts, and produces arbitration consensus.
    """
    final_event: dict[str, Any] = {}
    async for event in stream_multi_agent_deliberation(
        session=session,
        user_story=user_story,
        project_id=project_id,
        sprint_id=sprint_id,
        acceptance_criteria=acceptance_criteria,
        context=context,
        user_id=user_id,
        rounds=rounds,
    ):
        if event.get("event") == "final":
            final_event = event["data"]
    return final_event


async def stream_multi_agent_deliberation(
    session: Session,
    user_story: str,
    project_id: Optional[int] = None,
    sprint_id: Optional[int] = None,
    acceptance_criteria: Optional[str] = None,
    context: Optional[dict] = None,
    user_id: Optional[int] = None,
    rounds: int = 2,
):
    """
    Async generator yielding real-time SSE-ready dicts:
      {"event": "message", "data": <AgentMessageRead>}
      {"event": "final", "data": <DeliberationResponse>}
    """
    clamped_rounds = max(1, min(3, int(rounds or 2)))
    ctx = dict(context or {})
    if project_id:
        proj = session.get(Project, project_id)
        if proj:
            ctx["project_name"] = proj.name
    if sprint_id:
        spr = session.get(Sprint, sprint_id)
        if spr:
            ctx["sprint_name"] = spr.name
            ctx["sprint_goal"] = spr.goal

    acc_crit = acceptance_criteria or "Given user interaction, when executed, then satisfy expected business outcome."
    bus = AgentBus(session=session, project_id=project_id)

    # 1. Round 1 — Independent Proposal Stage (PO, Tech Lead, Scrum Master)
    specs = [
        (
            "po_agent",
            "Product Owner",
            AGENT_PROMPTS["po_reasoning"].format(
                user_story=user_story, acceptance_criteria=acc_crit, context=json.dumps(ctx, ensure_ascii=False)
            ),
            lambda: _mock_po_reasoning(user_story, ctx),
        ),
        (
            "tech_lead_agent",
            "Tech Lead / Architect",
            AGENT_PROMPTS["tech_lead_reasoning"].format(
                user_story=user_story, acceptance_criteria=acc_crit, context=json.dumps(ctx, ensure_ascii=False)
            ),
            lambda: _mock_tech_lead_reasoning(user_story, ctx),
        ),
        (
            "scrum_master_agent",
            "Scrum Master",
            AGENT_PROMPTS["scrum_master_reasoning"].format(
                user_story=user_story, acceptance_criteria=acc_crit, context=json.dumps(ctx, ensure_ascii=False)
            ),
            lambda: _mock_scrum_master_reasoning(user_story, ctx),
        ),
    ]

    thoughts_by_role: dict[str, dict[str, Any]] = {}
    for role_key, _role_title, prompt_text, mock_fn in specs:
        llm_res, msg = await bus.request_agent_turn(
            sender_agent=role_key,
            receiver_agent="broadcast",
            message_type="proposal",
            prompt=prompt_text,
            mock_fn=mock_fn,
            round_number=1,
        )
        # Ensure required schema keys exist even for small local models
        base_mock = mock_fn()
        merged_thought = {**base_mock, **llm_res.data}
        merged_thought["agent_role"] = role_key
        thoughts_by_role[role_key] = merged_thought
        yield {"event": "message", "data": serialize_message(msg)}

    # 2. Round 2..N — Cross-Agent Critique & Negotiation Stage
    for r_num in range(2, clamped_rounds + 1):
        prev_snapshot = dict(thoughts_by_role)
        for role_key, role_title, _prompt_text, _mock_fn in specs:
            own_prev = prev_snapshot[role_key]
            peers = [
                {
                    "agent_role": k,
                    "verdict": v.get("verdict"),
                    "estimated_points": v.get("estimated_points"),
                    "risk_level": v.get("risk_level"),
                    "key_arguments": v.get("key_arguments", []),
                }
                for k, v in prev_snapshot.items()
                if k != role_key
            ]
            crit_prompt = _build_critique_prompt(role_key, role_title, user_story, own_prev, peers)
            crit_res, crit_msg = await bus.request_agent_turn(
                sender_agent=role_key,
                receiver_agent="broadcast",
                message_type="critique",
                prompt=crit_prompt,
                mock_fn=lambda rk=role_key, op=own_prev, ps=prev_snapshot: _mock_agent_critique(rk, op, ps),
                round_number=r_num,
            )
            thoughts_by_role[role_key] = _merge_critique_into_thought(own_prev, crit_res.data)
            yield {"event": "message", "data": serialize_message(crit_msg)}

    po_res = thoughts_by_role["po_agent"]
    tech_res = thoughts_by_role["tech_lead_agent"]
    scrum_res = thoughts_by_role["scrum_master_agent"]

    # 3. Conflict Detection & Arbitration Stage (arbitration_agent)
    conflict_severity, conflict_level, conflicts = detect_conflicts(po_res, tech_res, scrum_res)
    arb_default = formulate_arbitration(
        user_story=user_story,
        po_res=po_res,
        tech_res=tech_res,
        scrum_res=scrum_res,
        conflict_severity=conflict_severity,
        conflict_level=conflict_level,
        conflicts=conflicts,
    )
    arb_prompt = AGENT_PROMPTS["arbitration"].format(
        user_story=user_story,
        po_result=json.dumps(po_res, ensure_ascii=False),
        tech_result=json.dumps(tech_res, ensure_ascii=False),
        scrum_result=json.dumps(scrum_res, ensure_ascii=False),
    )
    arb_res, arb_msg = await bus.request_agent_turn(
        sender_agent="arbitration_agent",
        receiver_agent="broadcast",
        message_type="consensus",
        prompt=arb_prompt,
        mock_fn=lambda: arb_default,
        round_number=clamped_rounds + 1,
    )
    # Merge with deterministic defaults so governance thresholds & HITL options are always valid
    arbitration = {**arb_default, **{k: v for k, v in arb_res.data.items() if v is not None}}
    if not isinstance(arbitration.get("hitl_options"), list) or not arbitration["hitl_options"]:
        arbitration["hitl_options"] = arb_default["hitl_options"]
    if not isinstance(arbitration.get("actionable_plan"), list) or not arbitration["actionable_plan"]:
        arbitration["actionable_plan"] = arb_default["actionable_plan"]
    yield {"event": "message", "data": serialize_message(arb_msg)}

    # 4. Persistence into Database
    deliberation = AgentDeliberation(
        project_id=project_id,
        sprint_id=sprint_id,
        user_id=user_id,
        topic=user_story[:250],
        status="pending_hitl" if arbitration["governance_mode"] == "HITL" else "completed",
        conflict_severity=float(arbitration["conflict_severity"]),
        conflict_level=str(arbitration["conflict_level"]),
        governance_mode=str(arbitration["governance_mode"]),
        final_decision=str(arbitration["final_verdict"]),
        reconciled_points=int(arbitration["reconciled_points"]),
        consensus_summary=str(arbitration["consensus_summary"]),
        actionable_plan="\n".join(str(s) for s in arbitration["actionable_plan"]),
        tradeoff_analysis=str(arbitration["tradeoff_analysis"]),
    )
    session.add(deliberation)
    session.commit()
    session.refresh(deliberation)

    bus.attach_deliberation(deliberation.id)

    for res in [po_res, tech_res, scrum_res]:
        thought = AgentThought(
            deliberation_id=deliberation.id,
            agent_role=res.get("agent_role", "unknown"),
            agent_name=res.get("agent_name", "Agent"),
            verdict=res.get("verdict", "REVIEW"),
            thinking_process=res.get("thinking_process", ""),
            score=float(res.get("score", 0.0)),
            estimated_points=res.get("estimated_points"),
            risk_level=res.get("risk_level", "LOW"),
            key_arguments=json.dumps(res.get("key_arguments", []), ensure_ascii=False),
            concerns_and_tradeoffs=res.get("concerns_and_tradeoffs", ""),
        )
        session.add(thought)
    session.commit()

    model_label = f"{arb_res.execution_mode}:{arb_res.model_used}" if arb_res.execution_mode != "mock" else "mock"
    _record_usage(
        session=session,
        agent_name="Multi-Agent Deliberation Suite",
        prompt=f"Topic: {user_story} (rounds={clamped_rounds})",
        response=str(arbitration["consensus_summary"]),
        user_id=user_id,
        project_id=project_id,
        model_label=model_label,
    )

    final_payload = {
        "deliberation_id": deliberation.id,
        "correlation_id": bus.correlation_id,
        "rounds_executed": clamped_rounds,
        "topic": deliberation.topic,
        "agents_thoughts": [po_res, tech_res, scrum_res],
        "conflict_severity": float(arbitration["conflict_severity"]),
        "conflict_level": str(arbitration["conflict_level"]),
        "conflicts_detected": arbitration.get("conflicts_detected", []),
        "governance_mode": str(arbitration["governance_mode"]),
        "final_verdict": str(arbitration["final_verdict"]),
        "reconciled_points": int(arbitration["reconciled_points"]),
        "consensus_summary": str(arbitration["consensus_summary"]),
        "actionable_plan": [str(s) for s in arbitration["actionable_plan"]],
        "tradeoff_analysis": str(arbitration["tradeoff_analysis"]),
        "hitl_options": arbitration["hitl_options"],
        "messages": [serialize_message(m) for m in bus.messages],
        "status": deliberation.status,
    }
    yield {"event": "final", "data": final_payload}


def resolve_hitl_decision(
    session: Session,
    deliberation_id: int,
    selected_option: str,
    custom_notes: Optional[str] = None,
    user_id: Optional[int] = None,
) -> dict[str, Any]:
    """Applies a human PM approval to a high-conflict deliberation session."""
    delib = session.get(AgentDeliberation, deliberation_id)
    if not delib:
        raise ValueError("Deliberation session not found")

    delib.status = "completed"
    delib.updated_at = datetime.utcnow()
    session.add(delib)

    resolution = DeliberationResolution(
        deliberation_id=delib.id,
        resolution_type="HITL",
        selected_option=selected_option,
        approved_by_user_id=user_id,
        resolution_notes=custom_notes or f"Phê duyệt phương án {selected_option} bởi Project Manager.",
    )
    session.add(resolution)
    session.commit()

    return {
        "deliberation_id": delib.id,
        "status": "completed",
        "selected_option": selected_option,
        "resolved_at": datetime.utcnow().isoformat(),
        "message": f"Phương án '{selected_option}' đã được phê duyệt thành công bởi con người (HITL).",
    }

