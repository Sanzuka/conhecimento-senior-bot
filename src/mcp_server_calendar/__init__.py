"""
mcp_server_calendar — Google Calendar MCP Server

Expõe eventos do Google Calendar como ferramentas MCP para o Antigravity,
e como comandos Telegram para acesso pelo celular.

Ferramentas MCP disponíveis:
    - calendar_get_today       → eventos de hoje
    - calendar_get_tomorrow    → eventos de amanhã
    - calendar_get_week        → próximos 7 dias
    - calendar_find_meeting    → encontra reunião com cliente específico

Comandos Telegram disponíveis:
    /agenda       → eventos de hoje
    /amanha       → eventos de amanhã
    /semana       → próximos 7 dias
    /reuniao <nome> → próxima reunião com este cliente
"""

from .auth import CalendarAuth
from .calendar_client import GoogleCalendarClient

__version__ = "0.1.0"
__all__ = ["GoogleCalendarClient", "CalendarAuth"]
