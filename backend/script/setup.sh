#!/bin/bash
# scripts/setup.sh — One-command local backend setup.
# Run from backend/: bash scripts/setup.sh
set -e

echo ""
echo "========================================"
echo "  TrustGuard AI — Backend Setup"
echo "========================================"

# 1. Check Python
echo ""
echo "[1/5] Checking Python version..."
if ! python3 -c "import sys; exit(0 if sys.version_info >= (3,10) else 1)"; then
    echo "  ERROR: Python 3.10+ required."
    exit 1
fi
echo "  OK — $(python3 --version)"

# 2. Virtual environment
echo ""
echo "[2/5] Virtual environment..."
if [ ! -d "venv" ]; then
    python3 -m venv venv && echo "  Created venv/"
else
    echo "  Already exists."
fi
source venv/Scripts/activate

# 3. Dependencies
echo ""
echo "[3/5] Installing dependencies..."
pip install --upgrade pip -q
pip install -r requirements.txt -q
echo "  Done."

# 4. .env
echo ""
echo "[4/5] Environment file..."
if [ ! -f ".env" ]; then
    [ -f ".env.example" ] && cp .env.example .env && echo "  Created .env" || echo "  No .env.example — using defaults"
else
    echo "  .env already exists."
fi

# 5. Init DB
echo ""
echo "[5/5] Initialising database..."
python script/init_db.py

echo ""
echo "========================================"
echo "  Setup complete!"
echo ""
echo "  Start server:"
echo "    source venv/script/activate"
echo "    uvicorn app.main:app --reload"
echo ""
echo "  API docs: http://localhost:8000/docs"
echo "========================================"
echo ""