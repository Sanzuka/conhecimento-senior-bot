#!/usr/bin/env bash
# run_telegram_bot.sh — Inicia o NotebookLM Telegram Bot
# 
# Uso:
#   chmod +x run_telegram_bot.sh
#   ./run_telegram_bot.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ── Variáveis de Ambiente ───────────────────────────────────────────────────
# ── Segredos: vêm do ambiente ou de um arquivo .env local (fora do git) ──────
# Veja .env.example. Nunca escreva o token direto neste arquivo.
if [ -f "$SCRIPT_DIR/.env" ]; then set -a; . "$SCRIPT_DIR/.env"; set +a; fi
: "${TELEGRAM_BOT_TOKEN:?Defina TELEGRAM_BOT_TOKEN no ambiente ou no arquivo .env (veja .env.example)}"
: "${ALLOWED_USER_IDS:?Defina ALLOWED_USER_IDS no ambiente ou no arquivo .env (veja .env.example)}"
export TELEGRAM_BOT_TOKEN ALLOWED_USER_IDS
export PYTHONPATH="./src"

# Diretório para salvar arquivos gerados (opcional)
export NOTEBOOKLM_DOWNLOAD_DIR="$HOME/Downloads/NotebookLM"
mkdir -p "$NOTEBOOKLM_DOWNLOAD_DIR"

echo "🤖 Iniciando NotebookLM Telegram Bot..."
echo "👤 Usuários autorizados: $ALLOWED_USER_IDS"
echo "📁 Downloads: $NOTEBOOKLM_DOWNLOAD_DIR"
echo ""

exec .venv/bin/python3 -m mcp_server_telegram
