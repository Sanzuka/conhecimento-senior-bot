#!/usr/bin/env bash
# =============================================================================
# setup_mac_mini.sh — Instalação automática do NotebookLM Telegram Bot
#
# Como usar no Mac Mini:
#   1. Abra o Terminal
#   2. Cole e execute:
#      bash "/Users/$USER/Documents/NOTEBOOKLM 2026/Conhecimento Senior/notebooklm-py/setup_mac_mini.sh"
#
# O script vai:
#   ✅ Criar o ambiente Python (.venv)
#   ✅ Instalar todas as dependências
#   ✅ Configurar o bot para iniciar automaticamente no login
#   ✅ Iniciar o bot imediatamente
# =============================================================================

set -euo pipefail

# ── Cores para output legível ─────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
BOLD='\033[1m'
NC='\033[0m' # No Color

ok()   { echo -e "${GREEN}✅ $1${NC}"; }
info() { echo -e "${BLUE}ℹ️  $1${NC}"; }
warn() { echo -e "${YELLOW}⚠️  $1${NC}"; }
fail() { echo -e "${RED}❌ $1${NC}"; exit 1; }
step() { echo -e "\n${BOLD}${BLUE}▶ $1${NC}"; }

echo ""
echo -e "${BOLD}================================================${NC}"
echo -e "${BOLD}  NotebookLM Telegram Bot — Setup Mac Mini     ${NC}"
echo -e "${BOLD}================================================${NC}"
echo ""

# ── Detectar caminhos automaticamente ────────────────────────────────────────
CURRENT_USER="$(whoami)"
PROJECT_DIR="/Users/$CURRENT_USER/Documents/NOTEBOOKLM 2026/Conhecimento Senior/notebooklm-py"
VENV_DIR="$PROJECT_DIR/.venv"
PYTHON_BIN="$VENV_DIR/bin/python3"
PIP_BIN="$VENV_DIR/bin/pip"
LOG_DIR="$HOME/Library/Logs/NotebookLMBot"
PLIST_NAME="com.$CURRENT_USER.notebooklm-telegram-bot"
PLIST_PATH="$HOME/Library/LaunchAgents/$PLIST_NAME.plist"

# Configurações do bot
# ── Segredos: vêm do ambiente ou de um arquivo .env local (fora do git) ──────
# Veja .env.example. Nunca escreva o token direto neste arquivo.
if [ -f "$PROJECT_DIR/.env" ]; then set -a; . "$PROJECT_DIR/.env"; set +a; fi
: "${TELEGRAM_BOT_TOKEN:?Defina TELEGRAM_BOT_TOKEN no ambiente ou no arquivo .env (veja .env.example)}"
: "${ALLOWED_USER_IDS:?Defina ALLOWED_USER_IDS no ambiente ou no arquivo .env (veja .env.example)}"
BOT_TOKEN="$TELEGRAM_BOT_TOKEN"
ALLOWED_IDS="$ALLOWED_USER_IDS"

info "Usuário detectado: $CURRENT_USER"
info "Projeto: $PROJECT_DIR"

# ── Verificar se a pasta do projeto existe ────────────────────────────────────
step "Verificando pasta do projeto (iCloud)"

if [ ! -d "$PROJECT_DIR" ]; then
    fail "Pasta do projeto não encontrada em:\n  $PROJECT_DIR\n\n  Verifique se o iCloud terminou de sincronizar e tente novamente."
fi
ok "Pasta do projeto encontrada"

# ── Verificar e instalar Python 3.12 ─────────────────────────────────────────
step "Verificando Python 3"

# Função: encontra o melhor Python disponível (3.10+)
find_python() {
    for cmd in python3.13 python3.12 python3.11 python3.10; do
        if command -v "$cmd" &>/dev/null; then
            local v
            v=$("$cmd" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
            echo -e "${BLUE}ℹ️  Encontrado: $cmd (Python $v)${NC}" >&2
            echo "$cmd"
            return 0
        fi
    done
    return 1
}

PYTHON_CMD=""

# Tenta encontrar Python 3.10+ já instalado
if PYTHON_CMD=$(find_python); then
    ok "Python compatível encontrado: $PYTHON_CMD"
else
    # Não encontrou — precisa instalar via Homebrew
    warn "Python 3.10+ não encontrado. Versão atual do sistema: $(python3 --version 2>&1)"
    echo ""
    info "Instalando Python 3.12 via Homebrew..."
    echo ""

    # Instalar Homebrew se necessário
    if ! command -v brew &>/dev/null; then
        info "Homebrew não encontrado. Instalando Homebrew (pode pedir senha)..."
        /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

        # Adicionar brew ao PATH (Apple Silicon: /opt/homebrew, Intel: /usr/local)
        if [ -f /opt/homebrew/bin/brew ]; then
            eval "$(/opt/homebrew/bin/brew shellenv)"
            echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> "$HOME/.zprofile"
        elif [ -f /usr/local/bin/brew ]; then
            eval "$(/usr/local/bin/brew shellenv)"
        fi
        ok "Homebrew instalado"
    else
        ok "Homebrew já instalado"
    fi

    # Instalar Python 3.12
    info "Instalando Python 3.12 (pode levar alguns minutos)..."
    brew install python@3.12

    # Adicionar Python 3.12 ao PATH
    if [ -f /opt/homebrew/bin/python3.12 ]; then
        PYTHON_CMD="/opt/homebrew/bin/python3.12"
    elif [ -f /usr/local/bin/python3.12 ]; then
        PYTHON_CMD="/usr/local/bin/python3.12"
    else
        PYTHON_CMD=$(brew --prefix python@3.12)/bin/python3.12
    fi

    ok "Python 3.12 instalado: $PYTHON_CMD"
fi

PY_VERSION=$("$PYTHON_CMD" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
ok "Usando Python $PY_VERSION"

# ── Criar ambiente virtual ────────────────────────────────────────────────────
step "Criando ambiente virtual Python"

cd "$PROJECT_DIR"

if [ -d "$VENV_DIR" ] && [ -f "$PYTHON_BIN" ]; then
    ok "Ambiente virtual já existe — reutilizando"
else
    info "Criando .venv com Python $PY_VERSION..."
    "$PYTHON_CMD" -m venv "$VENV_DIR"
    ok "Ambiente virtual criado"
fi

# ── Instalar dependências ─────────────────────────────────────────────────────
step "Instalando dependências"

info "Atualizando pip..."
"$PIP_BIN" install --upgrade pip --quiet

info "Instalando python-telegram-bot..."
"$PIP_BIN" install "python-telegram-bot>=21.0" --quiet
ok "python-telegram-bot instalado"

info "Instalando notebooklm-py (modo desenvolvimento)..."
"$PIP_BIN" install -e "." --quiet
ok "notebooklm-py instalado"

info "Instalando dependências do browser (autenticação)..."
"$PIP_BIN" install "playwright>=1.40.0" --quiet
"$PYTHON_BIN" -m playwright install chromium --quiet 2>/dev/null || warn "Playwright chromium não instalado (opcional)"

ok "Todas as dependências instaladas"

# ── Verificar autenticação do NotebookLM ──────────────────────────────────────
step "Verificando autenticação do NotebookLM"

NOTEBOOKLM_HOME="$HOME/.notebooklm"
AUTH_FILE="$NOTEBOOKLM_HOME/storage_state.json"

if [ -f "$AUTH_FILE" ]; then
    ok "Autenticação encontrada em $AUTH_FILE"
else
    echo ""
    warn "Autenticação do NotebookLM NÃO encontrada!"
    echo ""
    echo -e "${BOLD}É necessário fazer login uma única vez. Execute:${NC}"
    echo ""
    echo -e "  ${YELLOW}cd \"$PROJECT_DIR\"${NC}"
    echo -e "  ${YELLOW}.venv/bin/python3 -m notebooklm auth login${NC}"
    echo ""
    echo "Após fazer login, rode este script novamente."
    echo ""
    
    # Oferecer para abrir o login agora
    read -r -p "🔐 Deseja fazer o login agora? (s/n): " resposta
    if [[ "$resposta" =~ ^[Ss]$ ]]; then
        echo ""
        info "Abrindo navegador para login..."
        "$PYTHON_BIN" -m notebooklm auth login || fail "Falha no login. Tente manualmente."
        ok "Login realizado com sucesso"
    else
        warn "Pule esta etapa e faça o login depois. O bot não funcionará sem autenticação."
    fi
fi

# ── Criar diretório de logs ───────────────────────────────────────────────────
step "Configurando logs"

mkdir -p "$LOG_DIR"
ok "Diretório de logs: $LOG_DIR"

# ── Criar LaunchAgent (serviço de inicialização automática) ───────────────────
step "Configurando inicialização automática (LaunchAgent)"

mkdir -p "$HOME/Library/LaunchAgents"

cat > "$PLIST_PATH" << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>${PLIST_NAME}</string>

    <key>ProgramArguments</key>
    <array>
        <string>${PYTHON_BIN}</string>
        <string>-m</string>
        <string>mcp_server_telegram</string>
    </array>

    <key>EnvironmentVariables</key>
    <dict>
        <key>PYTHONPATH</key>
        <string>${PROJECT_DIR}/src</string>
        <key>TELEGRAM_BOT_TOKEN</key>
        <string>${BOT_TOKEN}</string>
        <key>ALLOWED_USER_IDS</key>
        <string>${ALLOWED_IDS}</string>
        <key>NOTEBOOKLM_DOWNLOAD_DIR</key>
        <string>${HOME}/Downloads/NotebookLM</string>
        <key>HOME</key>
        <string>${HOME}</string>
    </dict>

    <key>WorkingDirectory</key>
    <string>${PROJECT_DIR}</string>

    <!-- Reiniciar automaticamente em caso de falha -->
    <key>KeepAlive</key>
    <true/>

    <!-- Iniciar automaticamente no login -->
    <key>RunAtLoad</key>
    <true/>

    <!-- Aguardar 10s antes de reiniciar após falha -->
    <key>ThrottleInterval</key>
    <integer>10</integer>

    <!-- Logs -->
    <key>StandardOutPath</key>
    <string>${LOG_DIR}/bot.log</string>
    <key>StandardErrorPath</key>
    <string>${LOG_DIR}/bot.error.log</string>
</dict>
</plist>
EOF

ok "LaunchAgent criado: $PLIST_PATH"

# ── Carregar e iniciar o serviço ──────────────────────────────────────────────
step "Iniciando o bot"

# Descarregar se já estiver carregado (evita duplicatas)
launchctl unload "$PLIST_PATH" 2>/dev/null || true

# Carregar e iniciar
launchctl load "$PLIST_PATH"

sleep 3

# Verificar se está rodando
if launchctl list | grep -q "$PLIST_NAME"; then
    ok "Bot iniciado e registrado como serviço!"
else
    warn "Serviço pode não ter iniciado. Verificando logs..."
fi

# ── Resumo final ──────────────────────────────────────────────────────────────
echo ""
echo -e "${GREEN}${BOLD}================================================${NC}"
echo -e "${GREEN}${BOLD}  ✅ Setup concluído com sucesso!              ${NC}"
echo -e "${GREEN}${BOLD}================================================${NC}"
echo ""
echo -e "${BOLD}📱 Abra o Telegram e envie /start para:${NC}"
echo -e "   ${YELLOW}@conhecedorseniorbot${NC}"
echo ""
echo -e "${BOLD}📋 Comandos úteis:${NC}"
echo ""
echo -e "  ${BLUE}Ver status do bot:${NC}"
echo -e "  launchctl list | grep notebooklm"
echo ""
echo -e "  ${BLUE}Ver logs em tempo real:${NC}"
echo -e "  tail -f \"$LOG_DIR/bot.log\""
echo ""
echo -e "  ${BLUE}Ver erros:${NC}"
echo -e "  tail -f \"$LOG_DIR/bot.error.log\""
echo ""
echo -e "  ${BLUE}Parar o bot:${NC}"
echo -e "  launchctl unload \"$PLIST_PATH\""
echo ""
echo -e "  ${BLUE}Reiniciar o bot:${NC}"
echo -e "  launchctl unload \"$PLIST_PATH\" && launchctl load \"$PLIST_PATH\""
echo ""
