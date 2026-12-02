#!/usr/bin/env bash
# =============================================================================
# setup_google_calendar.sh — Configura Google Calendar API
#
# Executa no Mac Mini (ou MacBook) UMA ÚNICA VEZ.
# Depois disso o token é renovado automaticamente.
# =============================================================================

set -euo pipefail
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BLUE='\033[0;34m'; BOLD='\033[1m'; NC='\033[0m'
ok()   { echo -e "${GREEN}✅ $1${NC}"; }
info() { echo -e "${BLUE}ℹ️  $1${NC}"; }
warn() { echo -e "${YELLOW}⚠️  $1${NC}"; }
step() { echo -e "\n${BOLD}${BLUE}▶ $1${NC}"; }

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ── Segredos: vêm do ambiente ou de um arquivo .env local (fora do git) ──────
# Veja .env.example. Nunca escreva o token direto neste arquivo.
if [ -f "$SCRIPT_DIR/.env" ]; then set -a; . "$SCRIPT_DIR/.env"; set +a; fi
: "${TELEGRAM_BOT_TOKEN:?Defina TELEGRAM_BOT_TOKEN no ambiente ou no arquivo .env (veja .env.example)}"
: "${ALLOWED_USER_IDS:?Defina ALLOWED_USER_IDS no ambiente ou no arquivo .env (veja .env.example)}"
CONFIG_DIR="$HOME/.config/notebooklm-calendar"
PYTHON="$SCRIPT_DIR/.venv/bin/python3"
PYTHONPATH="$SCRIPT_DIR/src"

echo ""
echo -e "${BOLD}================================================${NC}"
echo -e "${BOLD}  Google Calendar Setup — NotebookLM Bot       ${NC}"
echo -e "${BOLD}================================================${NC}"
echo ""

# ── Passo 1: Instrução para criar credenciais ─────────────────────────────────
step "PASSO 1 — Criar credenciais no Google Cloud Console"

echo -e "${BOLD}Siga estes passos no navegador:${NC}"
echo ""
echo -e "  ${YELLOW}1.${NC} Abra: ${BLUE}https://console.cloud.google.com${NC}"
echo -e "  ${YELLOW}2.${NC} Clique em ${BOLD}\"Selecionar projeto\"${NC} → ${BOLD}\"Novo Projeto\"${NC}"
echo -e "       Nome sugerido: ${BOLD}NotebookLM Bot${NC}"
echo ""
echo -e "  ${YELLOW}3.${NC} No menu lateral: ${BOLD}APIs e Serviços → Biblioteca${NC}"
echo -e "       Busque: ${BOLD}\"Google Calendar API\"${NC} → Ativar"
echo ""
echo -e "  ${YELLOW}4.${NC} ${BOLD}APIs e Serviços → Credenciais → Criar Credenciais${NC}"
echo -e "       Tipo: ${BOLD}\"ID do cliente OAuth 2.0\"${NC}"
echo -e "       Tipo de app: ${BOLD}\"App para computador\"${NC}"
echo -e "       Nome: ${BOLD}NotebookLM Bot${NC}"
echo ""
echo -e "  ${YELLOW}5.${NC} Clique em ${BOLD}\"Baixar JSON\"${NC} e salve o arquivo"
echo ""

# Tenta abrir automaticamente
if command -v open &>/dev/null; then
    read -r -p "🌐 Abrir Google Cloud Console agora? (s/n): " resp
    if [[ "$resp" =~ ^[Ss]$ ]]; then
        open "https://console.cloud.google.com/apis/credentials"
    fi
fi

echo ""
echo -e "${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"

# ── Passo 2: Recebe o arquivo de credenciais ──────────────────────────────────
step "PASSO 2 — Instalar o arquivo de credenciais"

mkdir -p "$CONFIG_DIR"

echo ""
echo -e "Após baixar o JSON, cole o caminho completo do arquivo abaixo."
echo -e "(Exemplo: /Users/$USER/Downloads/client_secret_12345.json)"
echo ""
read -r -p "📁 Caminho do arquivo JSON baixado: " credentials_path

# Remove aspas se o usuário colou com aspas
credentials_path="${credentials_path//\"/}"
credentials_path="${credentials_path//\'/}"

if [ ! -f "$credentials_path" ]; then
    echo -e "${RED}❌ Arquivo não encontrado: $credentials_path${NC}"
    echo "Verifique o caminho e tente novamente."
    exit 1
fi

cp "$credentials_path" "$CONFIG_DIR/credentials.json"
ok "Credenciais copiadas para $CONFIG_DIR/credentials.json"

# ── Passo 3: Faz o login OAuth ────────────────────────────────────────────────
step "PASSO 3 — Autorizar acesso ao Google Calendar"

echo ""
info "O navegador vai abrir para você autorizar o acesso."
info "Escolha sua conta Google Workspace e clique em 'Permitir'."
echo ""
read -r -p "▶ Pressione ENTER para continuar..."

PYTHONPATH="$PYTHONPATH" "$PYTHON" -m mcp_server_calendar.auth
echo ""

# ── Passo 4: Configura LaunchAgent para briefing matinal ─────────────────────
step "PASSO 4 — Configurar briefing matinal automático (7h diariamente)"

PLIST_NAME="com.$USER.notebooklm-morning-briefing"
PLIST_PATH="$HOME/Library/LaunchAgents/$PLIST_NAME.plist"

cat > "$PLIST_PATH" << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>${PLIST_NAME}</string>

    <key>ProgramArguments</key>
    <array>
        <string>${PYTHON}</string>
        <string>${SCRIPT_DIR}/morning_briefing.py</string>
    </array>

    <key>EnvironmentVariables</key>
    <dict>
        <key>PYTHONPATH</key>
        <string>${SCRIPT_DIR}/src</string>
        <key>TELEGRAM_BOT_TOKEN</key>
        <string>${TELEGRAM_BOT_TOKEN}</string>
        <key>ALLOWED_USER_IDS</key>
        <string>${ALLOWED_USER_IDS}</string>
        <key>HOME</key>
        <string>${HOME}</string>
    </dict>

    <key>WorkingDirectory</key>
    <string>${SCRIPT_DIR}</string>

    <!-- Executa todos os dias às 07:00 -->
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>7</integer>
        <key>Minute</key>
        <integer>0</integer>
    </dict>

    <key>StandardOutPath</key>
    <string>${HOME}/Library/Logs/NotebookLMBot/morning_briefing.log</string>
    <key>StandardErrorPath</key>
    <string>${HOME}/Library/Logs/NotebookLMBot/morning_briefing.error.log</string>
</dict>
</plist>
EOF

mkdir -p "$HOME/Library/Logs/NotebookLMBot"
launchctl unload "$PLIST_PATH" 2>/dev/null || true
launchctl load "$PLIST_PATH"
ok "Briefing matinal configurado para rodar todos os dias às 07:00"

# ── Passo 5: Testa o briefing agora ───────────────────────────────────────────
step "PASSO 5 — Testando o briefing agora"

echo ""
read -r -p "📱 Enviar briefing de teste no Telegram agora? (s/n): " resp
if [[ "$resp" =~ ^[Ss]$ ]]; then
    PYTHONPATH="$PYTHONPATH" \
    TELEGRAM_BOT_TOKEN="${TELEGRAM_BOT_TOKEN}" \
    ALLOWED_USER_IDS="${ALLOWED_USER_IDS}" \
    "$PYTHON" "$SCRIPT_DIR/morning_briefing.py"
fi

# ── Resumo ────────────────────────────────────────────────────────────────────
echo ""
echo -e "${GREEN}${BOLD}================================================${NC}"
echo -e "${GREEN}${BOLD}  ✅ Google Calendar configurado!             ${NC}"
echo -e "${GREEN}${BOLD}================================================${NC}"
echo ""
echo -e "${BOLD}O que foi configurado:${NC}"
echo -e "  📅 Google Calendar integrado ao Antigravity (MCP)"
echo -e "  🌅 Briefing matinal automático todos os dias às 07:00"
echo -e "  📱 Notificações via @conhecedorseniorbot"
echo ""
echo -e "${BOLD}Comandos do Antigravity agora disponíveis:${NC}"
echo -e "  'Qual minha agenda de hoje?' → usa calendar_get_today()"
echo -e "  'Tenho reunião com Locatelli?' → usa calendar_find_meeting()"
echo -e "  'Me prepara para amanhã' → usa calendar_morning_brief()"
echo ""
