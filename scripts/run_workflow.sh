#!/usr/bin/env bash
# =====================================================================
#  AI-DRIVEN SOFTWARE PROJECT MANAGEMENT - PORTABLE AGENT RUNNER (BASH)
# =====================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"

if [ -f "$ROOT_DIR/.venv/bin/python" ]; then
    PYTHON_EXE="$ROOT_DIR/.venv/bin/python"
elif [ -f "$ROOT_DIR/.venv/Scripts/python.exe" ]; then
    PYTHON_EXE="$ROOT_DIR/.venv/Scripts/python.exe"
else
    PYTHON_EXE="python3"
fi

echo "====================================================================="
echo " AI-DRIVEN SOFTWARE PROJECT MANAGEMENT - PORTABLE AGENT RUNNER (CLI)"
echo "====================================================================="
echo ""

echo "Chọn chế độ thực thi Agent Workflow:"
echo " 1. Chạy Interactive Workflow (Council + ReAct Multi-agent)"
echo " 2. Chạy và xuất báo cáo Markdown (.md)"
echo " 3. Chạy và xuất Standalone Interactive Dashboard (.html)"
echo " 4. Chạy và xuất đầy đủ (Markdown + Interactive HTML Dashboard)"
read -p "Nhập lựa chọn của bạn (1-4, mặc định 4): " CHOICE

CHOICE=${CHOICE:-4}
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")

case "$CHOICE" in
    1)
        "$PYTHON_EXE" "$SCRIPT_DIR/portable_agent_workflow.py"
        ;;
    2)
        "$PYTHON_EXE" "$SCRIPT_DIR/portable_agent_workflow.py" --export "workflow_report_${TIMESTAMP}.md"
        ;;
    3)
        "$PYTHON_EXE" "$SCRIPT_DIR/portable_agent_workflow.py" --html "workflow_dashboard_${TIMESTAMP}.html"
        ;;
    *)
        "$PYTHON_EXE" "$SCRIPT_DIR/portable_agent_workflow.py" --export "workflow_report_${TIMESTAMP}.md" --html "workflow_dashboard_${TIMESTAMP}.html"
        ;;
esac

echo ""
echo "====================================================================="
echo " Hoàn tất workflow!"
echo "====================================================================="
