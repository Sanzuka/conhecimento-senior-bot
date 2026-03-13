"""
mcp_server_telegram - Telegram Bot para automação do NotebookLM

Conecta um bot Telegram ao NotebookLM, permitindo gerenciar notebooks,
fazer perguntas, adicionar fontes e gerar artefatos (áudio, quiz, flashcards, infográficos)
diretamente pelo Telegram.

Uso:
    python3 -m mcp_server_telegram

Variáveis de Ambiente Requeridas:
    TELEGRAM_BOT_TOKEN  - Token do bot Telegram (BotFather)
    ALLOWED_USER_IDS    - IDs de usuários permitidos, separados por vírgula (ex: "123456,789012")

Variáveis Opcionais:
    PYTHONPATH          - Caminho para o módulo notebooklm (ex: ./src)
"""

from .bot import TelegramNotebookBot
from .config import BotConfig

__version__ = "0.1.0"
__all__ = ["TelegramNotebookBot", "BotConfig"]
