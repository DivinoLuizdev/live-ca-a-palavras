#!/usr/bin/env bash
# Inicia o Live Word Search: ./run.sh   (porta padrão 8000; PORT=9000 ./run.sh para mudar)
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  echo ">> Criando ambiente virtual Python…"
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -r requirements.txt

# O frontend já vem compilado em frontend/dist. Só recompila se faltar e houver Node instalado.
if [ ! -f frontend/dist/index.html ]; then
  if command -v npm >/dev/null 2>&1; then
    echo ">> Compilando frontend…"
    (cd frontend && npm install --no-audit --no-fund && npm run build)
  else
    echo "!! frontend/dist ausente e Node.js/npm não encontrado. Instale Node 18+ e rode novamente." >&2
    exit 1
  fi
fi

# Ponte TikTok (biblioteca Node tiktok-live-connector)
if command -v npm >/dev/null 2>&1; then
  if [ ! -d backend/app/live/node_bridge/node_modules/tiktok-live-connector ]; then
    echo ">> Instalando tiktok-live-connector…"
    (cd backend/app/live/node_bridge && npm install --no-audit --no-fund)
  fi
else
  echo "!! Node.js/npm não encontrado: a conexão com o TikTok Live não funcionará (instale Node 18+)." >&2
fi

PORT="${PORT:-8000}"
echo ">> Tela do jogo:  http://localhost:${PORT}/"
echo ">> Painel admin:  http://localhost:${PORT}/#/admin"
cd backend
exec python -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
