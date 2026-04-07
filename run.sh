#!/bin/bash
set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR"

# Create venv if needed
if [ ! -d "venv" ]; then
  echo "Creating virtual environment..."
  python3 -m venv venv
fi

# Activate venv
source venv/bin/activate

# Install / upgrade dependencies
echo "Installing dependencies..."
pip install -q --upgrade pip
pip install -q -r requirements.txt

echo ""
echo "============================================"
echo "  RAG System v2  →  http://localhost:8000"
echo "============================================"
echo ""
echo "Make sure Ollama is running:  ollama serve"
echo "Pull a model if needed:       ollama pull llama3.2"
echo ""

uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
