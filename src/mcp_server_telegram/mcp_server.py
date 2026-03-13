"""
MCP Server do Telegram — expõe ferramentas de Telegram para agentes de IA (como Antigravity).

Ferramentas disponíveis para o Antigravity usar:
    - telegram_notify: Envia uma mensagem de texto para o usuário autorizado
    - telegram_send_file: Envia um arquivo (PDF, markdown, imagem) para o usuário
    - telegram_send_audio: Envia um arquivo de áudio para o usuário

Uso como MCP Server (no mcp_config.json do Antigravity):
    {
      "telegram-agent-python": {
        "command": "python3",
        "args": ["-m", "mcp_server_telegram.mcp_server"],
        "env": {
          "PYTHONPATH": "./src",
          "TELEGRAM_BOT_TOKEN": "<token>",
          "ALLOWED_USER_IDS": "<user_id>"
        }
      }
    }
"""

import asyncio
import os
import logging

from fastmcp import FastMCP

logger = logging.getLogger(__name__)

mcp = FastMCP("Telegram Notifier")

# ── Utilitário: pega o primeiro user_id autorizado como destinatário padrão ────
def _default_user_id() -> int:
    raw = os.environ.get("ALLOWED_USER_IDS", "")
    ids = [int(x.strip()) for x in raw.split(",") if x.strip()]
    if not ids:
        raise ValueError("ALLOWED_USER_IDS não configurado.")
    return ids[0]


def _get_token() -> str:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise ValueError("TELEGRAM_BOT_TOKEN não configurado.")
    return token


# ── Ferramenta 1: Enviar mensagem de texto ────────────────────────────────────
@mcp.tool()
async def telegram_notify(message: str, parse_markdown: bool = False) -> str:
    """
    Envia uma mensagem de texto para o usuário via Telegram.

    Use esta ferramenta para:
    - Notificar o usuário quando uma tarefa longa foi concluída
    - Enviar resultados, resumos ou alertas importantes
    - Manter o usuário informado sobre pipelines em execução

    Args:
        message: Texto da mensagem a enviar (suporta markdown simples)
        parse_markdown: Se True, formata como Markdown no Telegram
    """
    from telegram import Bot
    from telegram.constants import ParseMode

    token = _get_token()
    user_id = _default_user_id()

    bot = Bot(token=token)
    async with bot:
        parse_mode = ParseMode.MARKDOWN if parse_markdown else None
        # Trunca mensagens muito longas (limite Telegram: 4096 chars)
        if len(message) > 4000:
            message = message[:4000] + "\n\n…_(mensagem truncada)_"
        await bot.send_message(
            chat_id=user_id,
            text=message,
            parse_mode=parse_mode,
        )

    return f"✅ Mensagem enviada para o usuário {user_id}."


# ── Ferramenta 2: Enviar arquivo ──────────────────────────────────────────────
@mcp.tool()
async def telegram_send_file(file_path: str, caption: str = "") -> str:
    """
    Envia um arquivo para o usuário via Telegram.

    Use esta ferramenta para:
    - Enviar relatórios gerados (PDF, Markdown, HTML)
    - Enviar resultados de pipelines (quiz, flashcards, briefings)
    - Compartilhar qualquer arquivo gerado durante uma tarefa

    Args:
        file_path: Caminho absoluto para o arquivo a ser enviado
        caption: Legenda opcional para o arquivo
    """
    from telegram import Bot

    token = _get_token()
    user_id = _default_user_id()

    if not os.path.exists(file_path):
        return f"❌ Arquivo não encontrado: {file_path}"

    file_size = os.path.getsize(file_path)
    if file_size > 50 * 1024 * 1024:  # 50MB limite do Telegram
        return f"❌ Arquivo muito grande ({file_size / 1024 / 1024:.1f}MB). Limite: 50MB."

    bot = Bot(token=token)
    async with bot:
        with open(file_path, "rb") as f:
            await bot.send_document(
                chat_id=user_id,
                document=f,
                filename=os.path.basename(file_path),
                caption=caption or f"📎 {os.path.basename(file_path)}",
            )

    return f"✅ Arquivo '{os.path.basename(file_path)}' enviado para o usuário {user_id}."


# ── Ferramenta 3: Enviar áudio ────────────────────────────────────────────────
@mcp.tool()
async def telegram_send_audio(file_path: str, title: str = "", caption: str = "") -> str:
    """
    Envia um arquivo de áudio para o usuário via Telegram.

    Use esta ferramenta para:
    - Enviar podcasts gerados pelo NotebookLM após um pipeline
    - Notificar com áudio quando um processo demorado termina

    Args:
        file_path: Caminho absoluto para o arquivo de áudio (.wav, .mp3, .ogg)
        title: Título do áudio exibido no Telegram
        caption: Legenda opcional
    """
    from telegram import Bot

    token = _get_token()
    user_id = _default_user_id()

    if not os.path.exists(file_path):
        return f"❌ Arquivo de áudio não encontrado: {file_path}"

    bot = Bot(token=token)
    async with bot:
        with open(file_path, "rb") as f:
            await bot.send_audio(
                chat_id=user_id,
                audio=f,
                title=title or os.path.basename(file_path),
                caption=caption or "🎙️ Áudio gerado pelo NotebookLM",
            )

    return f"✅ Áudio '{os.path.basename(file_path)}' enviado para o usuário {user_id}."


# ── Ferramenta 4: Enviar imagem ───────────────────────────────────────────────
@mcp.tool()
async def telegram_send_image(file_path: str, caption: str = "") -> str:
    """
    Envia uma imagem para o usuário via Telegram.

    Use esta ferramenta para:
    - Enviar infográficos gerados pelo NotebookLM
    - Compartilhar gráficos, screenshots ou imagens geradas

    Args:
        file_path: Caminho absoluto para a imagem (.png, .jpg, .webp)
        caption: Legenda opcional exibida abaixo da imagem
    """
    from telegram import Bot

    token = _get_token()
    user_id = _default_user_id()

    if not os.path.exists(file_path):
        return f"❌ Imagem não encontrada: {file_path}"

    bot = Bot(token=token)
    async with bot:
        with open(file_path, "rb") as f:
            await bot.send_photo(
                chat_id=user_id,
                photo=f,
                caption=caption or f"🖼️ {os.path.basename(file_path)}",
            )

    return f"✅ Imagem '{os.path.basename(file_path)}' enviada para o usuário {user_id}."


# ── Ponto de entrada ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    mcp.run()
