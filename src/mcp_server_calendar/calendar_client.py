"""
Cliente Google Calendar — wrapper sobre a API REST do Google.

Fornece métodos de alto nível para:
    - Listar eventos de hoje, amanhã, semana
    - Buscar reuniões com clientes específicos
    - Formatar eventos de forma legível
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone, date
from zoneinfo import ZoneInfo

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from .auth import CalendarAuth

logger = logging.getLogger(__name__)

# Timezone padrão Brasil
BRAZIL_TZ = ZoneInfo("America/Sao_Paulo")


@dataclass
class CalendarEvent:
    """Representa um evento do Google Calendar."""
    id: str
    title: str
    start: datetime
    end: datetime
    location: str | None
    description: str | None
    attendees: list[str]
    is_all_day: bool
    calendar_name: str

    @property
    def duration_minutes(self) -> int:
        """Duração do evento em minutos."""
        return int((self.end - self.start).total_seconds() / 60)

    @property
    def start_str(self) -> str:
        """Horário de início formatado: 'HH:MM'"""
        return self.start.astimezone(BRAZIL_TZ).strftime("%H:%M")

    @property
    def end_str(self) -> str:
        """Horário de fim formatado: 'HH:MM'"""
        return self.end.astimezone(BRAZIL_TZ).strftime("%H:%M")

    @property
    def date_str(self) -> str:
        """Data formatada: 'DD/MM (Dia)'"""
        days_pt = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
        local = self.start.astimezone(BRAZIL_TZ)
        day_name = days_pt[local.weekday()]
        return local.strftime(f"%d/%m ({day_name})")

    def format_telegram(self) -> str:
        """Formata o evento para exibição no Telegram."""
        if self.is_all_day:
            header = f"📅 *{self.title}* — Dia todo"
        else:
            header = f"🕐 *{self.title}*\n   {self.start_str} → {self.end_str} ({self.duration_minutes}min)"

        lines = [header]
        if self.location:
            lines.append(f"   📍 {self.location}")
        if self.attendees:
            participants = ", ".join(self.attendees[:4])
            if len(self.attendees) > 4:
                participants += f" +{len(self.attendees) - 4}"
            lines.append(f"   👥 {participants}")
        return "\n".join(lines)


class GoogleCalendarClient:
    """Cliente de alto nível para o Google Calendar."""

    def __init__(self, auth: CalendarAuth | None = None):
        self._auth = auth or CalendarAuth()
        self._service = None

    def _get_service(self):
        """Obtém o serviço Google Calendar (lazy init)."""
        if self._service is None:
            creds = self._auth.get_credentials()
            self._service = build("calendar", "v3", credentials=creds)
        return self._service

    def _parse_event(self, event: dict, calendar_name: str = "Principal") -> CalendarEvent:
        """Transforma o JSON da API em CalendarEvent."""
        start_raw = event.get("start", {})
        end_raw = event.get("end", {})

        is_all_day = "date" in start_raw and "dateTime" not in start_raw

        if is_all_day:
            start_date = datetime.fromisoformat(start_raw["date"]).replace(
                tzinfo=BRAZIL_TZ
            )
            end_date = datetime.fromisoformat(end_raw.get("date", start_raw["date"])).replace(
                tzinfo=BRAZIL_TZ
            )
        else:
            start_date = datetime.fromisoformat(
                start_raw.get("dateTime", "").replace("Z", "+00:00")
            )
            end_date = datetime.fromisoformat(
                end_raw.get("dateTime", "").replace("Z", "+00:00")
            )

        attendees = []
        for att in event.get("attendees", []):
            name = att.get("displayName") or att.get("email", "")
            if name and "resource" not in att.get("email", ""):
                attendees.append(name)

        return CalendarEvent(
            id=event.get("id", ""),
            title=event.get("summary", "Sem título"),
            start=start_date,
            end=end_date,
            location=event.get("location"),
            description=event.get("description"),
            attendees=attendees,
            is_all_day=is_all_day,
            calendar_name=calendar_name,
        )

    def _get_events_in_range(
        self, start_dt: datetime, end_dt: datetime, max_results: int = 30
    ) -> list[CalendarEvent]:
        """Busca eventos em um intervalo de tempo."""
        service = self._get_service()
        events_list = []

        try:
            result = service.events().list(
                calendarId="primary",
                timeMin=start_dt.isoformat(),
                timeMax=end_dt.isoformat(),
                maxResults=max_results,
                singleEvents=True,
                orderBy="startTime",
            ).execute()

            for event in result.get("items", []):
                # Ignora eventos cancelados
                if event.get("status") == "cancelled":
                    continue
                events_list.append(self._parse_event(event))

        except HttpError as e:
            logger.error("Erro na API Google Calendar: %s", e)
            raise

        return events_list

    def get_today_events(self) -> list[CalendarEvent]:
        """Retorna todos os eventos de hoje."""
        now = datetime.now(BRAZIL_TZ)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = now.replace(hour=23, minute=59, second=59, microsecond=0)
        return self._get_events_in_range(start, end)

    def get_tomorrow_events(self) -> list[CalendarEvent]:
        """Retorna todos os eventos de amanhã."""
        tomorrow = datetime.now(BRAZIL_TZ) + timedelta(days=1)
        start = tomorrow.replace(hour=0, minute=0, second=0, microsecond=0)
        end = tomorrow.replace(hour=23, minute=59, second=59, microsecond=0)
        return self._get_events_in_range(start, end)

    def get_week_events(self) -> list[CalendarEvent]:
        """Retorna eventos dos próximos 7 dias."""
        now = datetime.now(BRAZIL_TZ)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=7)
        return self._get_events_in_range(start, end, max_results=50)

    def find_meeting_with(self, client_name: str) -> list[CalendarEvent]:
        """
        Encontra próximas reuniões com um cliente específico.
        Busca nos próximos 30 dias por título ou participante.
        """
        now = datetime.now(BRAZIL_TZ)
        end = now + timedelta(days=30)
        all_events = self._get_events_in_range(now, end, max_results=100)

        name_lower = client_name.lower()
        matches = []
        for event in all_events:
            title_match = name_lower in event.title.lower()
            attendee_match = any(name_lower in a.lower() for a in event.attendees)
            desc_match = name_lower in (event.description or "").lower()
            if title_match or attendee_match or desc_match:
                matches.append(event)

        return matches[:5]  # Máximo 5 resultados

    def get_next_meeting(self) -> CalendarEvent | None:
        """Retorna a próxima reunião (não-all-day) a partir de agora."""
        now = datetime.now(BRAZIL_TZ)
        end = now + timedelta(hours=12)
        events = self._get_events_in_range(now, end)
        for event in events:
            if not event.is_all_day:
                return event
        return None
