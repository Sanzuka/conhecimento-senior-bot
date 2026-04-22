"""
Classe principal do bot Telegram para o NotebookLM.
"""

import html
import logging
from collections.abc import Callable
from functools import wraps

from telegram import Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from . import handlers
from .config import BotConfig

logger = logging.getLogger(__name__)

def require_auth(config: BotConfig) -> Callable:
    def decorator(handler_func: Callable) -> Callable:
        @wraps(handler_func)
        async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
            user = update.effective_user
            if user is None:
                return

            if user.id not in config.allowed_user_ids:
                logger.warning("⛔ Acesso negado para user_id=%d", user.id)
                await update.effective_message.reply_text("⛔ Acesso não autorizado.")
                return

            try:
                await handler_func(update, context)
            except Exception as e:
                logger.exception("💥 Erro no handler %s: %s", handler_func.__name__, e)
                error_msg = f"❌ Ocorreu um erro interno: <code>{html.escape(str(e))}</code>"
                if update.effective_message:
                    await update.effective_message.reply_text(error_msg, parse_mode="HTML")
        return wrapper
    return decorator

class TelegramNotebookBot:
    def __init__(self, config: BotConfig) -> None:
        self.config = config
        self._app: Application | None = None

    def _wrap(self, handler_func: Callable) -> Callable:
        return require_auth(self.config)(handler_func)

    def _build_app(self) -> Application:
        app = Application.builder().token(self.config.bot_token).build()
        app.bot_data["download_dir"] = self.config.download_dir

        # Mapeamento de comandos para funções no módulo handlers
        commands = [
            ("start",       handlers.cmd_start),
            ("ajuda",       handlers.cmd_ajuda),
            ("listar",      handlers.cmd_listar),
            ("criar",       handlers.cmd_criar),
            ("info",        handlers.cmd_info),
            ("p",           handlers.cmd_perguntar_alias),
            ("perguntar",   handlers.cmd_perguntar_alias),
            ("addurl",      handlers.cmd_addurl),
            ("addtexto",    handlers.cmd_addtexto),
            ("audio",       handlers.cmd_audio),
            ("quiz",        handlers.cmd_quiz),
            ("flashcards",  handlers.cmd_flashcards),
            ("infografico", handlers.cmd_infografico),
            ("pesquisar",   handlers.cmd_pesquisar),
        ]

        for command_name, handler_func in commands:
            app.add_handler(CommandHandler(command_name, self._wrap(handler_func)))

        # Handler para cliques em botões
        app.add_handler(CallbackQueryHandler(self._wrap(handlers.handle_callback)))

        # Handler para comandos desconhecidos
        app.add_handler(MessageHandler(filters.COMMAND, self._wrap(handlers.handle_unknown)))

        return app

    def run(self) -> None:
        try:
            self._app = self._build_app()
            logger.info("🤖 Bot iniciado e pronto para ordens.")
            self._app.run_polling(drop_pending_updates=True)
        except Exception as e:
            logger.critical("💀 Falha crítica ao iniciar o polling: %s", e, exc_info=True)
            raise
