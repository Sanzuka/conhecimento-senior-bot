"""
morning_briefing.py — Briefing Matinal Automático

Executa todos os dias pela manhã (via LaunchAgent):
    1. Lê agenda do Google Calendar (hoje + amanhã)
    2. Para cada reunião, detecta se existe notebook relacionado no NotebookLM
    3. Gera perguntas estratégicas sobre cada reunião
    4. Envia relatório completo via Telegram

Uso:
    python3 morning_briefing.py
"""

import asyncio
import logging
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from mcp_server_calendar.calendar_client import GoogleCalendarClient, CalendarEvent
from mcp_server_calendar.auth import CalendarAuth
from notebooklm import NotebookLMClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

BRAZIL_TZ = ZoneInfo("America/Sao_Paulo")
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
_ALLOWED_IDS = os.environ.get("ALLOWED_USER_IDS", "").strip()
TELEGRAM_USER_ID = int(_ALLOWED_IDS.split(",")[0]) if _ALLOWED_IDS else None


async def send_telegram(message: str) -> bool:
    """Envia mensagem via Telegram."""
    if not BOT_TOKEN or TELEGRAM_USER_ID is None:
        logger.warning("TELEGRAM_BOT_TOKEN ou ALLOWED_USER_IDS não configurados — pulando envio")
        return False
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                json={
                    "chat_id": TELEGRAM_USER_ID,
                    "text": message[:4096],
                    "parse_mode": "Markdown",
                },
            )
            ok = resp.json().get("ok", False)
            if ok:
                logger.info("📱 Mensagem enviada no Telegram")
            return ok
    except Exception as e:
        logger.error("Erro ao enviar Telegram: %s", e)
        return False


def find_matching_notebook(meeting_title: str, notebooks: list) -> object | None:
    """
    Tenta encontrar um notebook relacionado à reunião.
    Compara o título da reunião com os títulos dos notebooks.
    """
    title_lower = meeting_title.lower()
    
    # Keywords a ignorar (reuniões genéricas)
    ignore_words = {"reunião", "meeting", "call", "sync", "check-in", "standup", "1:1"}
    
    # Verifica correspondência direta
    for nb in notebooks:
        nb_title = (nb.title or "").lower()
        # Verifica se nome do cliente/empresa aparece em ambos
        words = [w for w in title_lower.split() if len(w) > 3 and w not in ignore_words]
        for word in words:
            if word in nb_title:
                return nb
    return None


async def generate_meeting_prep(
    client: NotebookLMClient,
    notebook_id: str,
    event: CalendarEvent,
) -> str:
    """Gera preparação inteligente para a reunião usando o NotebookLM."""
    try:
        questions = [
            f"Quais são os 3 pontos mais importantes para abordar na reunião com {event.title}?",
        ]
        
        result = await client.chat.ask(notebook_id, questions[0])
        answer = result.answer if hasattr(result, "answer") else str(result)
        
        # Trunca resposta longa
        if len(answer) > 600:
            answer = answer[:600] + "…"
        
        return answer
    except Exception as e:
        logger.warning("Erro ao gerar prep para %s: %s", event.title, e)
        return "_Não foi possível gerar preparação automática_"


async def main():
    """Pipeline principal do briefing matinal."""
    now = datetime.now(BRAZIL_TZ)
    logger.info("🌅 Iniciando briefing matinal — %s", now.strftime("%d/%m/%Y %H:%M"))

    # ── 1. Inicializa Calendar ────────────────────────────────────────────────
    try:
        cal = GoogleCalendarClient(CalendarAuth())
        today_events = cal.get_today_events()
        tomorrow_events = cal.get_tomorrow_events()
        logger.info("📅 %d eventos hoje, %d amanhã", len(today_events), len(tomorrow_events))
    except FileNotFoundError:
        msg = (
            "⚠️ *Briefing Matinal — Configuração necessária*\n\n"
            "O Google Calendar ainda não está configurado.\n\n"
            "Execute no Mac Mini:\n"
            "`python3 setup_google_calendar.sh`"
        )
        await send_telegram(msg)
        return
    except Exception as e:
        logger.error("Erro ao acessar Calendar: %s", e)
        await send_telegram(f"❌ Erro no briefing matinal: {e}")
        return

    # ── 2. Monta cabeçalho do briefing ────────────────────────────────────────
    greeting = "Bom dia" if now.hour < 12 else "Boa tarde"
    weekdays = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
    day_name = weekdays[now.weekday()]

    lines = [
        f"🌅 *{greeting}, Dellano!*",
        f"📅 *{day_name}, {now.strftime('%d/%m/%Y')}*",
        "",
    ]

    # ── 3. Agenda de hoje ─────────────────────────────────────────────────────
    non_allday_today = [e for e in today_events if not e.is_all_day]

    if non_allday_today:
        lines.append(f"*HOJE — {len(non_allday_today)} compromisso(s):*")
        for ev in non_allday_today:
            lines.append(ev.format_telegram())
        lines.append("")
    else:
        lines.append("*HOJE:* Agenda livre ✨")
        lines.append("")

    # ── 4. Agenda de amanhã ───────────────────────────────────────────────────
    non_allday_tomorrow = [e for e in tomorrow_events if not e.is_all_day]
    if non_allday_tomorrow:
        lines.append(f"*AMANHÃ — {len(non_allday_tomorrow)} compromisso(s):*")
        for ev in non_allday_tomorrow:
            lines.append(ev.format_telegram())
        lines.append("")

    # ── 5. Preparação inteligente para reuniões ───────────────────────────────
    meetings_needing_prep = [e for e in non_allday_today + non_allday_tomorrow if e.duration_minutes >= 20]

    if meetings_needing_prep:
        try:
            async with await NotebookLMClient.from_storage() as nb_client:
                notebooks = await nb_client.notebooks.list()

                lines.append("━━━━━━━━━━━━━━━━━━━━")
                lines.append("*📚 PREPARAÇÃO DE REUNIÕES:*")
                lines.append("")

                for meeting in meetings_needing_prep[:2]:  # Máximo 2 reuniões com prep
                    nb = find_matching_notebook(meeting.title, notebooks)
                    if nb:
                        logger.info("  🔗 %s → notebook: %s", meeting.title, nb.title)
                        prep = await generate_meeting_prep(nb_client, nb.id, meeting)
                        lines.append(f"*{meeting.title}* ({meeting.start_str})")
                        lines.append(f"📓 Notebook: _{nb.title}_")
                        lines.append(prep)
                        lines.append("")
                    else:
                        lines.append(f"*{meeting.title}* ({meeting.start_str})")
                        lines.append("_Nenhum notebook encontrado para esta reunião_")
                        lines.append(f"💡 Dica: `/criar {meeting.title}` para criar um")
                        lines.append("")

        except Exception as e:
            logger.warning("Erro ao gerar prep com NotebookLM: %s", e)

    lines.append("_Enviado pelo Antigravity 🤖_")

    # ── 6. Envia no Telegram ──────────────────────────────────────────────────
    full_message = "\n".join(lines)
    await send_telegram(full_message)
    logger.info("✅ Briefing matinal enviado!")


if __name__ == "__main__":
    asyncio.run(main())
