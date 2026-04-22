"""
Configuração do bot via variáveis de ambiente.
"""

import os
from dataclasses import dataclass, field


@dataclass
class BotConfig:
    """Configurações do bot Telegram."""

    bot_token: str
    allowed_user_ids: list[int]
    download_dir: str = field(default_factory=lambda: os.path.expanduser("~/Downloads/NotebookLM"))
    max_message_length: int = 4096  # Limite do Telegram

    @classmethod
    def from_env(cls) -> "BotConfig":
        """Carrega configuração das variáveis de ambiente."""
        token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        if not token:
            raise ValueError(
                "TELEGRAM_BOT_TOKEN não definida. "
                "Obtenha um token em https://t.me/BotFather"
            )

        raw_ids = os.environ.get("ALLOWED_USER_IDS", "").strip()
        if not raw_ids:
            raise ValueError(
                "ALLOWED_USER_IDS não definida. "
                "Defina os IDs dos usuários autorizados, separados por vírgula. "
                "Ex: ALLOWED_USER_IDS=123456,789012"
            )

        try:
            allowed_ids = [int(uid.strip()) for uid in raw_ids.split(",") if uid.strip()]
        except ValueError as err:
            raise ValueError(
                f"ALLOWED_USER_IDS contém valores inválidos: '{raw_ids}'. "
                "Use apenas números inteiros separados por vírgula."
            ) from err

        if not allowed_ids:
            raise ValueError("ALLOWED_USER_IDS está vazia após parse.")

        download_dir = os.environ.get(
            "NOTEBOOKLM_DOWNLOAD_DIR",
            os.path.expanduser("~/Downloads/NotebookLM"),
        )
        os.makedirs(download_dir, exist_ok=True)

        return cls(
            bot_token=token,
            allowed_user_ids=allowed_ids,
            download_dir=download_dir,
        )

    def is_allowed(self, user_id: int) -> bool:
        """Verifica se o user_id tem permissão para usar o bot."""
        return user_id in self.allowed_user_ids
