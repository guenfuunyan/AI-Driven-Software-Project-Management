#!/usr/bin/env python3
"""
Portable Agent Workflow Runner (Đóng gói Workflow AI Agent Di Động)
==================================================================
Script này cho phép thực thi trọn vẹn chu trình Multi-Agent Software Project Management
dưới dạng workflow di động (standalone CLI runner), không phụ thuộc vào giao diện web.

Các tác vụ tự chủ (Autonomous Tasks):
1. Requirement Engineering Agent: Thẩm định và chuẩn hóa User Story.
2. Story Point Planning Agent: Ước lượng độ phức tạp Fibonacci & kiểm toán Velocity.
3. Task Decomposition Agent: Phân rã Subtasks kỹ thuật (Frontend, Backend, DB, QA).
4. Risk Sentinel Agent: Quét rủi ro tiến độ, nợ kỹ thuật và độ lệch tải.
5. Multi-Agent Deliberation Suite: Hội đồng 3 Agent (PO, Tech Lead, Scrum Master) tranh luận và giải quyết mâu thuẫn.
6. Governance & Autonomous Actions: Đề xuất commit vào CSDL và xuất báo cáo di động (Markdown/JSON).

Cách sử dụng:
    python scripts/portable_agent_workflow.py --interactive
    python scripts/portable_agent_workflow.py --project-id 1 --story "Tích hợp cổng thanh toán trực tuyến"
    python scripts/portable_agent_workflow.py --export report.md
"""

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Thêm đường dẫn ai-service vào sys.path để tái sử dụng toàn bộ Agent Runtime
BASE_DIR = Path(__file__).resolve().parent.parent
AI_SERVICE_DIR = BASE_DIR / "ai-service"
sys.path.insert(0, str(AI_SERVICE_DIR))

try:
    from sqlmodel import Session, select
    from app.db import engine, init_db
    from app.models import Project, Sprint, UserStory, Task, AIAgent
    from app.services import ai_service, orchestration_service
    from app.services.agent_runtime import (
        AGENT_PERSONAS,
        tool_inspect_project,
        tool_inspect_sprint_backlog,
        tool_analyze_team_capacity,
        tool_calculate_historical_velocity,
        execute_autonomous_action,
        rollback_autonomous_action,
    )
except ImportError as err:
    print(f"[ERROR] Không thể nạp module Agent Runtime từ ai-service: {err}")
    print("Vui lòng đảm bảo môi trường Python đã cài đặt đầy đủ dependencies.")
    sys.exit(1)


# Màu sắc cho Terminal CLI
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    ENDC = '\033[0m'


def print_banner():
    print(f"{Colors.CYAN}{Colors.BOLD}")
    print("=" * 75)
    print("   AI-DRIVEN AGILE PM - PORTABLE AGENT WORKFLOW RUNNER")
    print("   Mô hình Điều phối Đa Agent Tự chủ (HITL / HOTL / HOOL Governance)")
    print("=" * 75 + f"{Colors.ENDC}\n")


async def run_portable_workflow(
    user_story: str,
    project_id: int = 1,
    sprint_id: int = None,
    user_id: int = 1,
    auto_execute_hitl: bool = False,
    output_file: str = None,
    html_file: str = None,
):
    init_db()
    results_summary = {
        "started_at": datetime.utcnow().isoformat(),
        "input_user_story": user_story,
        "project_id": project_id,
        "agents_executed": [],
        "autonomous_actions": [],
        "deliberation": None,
    }

    with Session(engine) as session:
        # Kiểm tra thông tin Project
        project = session.get(Project, project_id)
        project_name = project.name if project else f"Project #{project_id}"
        print(f"{Colors.BLUE}[+] Dự án đích:{Colors.ENDC} {project_name} (ID: {project_id})")
        print(f"{Colors.BLUE}[+] User Story đầu vào:{Colors.ENDC} \"{user_story}\"\n")

        # ----------------------------------------------------------------------
        # BƯỚC 1: Requirement Engineering Agent
        # ----------------------------------------------------------------------
        print(f"{Colors.YELLOW}[1/5] Kích hoạt: Requirement Engineering Agent...{Colors.ENDC}")
        req_res = await ai_service.analyze_requirement(session, user_story, user_id, project_id)
        results_summary["agents_executed"].append({
            "agent": "Requirement Engineering Agent",
            "governance": req_res.get("governance", {}),
            "summary": req_res.get("analysis", {}).get("summary", ""),
            "complexity": req_res.get("analysis", {}).get("estimated_complexity", ""),
            "priority_score": req_res.get("analysis", {}).get("priority_score", 0),
        })
        print(f"   -> Kết quả: {req_res.get('analysis', {}).get('estimated_complexity', '')} | Ưu tiên: {req_res.get('analysis', {}).get('priority_score', 0)}")
        print(f"   -> Governance: {req_res.get('governance', {}).get('mode', 'HOTL')} (Risk: {req_res.get('governance', {}).get('risk_score', 0):.2f})")

        # ----------------------------------------------------------------------
        # BƯỚC 2: Story Point Estimation Agent
        # ----------------------------------------------------------------------
        print(f"\n{Colors.YELLOW}[2/5] Kích hoạt: Story Point Estimation Agent...{Colors.ENDC}")
        plan_res = await ai_service.estimate_story_points(session, user_story, user_id, project_id)
        sp_points = plan_res.get("story_points", 3)
        results_summary["agents_executed"].append({
            "agent": "Story Point Estimation Agent",
            "story_points": sp_points,
            "rationale": plan_res.get("rationale", ""),
            "action_record_id": plan_res.get("action_record_id"),
        })
        print(f"   -> Ước lượng: {sp_points} Fibonacci Story Points")
        print(f"   -> Cơ sở: {plan_res.get('rationale', '')[:90]}...")

        # ----------------------------------------------------------------------
        # BƯỚC 3: Task Decomposition Agent
        # ----------------------------------------------------------------------
        print(f"\n{Colors.YELLOW}[3/5] Kích hoạt: Task Decomposition Agent...{Colors.ENDC}")
        task_res = await ai_service.breakdown_story(session, user_story, user_id, project_id)
        tasks_list = task_res.get("tasks", [])
        action_rec_id = task_res.get("action_record_id")
        action_status = task_res.get("action_status", "pending")
        results_summary["agents_executed"].append({
            "agent": "Task Decomposition Agent",
            "tasks_count": len(tasks_list),
            "action_record_id": action_rec_id,
            "action_status": action_status,
        })
        print(f"   -> Phân rã thành: {len(tasks_list)} Subtasks kỹ thuật")
        for i, t in enumerate(tasks_list[:4], 1):
            print(f"      {i}. {t.get('title', '')} ({t.get('estimated_hours', 4)}h - {t.get('collaboration_mode', 'HOTL')})")

        # ----------------------------------------------------------------------
        # BƯỚC 4: Risk Sentinel Agent
        # ----------------------------------------------------------------------
        print(f"\n{Colors.YELLOW}[4/5] Kích hoạt: Risk Sentinel Agent...{Colors.ENDC}")
        risk_res = await ai_service.detect_risks(session, project_id, user_story, user_id)
        risks_found = risk_res.get("risks", [])
        results_summary["agents_executed"].append({
            "agent": "Risk Sentinel Agent",
            "risks_detected": len(risks_found),
            "action_record_id": risk_res.get("action_record_id"),
        })
        print(f"   -> Phát hiện: {len(risks_found)} rủi ro tiềm ẩn")
        for r in risks_found[:3]:
            print(f"      * [{r.get('category', 'tech')}] {r.get('title', '')} (P: {r.get('probability', 0.5)}, I: {r.get('impact', 0.5)})")

        # ----------------------------------------------------------------------
        # BƯỚC 5: Autonomous Multi-Agent Deliberation Suite
        # ----------------------------------------------------------------------
        print(f"\n{Colors.YELLOW}[5/5] Hội đồng Đa Agent Tranh biện (PO vs Tech Lead vs Scrum Master)...{Colors.ENDC}")
        delib_res = await orchestration_service.execute_multi_agent_deliberation(
            session=session,
            user_story=user_story,
            project_id=project_id,
            sprint_id=sprint_id,
            user_id=user_id,
        )
        results_summary["deliberation"] = {
            "conflict_level": delib_res.get("conflict_level"),
            "conflict_severity": delib_res.get("conflict_severity"),
            "governance_mode": delib_res.get("governance_mode"),
            "final_verdict": delib_res.get("final_verdict"),
            "reconciled_points": delib_res.get("reconciled_points"),
            "consensus_summary": delib_res.get("consensus_summary"),
        }
        print(f"   -> Mức độ mâu thuẫn: {delib_res.get('conflict_level')} (Điểm: {delib_res.get('conflict_severity', 0):.2f})")
        print(f"   -> Giao thức quản trị: {delib_res.get('governance_mode')}")
        print(f"   -> Điểm Story Point hòa giải: {delib_res.get('reconciled_points')} SP")
        print(f"   -> Phán quyết: {delib_res.get('final_verdict')}")
        print(f"   -> Tóm tắt đồng thuận:\n      \"{delib_res.get('consensus_summary', '')}\"")

        # ----------------------------------------------------------------------
        # QUẢN TRỊ HÀNH ĐỘNG TỰ CHỦ (AUTONOMOUS ACTIONS EXECUTION)
        # ----------------------------------------------------------------------
        print(f"\n{Colors.GREEN}{Colors.BOLD}=== QUẢN TRỊ HÀNH ĐỘNG TỰ CHỦ (AUTONOMOUS GOVERNANCE) ==={Colors.ENDC}")
        if action_rec_id:
            print(f"Đề xuất tạo {len(tasks_list)} Subtasks vào CSDL (Action ID #{action_rec_id}) - Trạng thái: {action_status}")
            if auto_execute_hitl and action_status != "executed":
                print(f"{Colors.CYAN}[i] Kích hoạt cờ --auto-execute: Đang commit Subtasks vào CSDL...{Colors.ENDC}")
                exec_res = execute_autonomous_action(session, action_rec_id, user_id, "Tự động phê duyệt qua Portable CLI Workflow")
                print(f"{Colors.GREEN}[✓] Đã tạo thành công {exec_res.get('execution_result', {}).get('count', 0)} tasks vào CSDL!{Colors.ENDC}")
                results_summary["autonomous_actions"].append(exec_res)
            elif action_status == "executed":
                print(f"{Colors.GREEN}[✓] Hành động đã được thực thi tự động (HOOL Protocol với Rollback Snapshot).{Colors.ENDC}")
            else:
                print(f"{Colors.YELLOW}[!] Hành động đang ở trạng thái PENDING (HITL Protocol). Có thể duyệt qua web hoặc CLI.{Colors.ENDC}")

    # Xuất báo cáo nếu được yêu cầu
    if output_file:
        export_workflow_report(results_summary, output_file)
        print(f"\n{Colors.GREEN}[✓] Đã xuất báo cáo workflow di động ra: {output_file}{Colors.ENDC}")

    if html_file:
        export_html_report(results_summary, html_file)
        print(f"\n{Colors.GREEN}[✓] Đã xuất giao diện Dashboard tương tác di động ra: {html_file}{Colors.ENDC}")

    return results_summary


def export_html_report(data: dict, file_path: str):
    """Xuất kết quả workflow thành file HTML Standalone tương tác di động."""
    out_path = Path(file_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    
    delib = data.get("deliberation") or {}
    agents = data.get("agents_executed", [])
    story = data.get("input_user_story", "")
    started_at = data.get("started_at", "")
    project_id = data.get("project_id", 1)

    agent_cards_html = ""
    for a in agents:
        agent_name = a.get("agent", "Agent")
        details_html = ""
        for k, v in a.items():
            if k != "agent":
                val_str = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)
                details_html += f"<li><strong>{k}:</strong> <span class='val'>{val_str}</span></li>"

        agent_cards_html += f"""
        <div class="agent-card">
            <div class="agent-header">
                <span class="icon">🤖</span>
                <h3>{agent_name}</h3>
            </div>
            <ul class="agent-details">
                {details_html}
            </ul>
        </div>
        """

    html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AI Project Management - Portable Agent Report</title>
    <style>
        :root {{
            --bg: #0b0f19;
            --surface: #131b2e;
            --surface-hover: #1e293b;
            --border: #263554;
            --text: #f1f5f9;
            --muted: #94a3b8;
            --primary: #38bdf8;
            --purple: #a855f7;
            --green: #22c55e;
            --amber: #f59e0b;
            --red: #ef4444;
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
            background: var(--bg);
            color: var(--text);
            line-height: 1.6;
            padding: 2rem 1rem;
        }}
        .container {{
            max-width: 1000px;
            margin: 0 auto;
        }}
        header {{
            background: linear-gradient(135deg, #1e1b4b, #0f172a);
            border: 1px solid var(--border);
            border-top: 4px solid var(--purple);
            border-radius: 12px;
            padding: 2rem;
            margin-bottom: 2rem;
            box-shadow: 0 10px 25px rgba(0,0,0,0.5);
        }}
        h1 {{
            font-size: 1.8rem;
            margin-bottom: 0.5rem;
            color: #fff;
            display: flex;
            align-items: center;
            gap: 0.75rem;
        }}
        .meta {{
            display: flex;
            flex-wrap: wrap;
            gap: 1.5rem;
            margin-top: 1rem;
            font-size: 0.85rem;
            color: var(--muted);
            border-top: 1px solid var(--border);
            padding-top: 1rem;
        }}
        .story-box {{
            background: rgba(168, 85, 247, 0.1);
            border: 1px solid rgba(168, 85, 247, 0.3);
            border-radius: 8px;
            padding: 1rem;
            margin-top: 1rem;
            font-size: 1rem;
            color: #e9d5ff;
        }}
        h2 {{
            font-size: 1.35rem;
            margin: 2rem 0 1rem;
            color: var(--primary);
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }}
        .grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
            gap: 1.25rem;
        }}
        .agent-card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 1.25rem;
            transition: transform 0.2s, border-color 0.2s;
        }}
        .agent-card:hover {{
            border-color: var(--primary);
            transform: translateY(-2px);
        }}
        .agent-header {{
            display: flex;
            align-items: center;
            gap: 0.5rem;
            margin-bottom: 0.85rem;
            border-bottom: 1px solid var(--border);
            padding-bottom: 0.65rem;
        }}
        .agent-header h3 {{
            font-size: 1.05rem;
            color: #fff;
        }}
        .agent-details {{
            list-style: none;
            display: flex;
            flex-direction: column;
            gap: 0.4rem;
            font-size: 0.85rem;
        }}
        .agent-details strong {{
            color: var(--muted);
        }}
        .agent-details .val {{
            color: #cbd5e1;
            word-break: break-word;
        }}
        .delib-card {{
            background: linear-gradient(135deg, rgba(30, 41, 59, 0.8), rgba(15, 23, 42, 0.9));
            border: 1px solid var(--purple);
            border-radius: 12px;
            padding: 1.5rem;
            margin-top: 1rem;
        }}
        .delib-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 1rem;
            margin: 1rem 0;
            background: rgba(0,0,0,0.25);
            padding: 1rem;
            border-radius: 8px;
        }}
        .badge {{
            display: inline-block;
            padding: 0.25rem 0.65rem;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 700;
        }}
        .badge-hitl {{ background: rgba(168, 85, 247, 0.2); color: #c084fc; border: 1px solid #a855f7; }}
        .badge-hotl {{ background: rgba(56, 189, 248, 0.2); color: #38bdf8; border: 1px solid #0284c7; }}
        .badge-hool {{ background: rgba(34, 197, 94, 0.2); color: #4ade80; border: 1px solid #22c55e; }}
        .quote {{
            border-left: 4px solid var(--purple);
            padding-left: 1rem;
            margin-top: 1rem;
            color: #e2e8f0;
            font-style: italic;
        }}
        footer {{
            text-align: center;
            margin-top: 3rem;
            color: var(--muted);
            font-size: 0.8rem;
            border-top: 1px solid var(--border);
            padding-top: 1.5rem;
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>⚡ Báo Cáo Thực Thi Multi-Agent Workflow Di Động</h1>
            <p style="color: var(--muted); font-size: 0.95rem;">Hệ thống Quản lý Dự án Phần mềm Hướng Agentic (Autonomous Multi-Agent PM Suite)</p>
            <div class="story-box">
                <strong>User Story Đã Xử Lý:</strong><br>"{story}"
            </div>
            <div class="meta">
                <div>📌 <strong>Dự án:</strong> #{project_id}</div>
                <div>🕒 <strong>Thời gian:</strong> {started_at}</div>
                <div>⚙️ <strong>Chế độ:</strong> Standalone Portable Runner</div>
            </div>
        </header>

        <h2>🤖 1. Chuỗi Các Agent Chuyên Trách Đã Thực Thi</h2>
        <div class="grid">
            {agent_cards_html}
        </div>

        <h2>⚖️ 2. Hội Đồng Đa Agent Tranh Biện & Hòa Giải Mâu Thuẫn</h2>
        <div class="delib-card">
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 0.5rem;">
                <h3 style="color: #c084fc;">Hội đồng PO vs Tech Lead vs Scrum Master</h3>
                <span class="badge badge-hitl">Giao thức {delib.get('governance_mode', 'HITL')}</span>
            </div>
            <div class="delib-grid">
                <div>
                    <span style="color: var(--muted); font-size: 0.8rem;">Mức độ mâu thuẫn</span><br>
                    <strong style="color: var(--amber);">{delib.get('conflict_level', 'NONE')} ({delib.get('conflict_severity', 0):.2f})</strong>
                </div>
                <div>
                    <span style="color: var(--muted); font-size: 0.8rem;">Story Points Hòa giải</span><br>
                    <strong style="color: var(--green); font-size: 1.2rem;">{delib.get('reconciled_points', 5)} SP</strong>
                </div>
                <div>
                    <span style="color: var(--muted); font-size: 0.8rem;">Chiến lược Phán quyết</span><br>
                    <strong style="color: var(--primary);">{delib.get('final_verdict', 'PHASED_DELIVERY')}</strong>
                </div>
            </div>
            <div class="quote">
                "{delib.get('consensus_summary', 'Đạt đồng thuận cân bằng giữa giá trị nghiệp vụ, năng lực nhóm và tiêu chuẩn kỹ thuật.')}"
            </div>
        </div>

        <footer>
            Báo cáo được sinh tự động bởi <strong>Portable Agent Workflow Runner</strong> • Tương thích mọi trình duyệt Desktop & Mobile
        </footer>
    </div>
</body>
</html>
"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)


def export_workflow_report(data: dict, file_path: str):
    """Xuất kết quả workflow thành file Markdown, JSON hoặc HTML."""
    out_path = Path(file_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if file_path.endswith(".html"):
        export_html_report(data, file_path)
    elif file_path.endswith(".json"):
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    else:
        # Xuất Markdown
        md = f"""# BÁO CÁO THỰC THI WORKFLOW ĐA AGENT (PORTABLE REPORT)
- **Thời gian chạy**: `{data.get('started_at')}`
- **Dự án**: ID #{data.get('project_id')}
- **User Story**: "{data.get('input_user_story')}"

---

## 1. Kết Quả Thực Thi Chuỗi Agent Chuyên Trách
"""
        for a in data.get("agents_executed", []):
            md += f"### 🤖 {a.get('agent')}\n"
            for k, v in a.items():
                if k != "agent":
                    md += f"- **{k}**: {v}\n"
            md += "\n"

        delib = data.get("deliberation") or {}
        md += f"""## 2. Hội Đồng Đa Agent Tranh Biện & Hòa Giải
- **Mức độ mâu thuẫn**: `{delib.get('conflict_level')}` (Severity: `{delib.get('conflict_severity')}`)
- **Giao thức Quản trị**: `{delib.get('governance_mode')}`
- **Điểm hòa giải đồng thuận**: `{delib.get('reconciled_points')} Story Points`
- **Chiến lược**: `{delib.get('final_verdict')}`
- **Tóm tắt phán quyết**:
  > {delib.get('consensus_summary')}

---
*Báo cáo được sinh tự động bởi Portable Agent Workflow Runner.*
"""
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(md)


def main():
    parser = argparse.ArgumentParser(description="Portable Agent Workflow Runner cho Agile PM")
    parser.add_argument("--story", "-s", type=str, default="Là người dùng, tôi muốn tích hợp cổng thanh toán trực tuyến và ví điện tử, xử lý realtime trong 3 ngày.", help="User Story cần phân tích")
    parser.add_argument("--project-id", "-p", type=int, default=1, help="ID của Project trong CSDL")
    parser.add_argument("--sprint-id", type=int, default=None, help="ID của Sprint")
    parser.add_argument("--auto-execute", action="store_true", help="Tự động phê duyệt các action HITL vào CSDL")
    parser.add_argument("--export", "-e", type=str, default=None, help="Đường dẫn file xuất báo cáo (.md hoặc .json)")
    parser.add_argument("--html", type=str, default=None, help="Đường dẫn file xuất Standalone Interactive HTML Dashboard (.html)")
    parser.add_argument("--interactive", "-i", action="store_true", help="Chạy ở chế độ tương tác từng bước")

    args = parser.parse_args()
    print_banner()

    story = args.story
    if args.interactive:
        print(f"{Colors.CYAN}--- CHẾ ĐỘ TƯƠNG TÁC (INTERACTIVE MODE) ---{Colors.ENDC}")
        user_input = input("Nhập User Story cần phân tích (hoặc Enter để lấy mặc định): ").strip()
        if user_input:
            story = user_input

    # Nếu không truyền cả export lẫn html, mặc định xuất ra report.md
    export_path = args.export
    if not export_path and not args.html:
        export_path = "portable_workflow_report.md"

    asyncio.run(run_portable_workflow(
        user_story=story,
        project_id=args.project_id,
        sprint_id=args.sprint_id,
        auto_execute_hitl=args.auto_execute,
        output_file=export_path,
        html_file=args.html,
    ))


if __name__ == "__main__":
    main()
