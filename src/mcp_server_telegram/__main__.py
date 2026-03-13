"""
Ponto de entrada para execução como módulo:
    python3 -m mcp_server_telegram
"""

import asyncio
import logging
import sys

from .bot import TelegramNotebookBot
from .config import BotConfig

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

logger = logging.getLogger("mcp_server_telegram")


def main():
    """Ponto de entrada principal do servidor Telegram."""
    try:
        config = BotConfig.from_env()
    except ValueError as e:
        logger.error("❌ Erro de configuração: %s", e)
        logger.error("Verifique as variáveis TELEGRAM_BOT_TOKEN e ALLOWED_USER_IDS")
        sys.exit(1)

    logger.info("🚀 Iniciando NotebookLM Telegram Bot...")
    logger.info("👥 Usuários autorizados: %s", config.allowed_user_ids)

    bot = TelegramNotebookBot(config)

    try:
        bot.run()
    except KeyboardInterrupt:
        logger.info("🛑 Bot encerrado pelo usuário.")
    except Exception as e:
        logger.exception("💥 Erro fatal: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
