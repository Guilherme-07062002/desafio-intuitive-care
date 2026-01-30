#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$ROOT_DIR/.venv"
PYTHON="$VENV_DIR/bin/python"

ensure_venv() {
  if [[ ! -d "$VENV_DIR" ]]; then
    echo "Criando venv..."
    python3 -m venv "$VENV_DIR"
  fi
}

ensure_venv

echo "Instalando dependências (etapa 1/2)..."
"$PYTHON" -m pip install -r "$ROOT_DIR/1-integracao-api/requirements.txt"

echo "Instalando dependências (backend)..."
"$PYTHON" -m pip install -r "$ROOT_DIR/4-interface-e-api/backend/requirements.txt"

echo "Rodando etapa 1 (integração)..."
"$PYTHON" "$ROOT_DIR/1-integracao-api/main.py"

echo "Rodando etapa 2 (transformação)..."
"$PYTHON" "$ROOT_DIR/2-transformacao-validacao/main.py"

echo "Subindo backend..."
cd "$ROOT_DIR/4-interface-e-api/backend"
"$PYTHON" -m uvicorn main:app --reload --port 8000 > "$ROOT_DIR/backend.log" 2>&1 &
BACK_PID=$!

echo "Instalando dependências do frontend..."
cd "$ROOT_DIR/4-interface-e-api/frontend"
if [[ ! -d node_modules ]]; then
  npm install
fi

echo "Subindo frontend..."
npm run dev > "$ROOT_DIR/frontend.log" 2>&1 &
FRONT_PID=$!

cat <<EOF
Tudo pronto.
- Frontend: http://localhost:5173
- Backend: http://localhost:8000
Logs: backend.log, frontend.log
PIDs: backend=$BACK_PID frontend=$FRONT_PID
EOF
