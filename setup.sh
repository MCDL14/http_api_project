#!/bin/bash
# DICloak HTTP API Test - Dependency Checker & Auto Installer
# Usage: bash setup.sh

set -euo pipefail
cd "$(dirname "$0")"

VENV_DIR=".venv"
CONFIG_FILE="config/config.yaml"

echo "========================================"
echo " DICloak HTTP API Test - Setup"
echo "========================================"

# --- Check Python3 ---
echo ""
echo "[1/5] Checking Python3..."
if command -v python3 &>/dev/null; then
    PY_VER=$(python3 --version 2>&1)
    echo "  OK: $PY_VER"
else
    echo "  MISSING: python3 not found"
    echo "  Installing python3..."
    if command -v apt-get &>/dev/null; then
        sudo apt-get update && sudo apt-get install -y python3 python3-venv python3-pip
    elif command -v yum &>/dev/null; then
        sudo yum install -y python3 python3-pip
    elif command -v dnf &>/dev/null; then
        sudo dnf install -y python3 python3-pip
    else
        echo "  ERROR: Unknown package manager. Please install python3 manually."
        exit 1
    fi
    echo "  OK: $(python3 --version 2>&1)"
fi

# --- Create venv ---
echo ""
echo "[2/5] Checking virtual environment..."
if [ -d "$VENV_DIR" ] && [ -f "$VENV_DIR/bin/python" ]; then
    echo "  OK: venv already exists at $VENV_DIR"
else
    echo "  Creating virtual environment..."
    if ! python3 -m venv "$VENV_DIR" 2>/dev/null; then
        echo "  Installing python3-venv package..."
        if command -v apt-get &>/dev/null; then
            sudo apt-get install -y python3-venv
        fi
        python3 -m venv "$VENV_DIR"
    fi
    echo "  OK: venv created at $VENV_DIR"
fi

# Activate venv for this script
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"
echo "  Using: $(python --version) from $(which python)"

# --- Check pip ---
echo ""
echo "[3/5] Checking pip..."
if python -m pip --version &>/dev/null; then
    echo "  OK: $(python -m pip --version 2>&1)"
else
    echo "  Installing pip..."
    python -m ensurepip --upgrade
    echo "  OK: $(python -m pip --version 2>&1)"
fi

# --- Install Python packages ---
echo ""
echo "[4/5] Installing Python packages from requirements.txt..."
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo "  Verifying core dependencies..."
python - <<'PY'
import importlib
modules = {
    "requests": "requests",
    "pytest": "pytest",
    "allure": "allure",
    "xdist": "xdist",
    "yaml": "yaml",
}
missing = []
for display, module in modules.items():
    try:
        importlib.import_module(module)
        print(f"  OK: {display}")
    except Exception:
        print(f"  MISSING: {display}")
        missing.append(display)
if missing:
    raise SystemExit(f"Missing modules after install: {', '.join(missing)}")
PY

# --- Check firewall port ---
echo ""
echo "[5/5] Checking firewall port 9090..."

PORT=9090
if [ -f "$CONFIG_FILE" ]; then
    CONFIG_PORT=$(awk '/^[[:space:]]*port:[[:space:]]*[0-9]+/ {gsub(/ /,"",$2); print $2; exit}' "$CONFIG_FILE" || true)
    if [[ -n "${CONFIG_PORT:-}" ]]; then
        PORT="$CONFIG_PORT"
    fi
fi
PORT_OPEN=false

if command -v firewall-cmd &>/dev/null; then
    if firewall-cmd --list-ports 2>/dev/null | grep -q "${PORT}/tcp"; then
        PORT_OPEN=true
    fi
elif command -v ufw &>/dev/null; then
    if ufw status 2>/dev/null | grep -q "$PORT"; then
        PORT_OPEN=true
    fi
fi

if $PORT_OPEN; then
    echo "  OK: Port $PORT is open."
else
    echo "  WARNING: Port $PORT may not be open."
    echo "  To open it:"
    if command -v firewall-cmd &>/dev/null; then
        echo "    sudo firewall-cmd --permanent --add-port=${PORT}/tcp && sudo firewall-cmd --reload"
    elif command -v ufw &>/dev/null; then
        echo "    sudo ufw allow ${PORT}/tcp"
    else
        echo "    sudo iptables -A INPUT -p tcp --dport ${PORT} -j ACCEPT"
    fi
fi

echo ""
echo "========================================"
echo " Setup complete!"
echo " To activate venv:  source $VENV_DIR/bin/activate"
echo " To run tests:      ./run.sh"
echo " Example override:  ./run.sh --workers 3 --retry-times 5"
echo "========================================"
