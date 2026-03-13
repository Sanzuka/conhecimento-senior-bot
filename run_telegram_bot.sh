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
export TELEGRAM_BOT_TOKEN="8739597790:AAEJFWApgIPbT01_89-F7eLYJw6Cg0or1eo"
export ALLOWED_USER_IDS="834367643"
export PYTHONPATH="./src"

# Diretório para salvar arquivos gerados (opcional)
export NOTEBOOKLM_DOWNLOAD_DIR="$HOME/Downloads/NotebookLM"
mkdir -p "$NOTEBOOKLM_DOWNLOAD_DIR"

echo "🤖 Iniciando NotebookLM Telegram Bot..."
echo "👤 Usuários autorizados: $ALLOWED_USER_IDS"
echo "📁 Downloads: $NOTEBOOKLM_DOWNLOAD_DIR"
echo ""

exec .venv/bin/python3 -m mcp_server_telegram
