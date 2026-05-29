# Conhecimento Senior Bot — Guia de Instalação via GitHub

Vídeo de onboarding para instalar o bot a partir do repositório GitHub.

---

## Roteiro do Vídeo

### Cena 1 — Introdução (0:00–0:30)

**O que é o Conhecimento Senior Bot?**

Um bot do Telegram alimentado pelo Google NotebookLM que permite:
- Consultar notebooks de conhecimento via chat no Telegram
- Gerar podcasts, quizzes, flashcards e infográficos com IA
- Automatizar pesquisa e organização do conhecimento pessoal
- Bot disponível como: **@conhecedorseniorbot**

---

### Cena 2 — Pré-requisitos (0:30–1:00)

Antes de instalar, certifique-se de ter:

| Requisito | Versão mínima |
|---|---|
| Python | 3.10+ (recomendado: 3.12) |
| Git | qualquer versão recente |
| Conta Google | com acesso ao notebooklm.google.com |
| Token do Bot Telegram | obtido via @BotFather |
| macOS / Linux | Mac Mini ou qualquer sistema Unix |

---

### Cena 3 — Clonar o Repositório (1:00–1:30)

Abra o Terminal e execute:

```bash
git clone https://github.com/sanzuka/conhecimento-senior-bot.git
cd conhecimento-senior-bot
```

---

### Cena 4 — Instalação Automática (Mac Mini) (1:30–2:30)

Use o script de setup para instalação completa e automática:

```bash
bash setup_mac_mini.sh
```

O script irá automaticamente:
- Detectar ou instalar Python 3.10+
- Criar o ambiente virtual `.venv`
- Instalar todas as dependências (`python-telegram-bot`, `notebooklm-py`, `playwright`)
- Configurar o LaunchAgent para iniciar o bot automaticamente no login
- Iniciar o bot imediatamente

---

### Cena 5 — Instalação Manual (alternativa) (2:30–3:30)

Para quem preferir controle total:

```bash
# Criar ambiente virtual
python3 -m venv .venv
source .venv/bin/activate

# Instalar dependências
pip install --upgrade pip
pip install "python-telegram-bot>=21.0"
pip install -e "."
pip install "playwright>=1.40.0"
python -m playwright install chromium
```

---

### Cena 6 — Autenticar no NotebookLM (3:30–4:30)

Execute o comando de login (abre o navegador automaticamente):

```bash
.venv/bin/python3 -m notebooklm auth login
```

1. O navegador abrirá com a tela de login do Google
2. Faça login com sua conta Google
3. A sessão fica salva em `~/.notebooklm/storage_state.json`
4. **Só é necessário fazer isso uma única vez**

---

### Cena 7 — Configurar o Token do Telegram (4:30–5:00)

Copie e edite o arquivo de configuração:

```bash
cp .env.example .env
```

Edite `.env` com seus dados:
- `TELEGRAM_BOT_TOKEN` — Token do bot (obtido no @BotFather)
- `ALLOWED_USER_IDS` — Seu ID do Telegram (use @userinfobot para descobrir)

---

### Cena 8 — Iniciar o Bot (5:00–5:30)

**Início manual:**
```bash
./run_telegram_bot.sh
```

**Início automático no login (Mac Mini — já configurado pelo setup_mac_mini.sh):**
```bash
launchctl list | grep notebooklm
```

---

### Cena 9 — Monitoramento e Logs (5:30–6:00)

```bash
# Ver logs em tempo real
tail -f ~/Library/Logs/NotebookLMBot/bot.log

# Ver erros
tail -f ~/Library/Logs/NotebookLMBot/bot.error.log

# Parar o bot
launchctl unload ~/Library/LaunchAgents/com.$USER.notebooklm-telegram-bot.plist

# Reiniciar o bot
launchctl unload ~/Library/LaunchAgents/com.$USER.notebooklm-telegram-bot.plist
launchctl load  ~/Library/LaunchAgents/com.$USER.notebooklm-telegram-bot.plist
```

---

### Cena 10 — Testando o Bot (6:00–6:30)

Abra o Telegram e envie `/start` para **@conhecedorseniorbot**

O bot responderá com uma mensagem de boas-vindas e os comandos disponíveis.

---

### Cena 11 — Solução de Problemas (6:30–7:00)

| Problema | Solução |
|---|---|
| Bot não responde | Verifique se o `TELEGRAM_BOT_TOKEN` está correto |
| Erro de autenticação | Repita `notebooklm auth login` |
| Python não encontrado | Instale via Homebrew: `brew install python@3.12` |
| Dependências faltando | Execute novamente `pip install -e "."` |
| iCloud não sincronizou | Aguarde a sincronização antes de rodar o setup |
| Porta já em uso | Verifique se não há outra instância do bot rodando |

---

### Cena 12 — Conclusão (7:00–7:30)

**Seu Conhecimento Senior Bot está instalado e funcionando!**

- Repositório: [github.com/sanzuka/conhecimento-senior-bot](https://github.com/sanzuka/conhecimento-senior-bot)
- Bot Telegram: @conhecedorseniorbot
- Documentação completa: pasta `docs/`
- Problemas? Abra uma issue no GitHub

---

## Recursos

- [CLI Reference](cli-reference.md)
- [Configuração](configuration.md)
- [Troubleshooting](troubleshooting.md)
- [Desenvolvimento](development.md)
