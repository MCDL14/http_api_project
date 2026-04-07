#!/bin/bash
# DICloak HTTP API Auto Test - Linux Runner

set -euo pipefail
cd "$(dirname "$0")"

if [ -f ".venv/bin/activate" ]; then
    # shellcheck disable=SC1091
    source .venv/bin/activate
fi

if command -v python >/dev/null 2>&1; then
    PYTHON_CMD="python"
elif command -v python3 >/dev/null 2>&1; then
    PYTHON_CMD="python3"
else
    echo "Python interpreter not found. Please run ./setup.sh first."
    exit 1
fi

cleanup() {
    if [ -n "${REPORT_PID:-}" ]; then
        kill "$REPORT_PID" 2>/dev/null || true
    fi
}

trap cleanup EXIT

echo "========================================"
echo " DICloak HTTP API Test"
echo "========================================"

echo ""
echo "[Run Tests]"
set +e
"$PYTHON_CMD" run_tests.py "$@"
TEST_EXIT=$?
set -e

echo ""
echo "[Generate Report]"
"$PYTHON_CMD" generate_report_v2.py

echo ""
echo "[Start Report Server]"
"$PYTHON_CMD" serve_report.py &
REPORT_PID=$!
echo "Report server PID: $REPORT_PID"

echo ""
echo "[Feishu Notify]"
"$PYTHON_CMD" notify_feishu.py

echo ""
echo "Done! Report server is running (PID: $REPORT_PID)."
echo "Press Enter to stop report server and exit."
echo ""
read -r
kill "$REPORT_PID" 2>/dev/null || true
REPORT_PID=""
echo "Report server stopped."
exit $TEST_EXIT
