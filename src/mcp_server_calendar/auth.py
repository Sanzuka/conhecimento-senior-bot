"""
Autenticação OAuth 2.0 para Google Calendar API.

Fluxo de autenticação:
    1. Primeira vez: abre navegador para o usuário autorizar
    2. Salva token em ~/.config/notebooklm-calendar/token.json
    3. Próximas vezes: usa token salvo (refresh automático)
"""

import logging
import os
import stat
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

logger = logging.getLogger(__name__)

# Escopos necessários — apenas leitura da agenda
SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]

# Diretório padrão para armazenar credenciais
DEFAULT_CONFIG_DIR = Path.home() / ".config" / "notebooklm-calendar"
TOKEN_FILE = DEFAULT_CONFIG_DIR / "token.json"
CREDENTIALS_FILE = DEFAULT_CONFIG_DIR / "credentials.json"


class CalendarAuth:
    """Gerencia autenticação OAuth 2.0 com o Google Calendar."""

    def __init__(
        self,
        credentials_path: Path | None = None,
        token_path: Path | None = None,
    ):
        self.credentials_path = credentials_path or CREDENTIALS_FILE
        self.token_path = token_path or TOKEN_FILE
        self._creds: Credentials | None = None

    def get_credentials(self) -> Credentials:
        """
        Obtém credenciais válidas.
        - Se token salvo existir e for válido: usa direto
        - Se token expirado: faz refresh automático
        - Se não existir: abre navegador para autorizar
        """
        # Tenta carregar token salvo
        if self.token_path.exists():
            try:
                self._creds = Credentials.from_authorized_user_file(
                    str(self.token_path), SCOPES
                )
                logger.debug("Token carregado de %s", self.token_path)
            except Exception as e:
                logger.warning("Token inválido (%s) — será renovado", e)
                self._creds = None

        # Se token expirou, faz refresh
        if self._creds and self._creds.expired and self._creds.refresh_token:
            logger.info("🔄 Renovando token Google...")
            try:
                self._creds.refresh(Request())
                self._save_token()
                logger.info("✅ Token renovado com sucesso")
            except Exception as e:
                logger.warning("Falha ao renovar token: %s — iniciando novo login", e)
                self._creds = None

        # Se não tem credenciais válidas, inicia fluxo OAuth
        if not self._creds or not self._creds.valid:
            if not self.credentials_path.exists():
                raise FileNotFoundError(
                    f"\n\n❌ Arquivo de credenciais não encontrado!\n"
                    f"   Esperado em: {self.credentials_path}\n\n"
                    f"   📋 Para configurar:\n"
                    f"   1. Acesse: https://console.cloud.google.com\n"
                    f"   2. Crie um projeto e habilite a Google Calendar API\n"
                    f"   3. Crie credenciais OAuth 2.0 (Desktop App)\n"
                    f"   4. Baixe o arquivo JSON e salve em:\n"
                    f"      {self.credentials_path}\n"
                    f"   5. Execute: python3 -m mcp_server_calendar.auth\n\n"
                    f"   💡 Veja o guia completo em: setup_google_calendar.sh"
                )

            logger.info("🔐 Iniciando login Google Calendar (abrirá o navegador)...")
            flow = InstalledAppFlow.from_client_secrets_file(
                str(self.credentials_path), SCOPES
            )
            self._creds = flow.run_local_server(
                port=0,
                prompt="consent",
                success_message="✅ Login realizado! Pode fechar esta aba.",
            )
            self._save_token()
            logger.info("✅ Token salvo em %s", self.token_path)

        return self._creds

    def _save_token(self) -> None:
        """Salva o token renovado no disco."""
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.token_path, "w", encoding="utf-8") as f:
            f.write(self._creds.to_json())
        os.chmod(self.token_path, stat.S_IRUSR | stat.S_IWUSR)

    @classmethod
    def is_configured(cls) -> bool:
        """Verifica se o Calendar está configurado (token existe e é válido)."""
        if not TOKEN_FILE.exists():
            return False
        try:
            creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
            return creds.valid or (creds.expired and bool(creds.refresh_token))
        except Exception:
            return False


# ── Permite rodar diretamente para fazer login ────────────────────────────────
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("🔐 Iniciando configuração do Google Calendar...")
    auth = CalendarAuth()
    creds = auth.get_credentials()
    print("✅ Autenticação concluída!")
    print(f"   Token salvo em: {TOKEN_FILE}")
