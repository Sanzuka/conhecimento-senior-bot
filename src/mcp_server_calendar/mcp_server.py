"""
MCP Server do Google Calendar — expõe ferramentas de agenda para o Antigravity.

Ferramentas disponíveis:
    - calendar_get_today      → eventos de hoje
    - calendar_get_tomorrow   → eventos de amanhã
    - calendar_get_week       → próximos 7 dias
    - calendar_find_meeting   → reunião com cliente específico
    - calendar_morning_brief  → briefing completo do dia (integrado ao NotebookLM)
"""

import logging
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from fastmcp import FastMCP

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from mcp_server_calendar.auth import CalendarAuth
from mcp_server_calendar.calendar_client import GoogleCalendarClient

logger = logging.getLogger(__name__)
BRAZIL_TZ = ZoneInfo("America/Sao_Paulo")

mcp = FastMCP("Google Calendar")
_client: GoogleCalendarClient | None = None


def _get_client() -> GoogleCalendarClient:
    global _client
    if _client is None:
        _client = GoogleCalendarClient(CalendarAuth())
    return _client


def _format_events_list(events, title: str) -> str:
    """Formata lista de eventos para o Antigravity."""
    if not events:
        return f"📭 Nenhum evento em {title}."

    lines = [f"📅 *{title}* — {len(events)} evento(s)\n"]
    for ev in events:
        lines.append(ev.format_telegram())
        lines.append("")
    return "\n".join(lines)


# ── Ferramenta 1: Eventos de hoje ─────────────────────────────────────────────
@mcp.tool()
def calendar_get_today() -> str:
    """
    Retorna todos os eventos da agenda para hoje.

    Use quando o usuário perguntar:
    - "O que tenho hoje?"
    - "Qual minha agenda de hoje?"
    - "Tenho reunião hoje?"
    """
    try:
        events = _get_client().get_today_events()
        today_str = datetime.now(BRAZIL_TZ).strftime("%d/%m/%Y")
        return _format_events_list(events, f"Hoje ({today_str})")
    except FileNotFoundError as e:
        return str(e)
    except Exception as e:
        return f"❌ Erro ao acessar agenda: {e}"


# ── Ferramenta 2: Eventos de amanhã ───────────────────────────────────────────
@mcp.tool()
def calendar_get_tomorrow() -> str:
    """
    Retorna todos os eventos da agenda para amanhã.

    Use quando o usuário perguntar:
    - "O que tenho amanhã?"
    - "Tenho reunião amanhã?"
    - "Como está minha agenda de amanhã?"
    """
    try:
        from datetime import timedelta
        events = _get_client().get_tomorrow_events()
        tomorrow = datetime.now(BRAZIL_TZ) + timedelta(days=1)
        tomorrow_str = tomorrow.strftime("%d/%m/%Y")
        return _format_events_list(events, f"Amanhã ({tomorrow_str})")
    except FileNotFoundError as e:
        return str(e)
    except Exception as e:
        return f"❌ Erro ao acessar agenda: {e}"


# ── Ferramenta 3: Eventos da semana ───────────────────────────────────────────
@mcp.tool()
def calendar_get_week() -> str:
    """
    Retorna todos os eventos dos próximos 7 dias.

    Use quando o usuário perguntar:
    - "Como está minha semana?"
    - "O que tenho essa semana?"
    - "Minhas reuniões dos próximos dias"
    """
    try:
        events = _get_client().get_week_events()
        if not events:
            return "📭 Nenhum evento nos próximos 7 dias."

        # Agrupa por dia
        from collections import defaultdict
        by_day: dict[str, list] = defaultdict(list)
        for ev in events:
            by_day[ev.date_str].append(ev)

        lines = [f"📅 *Próximos 7 dias* — {len(events)} evento(s)\n"]
        for day, day_events in by_day.items():
            lines.append(f"━━ *{day}* ━━")
            for ev in day_events:
                lines.append(ev.format_telegram())
            lines.append("")

        return "\n".join(lines)
    except FileNotFoundError as e:
        return str(e)
    except Exception as e:
        return f"❌ Erro ao acessar agenda: {e}"


# ── Ferramenta 4: Encontrar reunião com cliente ────────────────────────────────
@mcp.tool()
def calendar_find_meeting(client_name: str) -> str:
    """
    Encontra próximas reuniões com um cliente ou pessoa específica nos próximos 30 dias.

    Use quando o usuário perguntar:
    - "Quando é minha reunião com Locatelli?"
    - "Tenho algum compromisso com UNIMARKA?"
    - "Quando vejo o João novamente?"

    Args:
        client_name: Nome do cliente, empresa ou pessoa para buscar
    """
    try:
        events = _get_client().find_meeting_with(client_name)
        if not events:
            return f"📭 Nenhuma reunião com '{client_name}' encontrada nos próximos 30 dias."

        lines = [f"🔍 Reuniões com *{client_name}*:\n"]
        for ev in events:
            lines.append(f"📅 {ev.date_str} — {ev.format_telegram()}")
            lines.append("")
        return "\n".join(lines)
    except FileNotFoundError as e:
        return str(e)
    except Exception as e:
        return f"❌ Erro ao buscar reunião: {e}"


# ── Ferramenta 5: Briefing matinal completo ────────────────────────────────────
@mcp.tool()
def calendar_morning_brief() -> str:
    """
    Gera um briefing completo do dia: agenda de hoje + amanhã com contexto.

    Use para:
    - Briefing matinal automático (executado às 7h)
    - Quando o usuário pede "me dá um resumo do meu dia"
    - Preparação para o dia de trabalho

    Retorna a lista estruturada de eventos para que o Antigravity possa
    buscar contexto adicional nos notebooks do NotebookLM.
    """
    try:
        client = _get_client()
        today_events = client.get_today_events()
        tomorrow_events = client.get_tomorrow_events()
        now_str = datetime.now(BRAZIL_TZ).strftime("%d/%m/%Y %H:%M")

        lines = [
            f"🌅 *Briefing Matinal — {now_str}*",
            "",
        ]

        # Eventos de hoje
        if today_events:
            lines.append(f"📅 *HOJE — {len(today_events)} evento(s):*")
            for ev in today_events:
                lines.append(ev.format_telegram())
                lines.append("")
        else:
            lines.append("📅 *HOJE:* Agenda livre ✨")
            lines.append("")

        # Eventos de amanhã
        if tomorrow_events:
            lines.append(f"📅 *AMANHÃ — {len(tomorrow_events)} evento(s):*")
            for ev in tomorrow_events:
                lines.append(ev.format_telegram())
                lines.append("")

        # Lista de nomes de reuniões para busca de contexto
        meeting_names = []
        for ev in today_events + tomorrow_events:
            if not ev.is_all_day:
                meeting_names.append(ev.title)

        if meeting_names:
            lines.append("━━━━━━━━━━━━━━━━━━━━")
            lines.append("💡 *Reuniões detectadas — sugestão de notebooks para preparação:*")
            for name in meeting_names:
                lines.append(f"  • {name}")

        return "\n".join(lines)
    except FileNotFoundError as e:
        return str(e)
    except Exception as e:
        return f"❌ Erro ao gerar briefing: {e}"


# ── Ponto de entrada do MCP Server ────────────────────────────────────────────
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    mcp.run()
