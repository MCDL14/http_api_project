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

REPORT_PID_FILE="reports/report_server.pid"
REPORT_LOG_FILE="reports/report_server.log"

is_report_server_running() {
    if [ ! -f "$REPORT_PID_FILE" ]; then
        return 1
    fi

    local pid
    pid="$(cat "$REPORT_PID_FILE" 2>/dev/null || true)"
    if [ -z "$pid" ]; then
        return 1
    fi

    kill -0 "$pid" 2>/dev/null || return 1

    local args
    args="$(ps -p "$pid" -o args= 2>/dev/null || true)"
    if [ -n "$args" ] && ! printf '%s\n' "$args" | grep -q "serve_report.py"; then
        return 1
    fi

    return 0
}

start_report_server() {
    mkdir -p reports

    if is_report_server_running; then
        REPORT_PID="$(cat "$REPORT_PID_FILE")"
        echo "Report server already running (PID: $REPORT_PID)."
        echo "Report server log: $REPORT_LOG_FILE"
        return 0
    fi

    rm -f "$REPORT_PID_FILE"
    nohup "$PYTHON_CMD" -u serve_report.py >"$REPORT_LOG_FILE" 2>&1 &
    REPORT_PID=$!
    echo "$REPORT_PID" >"$REPORT_PID_FILE"

    if command -v disown >/dev/null 2>&1; then
        disown "$REPORT_PID" 2>/dev/null || true
    fi

    sleep 1
    if kill -0 "$REPORT_PID" 2>/dev/null; then
        echo "Report server PID: $REPORT_PID"
        echo "Report server log: $REPORT_LOG_FILE"
        return 0
    fi

    echo "Report server failed to start. See $REPORT_LOG_FILE for details."
    rm -f "$REPORT_PID_FILE"
    return 1
}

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
start_report_server

echo ""
echo "[Feishu Notify]"
"$PYTHON_CMD" notify_feishu.py

echo ""
echo "Done! Report server keeps running in background."
echo "Stop it with: kill \$(cat $REPORT_PID_FILE)"
echo ""
exit $TEST_EXIT
