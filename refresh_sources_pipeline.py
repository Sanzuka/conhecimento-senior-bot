"""
refresh_sources_pipeline.py — Pipeline de Atualização Automática de Fontes do NotebookLM

O que faz:
    1. Lista todos os notebooks (ou um específico)
    2. Para cada notebook, lista suas fontes URL
    3. Verifica se cada fonte está atualizada (check_freshness)
    4. Se desatualizada: tenta refreshar o conteúdo via API
    5. Para fontes antigas (>30 dias): busca artigos mais recentes sobre o mesmo tema
    6. Adiciona as novas fontes encontradas ao notebook
    7. Notifica via Telegram com o relatório completo

Uso:
    # Atualizar todos os notebooks:
    python3 refresh_sources_pipeline.py

    # Atualizar um notebook específico:
    python3 refresh_sources_pipeline.py --notebook <id>

    # Só verificar, sem modificar:
    python3 refresh_sources_pipeline.py --dry-run
"""

import argparse
import asyncio
import logging
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import httpx

# Garante que o módulo notebooklm está no path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from notebooklm import NotebookLMClient
from notebooklm.types import Source

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# ── Configuração ──────────────────────────────────────────────────────────────
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
ALLOWED_USER_IDS = os.environ.get("ALLOWED_USER_IDS", "").strip()
TELEGRAM_USER_ID = int(ALLOWED_USER_IDS.split(",")[0]) if ALLOWED_USER_IDS else None

# Fontes com mais de X dias são candidatas a busca de conteúdo mais novo
STALE_DAYS_THRESHOLD = 30

# Máximo de novas fontes a adicionar por notebook (evita spam)
MAX_NEW_SOURCES_PER_NOTEBOOK = 3


# ── Estruturas de dados ───────────────────────────────────────────────────────
@dataclass
class SourceReport:
    """Relatório de uma fonte analisada."""
    source_id: str
    title: str
    url: str | None
    created_at: datetime | None
    was_stale: bool = False
    was_refreshed: bool = False
    refresh_failed: bool = False
    keywords: list[str] = field(default_factory=list)
    new_sources_added: list[str] = field(default_factory=list)
    age_days: int = 0


@dataclass
class NotebookReport:
    """Relatório de um notebook completo."""
    notebook_id: str
    notebook_title: str
    total_sources: int
    url_sources: int
    sources_analyzed: list[SourceReport] = field(default_factory=list)
    stale_count: int = 0
    refreshed_count: int = 0
    new_sources_count: int = 0
    errors: list[str] = field(default_factory=list)


# ── Busca de novas fontes via SearXNG/search ──────────────────────────────────
async def search_fresh_sources(keywords: list[str], max_results: int = 5) -> list[str]:
    """
    Busca URLs recentes sobre os tópicos das keywords.
    Usa DuckDuckGo HTML (sem API key) como fallback sempre disponível.
    """
    if not keywords:
        return []

    # Monta query com os tópicos principais
    query = " ".join(keywords[:3])  # Usa até 3 keywords
    query_encoded = query.replace(" ", "+")

    results = []
    try:
        # DuckDuckGo HTML scraping (sem rate limit restrito)
        url = f"https://html.duckduckgo.com/html/?q={query_encoded}+site%3A*.com+OR+site%3A*.org&df=m"
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        }
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            resp = await client.post(
                "https://html.duckduckgo.com/html/",
                data={"q": f"{query} 2025 2026", "df": "m"},
                headers=headers,
            )
            if resp.status_code == 200:
                # Extrai URLs do HTML de forma simples
                import re
                urls = re.findall(r'href="(https?://[^"&]+)"', resp.text)
                # Filtra URLs válidas (evita trackers e URLs internas do DDG)
                seen = set()
                for u in urls:
                    if (
                        "duckduckgo.com" not in u
                        and "ad.doubleclick" not in u
                        and u not in seen
                        and len(u) < 300
                    ):
                        seen.add(u)
                        results.append(u)
                        if len(results) >= max_results:
                            break

    except Exception as e:
        logger.warning("Erro na busca de fontes: %s", e)

    return results


# ── Pipeline principal ────────────────────────────────────────────────────────
async def analyze_and_refresh_notebook(
    client: NotebookLMClient,
    notebook_id: str,
    notebook_title: str,
    dry_run: bool = False,
) -> NotebookReport:
    """Analisa e atualiza as fontes de um notebook."""

    report = NotebookReport(
        notebook_id=notebook_id,
        notebook_title=notebook_title,
        total_sources=0,
        url_sources=0,
    )

    logger.info("📓 Analisando: %s", notebook_title)

    try:
        sources = await client.sources.list(notebook_id)
    except Exception as e:
        report.errors.append(f"Erro ao listar fontes: {e}")
        return report

    report.total_sources = len(sources)
    now = datetime.now(timezone.utc)

    # Analisa só fontes do tipo URL (tipo 5 = web_page)
    url_sources = [s for s in sources if s.url or (s._type_code == 5)]
    report.url_sources = len(url_sources)

    logger.info("  → %d fontes totais, %d são URLs", report.total_sources, report.url_sources)

    new_sources_this_notebook = 0

    for source in url_sources:
        src_report = SourceReport(
            source_id=source.id,
            title=source.title or "Sem título",
            url=source.url,
            created_at=source.created_at,
        )

        # Calcula idade da fonte
        if source.created_at:
            # created_at pode ser naive ou aware
            created = source.created_at
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            src_report.age_days = (now - created).days
        else:
            src_report.age_days = 999  # Desconhecida = trata como velha

        logger.info(
            "  🔍 Fonte: %s (%.30s) — %d dias",
            src_report.title[:40],
            src_report.url or "sem url",
            src_report.age_days,
        )

        # ── Passo 1: Verifica frescor via API ─────────────────────────────────
        try:
            is_fresh = await client.sources.check_freshness(notebook_id, source.id)
            if not is_fresh:
                src_report.was_stale = True
                report.stale_count += 1
                logger.info("    ⚠️  Fonte desatualizada (API confirmou)")

                # ── Passo 2: Tenta refreshar ──────────────────────────────────
                if not dry_run:
                    try:
                        await client.sources.refresh(notebook_id, source.id)
                        src_report.was_refreshed = True
                        report.refreshed_count += 1
                        logger.info("    ✅ Fonte refreshada com sucesso")
                    except Exception as e:
                        src_report.refresh_failed = True
                        logger.warning("    ❌ Falha ao refreshar: %s", e)
            else:
                logger.info("    ✅ Fonte está atualizada")

        except Exception as e:
            logger.warning("    ⚠️  Não foi possível verificar frescor: %s", e)

        # ── Passo 3: Para fontes velhas, busca conteúdo mais recente ─────────
        if (
            src_report.age_days >= STALE_DAYS_THRESHOLD
            and new_sources_this_notebook < MAX_NEW_SOURCES_PER_NOTEBOOK
        ):
            logger.info("    🔎 Fonte com %d dias — buscando artigos mais recentes...", src_report.age_days)

            try:
                # Obtém keywords da fonte via Source Guide
                guide = await client.sources.get_guide(notebook_id, source.id)
                keywords = guide.get("keywords", [])[:5]
                src_report.keywords = keywords

                if keywords:
                    logger.info("    🏷️  Keywords: %s", ", ".join(keywords))
                    fresh_urls = await search_fresh_sources(keywords, max_results=2)

                    for new_url in fresh_urls:
                        if new_sources_this_notebook >= MAX_NEW_SOURCES_PER_NOTEBOOK:
                            break
                        if not dry_run:
                            try:
                                logger.info("    ➕ Adicionando nova fonte: %s", new_url[:60])
                                await client.sources.add_url(notebook_id, new_url, wait=False)
                                src_report.new_sources_added.append(new_url)
                                report.new_sources_count += 1
                                new_sources_this_notebook += 1
                                await asyncio.sleep(2)  # Rate limit gentil
                            except Exception as e:
                                logger.warning("    ❌ Falha ao adicionar %s: %s", new_url[:60], e)
                        else:
                            src_report.new_sources_added.append(f"[DRY RUN] {new_url}")

            except Exception as e:
                logger.warning("    ⚠️  Erro ao buscar fontes novas: %s", e)

        report.sources_analyzed.append(src_report)
        await asyncio.sleep(0.5)  # Pausa gentil entre fontes

    return report


# ── Formatação do relatório Telegram ─────────────────────────────────────────
def format_telegram_report(reports: list[NotebookReport], dry_run: bool) -> str:
    """Formata o relatório final para envio no Telegram."""
    now = datetime.now().strftime("%d/%m/%Y %H:%M")
    mode = "🔍 DRY RUN (sem alterações)" if dry_run else "✅ Executado"
    
    lines = [
        f"📊 *Relatório de Atualização de Fontes*",
        f"⏰ {now} | {mode}",
        "",
    ]

    total_notebooks = len(reports)
    total_stale = sum(r.stale_count for r in reports)
    total_refreshed = sum(r.refreshed_count for r in reports)
    total_new = sum(r.new_sources_count for r in reports)
    total_errors = sum(len(r.errors) for r in reports)

    lines += [
        f"📚 Notebooks analisados: *{total_notebooks}*",
        f"⚠️  Fontes desatualizadas: *{total_stale}*",
        f"🔄 Fontes refreshadas: *{total_refreshed}*",
        f"➕ Novas fontes adicionadas: *{total_new}*",
        "",
        "━━━━━━━━━━━━━━━━━━━━",
    ]

    for r in reports:
        if r.stale_count == 0 and r.new_sources_count == 0 and not r.errors:
            continue  # Pula notebooks sem nada para reportar

        lines.append(f"\n📓 *{r.notebook_title[:40]}*")
        lines.append(f"   Fontes: {r.total_sources} total | {r.url_sources} URLs")

        if r.stale_count > 0:
            lines.append(f"   ⚠️  {r.stale_count} desatualizadas → {r.refreshed_count} refreshadas")

        for src in r.sources_analyzed:
            if src.new_sources_added:
                lines.append(f"   ➕ +{len(src.new_sources_added)} fontes sobre: {', '.join(src.keywords[:3])}")

        if r.errors:
            lines.append(f"   ❌ {len(r.errors)} erro(s)")

    if total_stale == 0 and total_new == 0:
        lines.append("\n✨ *Todas as fontes estão atualizadas!*")

    lines.append("\n_Pipeline executado pelo Antigravity_ 🤖")
    return "\n".join(lines)


# ── Envio Telegram ────────────────────────────────────────────────────────────
async def notify_telegram(message: str) -> None:
    """Envia mensagem de notificação via Telegram."""
    if not BOT_TOKEN or TELEGRAM_USER_ID is None:
        logger.warning("TELEGRAM_BOT_TOKEN ou ALLOWED_USER_IDS não configurados — pulando notificação")
        return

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
            if resp.json().get("ok"):
                logger.info("📱 Notificação enviada no Telegram")
            else:
                logger.warning("Telegram respondeu: %s", resp.json())
    except Exception as e:
        logger.warning("Falha ao notificar Telegram: %s", e)


# ── Entry Point ───────────────────────────────────────────────────────────────
async def main(notebook_filter: str | None = None, dry_run: bool = False):
    """Pipeline principal."""
    logger.info("🚀 Iniciando pipeline de atualização de fontes...")
    if dry_run:
        logger.info("🔍 MODO DRY RUN — nenhuma alteração será feita")

    reports: list[NotebookReport] = []

    async with await NotebookLMClient.from_storage() as client:
        # Lista notebooks
        notebooks = await client.notebooks.list()
        logger.info("📚 %d notebooks encontrados", len(notebooks))

        # Filtra se especificado
        if notebook_filter:
            notebooks = [nb for nb in notebooks if notebook_filter in nb.id or (nb.title and notebook_filter.lower() in nb.title.lower())]
            logger.info("🔍 Filtro aplicado: %d notebooks", len(notebooks))

        # Processa cada notebook
        for nb in notebooks:
            try:
                report = await analyze_and_refresh_notebook(
                    client,
                    notebook_id=nb.id,
                    notebook_title=nb.title or f"Notebook {nb.id[:8]}",
                    dry_run=dry_run,
                )
                reports.append(report)
                await asyncio.sleep(1)  # Pausa entre notebooks
            except Exception as e:
                logger.error("Erro no notebook %s: %s", nb.id, e)

    # Gera e envia relatório
    report_text = format_telegram_report(reports, dry_run)
    print("\n" + report_text)  # Imprime no console também
    await notify_telegram(report_text)

    logger.info("✅ Pipeline concluído!")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Atualiza fontes dos notebooks do NotebookLM")
    parser.add_argument("--notebook", "-n", help="ID ou título (parcial) do notebook específico")
    parser.add_argument("--dry-run", "-d", action="store_true", help="Só verifica, sem modificar nada")
    args = parser.parse_args()

    asyncio.run(main(notebook_filter=args.notebook, dry_run=args.dry_run))
