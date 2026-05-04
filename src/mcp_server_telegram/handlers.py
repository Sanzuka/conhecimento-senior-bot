"""
Handlers de comandos do bot Telegram para o NotebookLM.
"""

import asyncio
import html
import logging
import os
import re
from datetime import datetime

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from notebooklm import NotebookLMClient

try:
    from duckduckgo_search import DDGS
except ImportError:
    DDGS = None

logger = logging.getLogger(__name__)

__all__ = [
    "cmd_start",
    "cmd_ajuda",
    "cmd_info",
    "cmd_listar",
    "cmd_criar",
    "cmd_perguntar_alias",
    "cmd_quiz",
    "cmd_audio",
    "cmd_flashcards",
    "cmd_infografico",
    "cmd_pesquisar",
    "cmd_addurl",
    "cmd_addtexto",
    "cmd_caveman",
    "handle_callback",
    "handle_unknown",
]

# ──────────────────────────────────────────────────────────────────────────────
# Utilitários Internos
# ──────────────────────────────────────────────────────────────────────────────


def _escape_html(text: str) -> str:
    """Escapa texto para HTML seguro no Telegram."""
    return html.escape(str(text))


def _md_to_html(text: str) -> str:
    """Conversão simplificada de Markdown para HTML do Telegram com escape."""
    if not text:
        return ""

    # Primeiro, escapa tudo
    t = _escape_html(text)

    # Negrito: **bold** ou __bold__
    t = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"__(.*?)__", r"<b>\1</b>", t)

    # Itálico: *italic* ou _italic_ (ajustado para não exigir espaços)
    t = re.sub(r"(?<!\*)\*(?!\*)(.*?)(?<!\*)\*(?!\*)", r"<i>\1</i>", t)
    t = re.sub(r"(?<!_)\_(?!\_)(.*?)(?<!_)\_(?!\_)", r"<i>\1</i>", t)

    # Código: `code`
    t = re.sub(r"`(.*?)`", r"<code>\1</code>", t)

    # Listas
    t = t.replace("- ", "• ")
    t = t.replace("* ", "• ")

    return t


def _truncate(text: str, max_len: int = 4000) -> str:
    """Função legada para truncar se necessário."""
    if len(text) <= max_len:
        return text
    truncated = text[:max_len]
    for tag in ("b", "i", "code", "pre"):
        open_count = truncated.count(f"<{tag}>") + truncated.count(f"<{tag} ")
        close_count = truncated.count(f"</{tag}>")
        for _ in range(open_count - close_count):
            truncated += f"</{tag}>"
    return truncated + "\n\n<b>... (truncado)</b>"


async def _reply_long(update: Update, text: str, title: str = "") -> None:
    """Envia mensagens longas dividindo em partes de 4000 caracteres."""
    MAX_LEN = 4000

    # Se couber em uma, manda normal
    if len(text) <= MAX_LEN:
        await update.effective_message.reply_text(
            f"{title}\n\n{text}" if title else text, parse_mode=ParseMode.HTML
        )
        return

    # Divide em chunks
    full_text = f"{title}\n\n{text}" if title else text
    curr = full_text

    while curr:
        if len(curr) <= MAX_LEN:
            chunk = curr
            curr = ""
        else:
            # Tenta quebrar em newline para ficar bonito
            split_idx = curr.rfind("\n", 0, MAX_LEN)
            if split_idx == -1 or split_idx < 1000:  # Se não houver newline ou for muito cedo
                split_idx = MAX_LEN

            chunk = curr[:split_idx]
            curr = curr[split_idx:].strip()

        # Fecha tags HTML abertas no chunk para não quebrar o Telegram
        for tag in ("b", "i", "code", "pre"):
            open_tags = chunk.count(f"<{tag}>") + chunk.count(f"<{tag} ")
            close_tags = chunk.count(f"</{tag}>")
            if open_tags > close_tags:
                chunk += f"</{tag}>"
                # Reabre no próximo se houver
                if curr:
                    curr = f"<{tag}>" + curr

        await update.effective_message.reply_text(chunk, parse_mode=ParseMode.HTML)
        await asyncio.sleep(0.5)  # Evita flood limit


_CAVEMAN_SUFFIX = (
    "\n\n[IMPORTANTE: Responda como um homem das cavernas. "
    "Use frases curtíssimas. Gramática primitiva. Palavras simples. "
    "Primeira pessoa: EU, MIM. Verbos no infinitivo. "
    "Exemplo de estilo: 'EU APRENDER ISSO! COISA BOA! MUITO IMPORTANTE! UGH!']"
)


async def _get_client() -> NotebookLMClient:
    """Retorna cliente autenticado. Deve ser usado com 'async with'."""
    return await NotebookLMClient.from_storage()


# ──────────────────────────────────────────────────────────────────────────────
# Utilitário interno de listagem (sem FakeMsg hack)
# ──────────────────────────────────────────────────────────────────────────────


async def _render_notebook_list(target, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Renderiza a lista de cadernos.
    'target' pode ser uma mensagem (update.message) ou um CallbackQuery.
    CORREÇÃO: elimina o FakeMsg hack — lógica centralizada aqui.
    """
    is_query = hasattr(target, "edit_message_text")

    async def _edit(text, **kwargs):
        if is_query:
            await target.edit_message_text(text, **kwargs)
        else:
            await target.edit_text(text, **kwargs)

    try:
        async with await _get_client() as client:
            notebooks = await client.notebooks.list()

        if not notebooks:
            await _edit("📭 Nenhum caderno encontrado. Que tal /criar um?")
            return

        keyboard = []
        for nb in notebooks[:15]:
            keyboard.append([InlineKeyboardButton(f"📘 {nb.title}", callback_data=f"sel:{nb.id}")])

        await _edit(
            "📚 <b>Seus Cadernos</b>\nClique em um para ativar e ver as opções:",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode=ParseMode.HTML,
        )
    except Exception as e:
        logger.exception("Erro ao renderizar lista de cadernos")
        await _edit(
            f"❌ Erro ao listar: <code>{_escape_html(str(e))}</code>",
            parse_mode=ParseMode.HTML,
        )


# ──────────────────────────────────────────────────────────────────────────────
# Comandos de Sistema
# ──────────────────────────────────────────────────────────────────────────────


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    logger.info("Comando /start recebido de %s", user.id)
    welcome = (
        f"👋 Olá, <b>{_escape_html(user.first_name)}</b>!\n\n"
        "Sou o seu assistente <b>Conhecedor Sênior</b>.\n\n"
        "🚀 <b>Início Rápido:</b>\n"
        "1. Digite /listar para ver seus cadernos\n"
        "2. Selecione um para ativar o menu\n"
        "3. Use /p [pergunta] para conversar\n\n"
        "💡 Use /ajuda para ver todos os comandos."
    )
    await update.message.reply_text(welcome, parse_mode=ParseMode.HTML)


async def cmd_ajuda(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    help_text = (
        "📖 <b>Guia de Comandos</b>\n\n"
        "📂 <b>Gestão</b>\n"
        "• /listar — Seus cadernos e menu de ações\n"
        "• /criar [nome] — Criar novo caderno\n"
        "• /pesquisar [assunto] — Busca na web + Novo Caderno\n"
        "• /info — Qual caderno está selecionado agora\n\n"
        "💬 <b>Interação</b>\n"
        "• /p [pergunta] — Conversa com o caderno ativo\n"
        "• /perguntar [id] [pergunta] — Formato manual\n\n"
        "✨ <b>Ferramentas</b>\n"
        "• /audio — Gera resumo em áudio\n"
        "• /quiz — Gera teste de conhecimento\n"
        "• /flashcards — Gera cartões de estudo\n"
        "• /infografico — Gera imagem de resumo\n\n"
        "🦴 <b>Diversão</b>\n"
        "• /caveman — Ativa/desativa modo homem das cavernas"
    )
    await update.message.reply_text(help_text, parse_mode=ParseMode.HTML)


async def cmd_info(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    active_id = context.user_data.get("active_nb_id")
    active_title = context.user_data.get("active_nb_title", "Nenhum")
    if not active_id:
        await update.message.reply_text("📍 Nenhum caderno ativo no momento. Use /listar.")
    else:
        await update.message.reply_text(
            f"📍 <b>Caderno Ativo:</b> {_escape_html(active_title)}\n"
            f"🆔 <code>{_escape_html(active_id)}</code>",
            parse_mode=ParseMode.HTML,
        )


# ──────────────────────────────────────────────────────────────────────────────
# Navegação e Callbacks
# ──────────────────────────────────────────────────────────────────────────────


async def cmd_listar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = await update.message.reply_text("🔍 Buscando seus cadernos no NotebookLM...")
    await _render_notebook_list(msg, context)


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    data = query.data

    if data.startswith("sel:"):
        nb_id = data.split(":")[1]

        try:
            async with await _get_client() as client:
                notebooks = await client.notebooks.list()
                nb = next((n for n in notebooks if n.id == nb_id), None)
                title = nb.title if nb else "Desconhecido"
        except Exception as e:
            logger.exception("Erro ao selecionar caderno")
            await query.edit_message_text(
                f"❌ Erro ao selecionar: <code>{_escape_html(str(e))}</code>",
                parse_mode=ParseMode.HTML,
            )
            return

        context.user_data["active_nb_id"] = nb_id
        context.user_data["active_nb_title"] = title

        keyboard = [
            [InlineKeyboardButton("🧠 Perguntar ao caderno", callback_data="act:ask")],
            [
                InlineKeyboardButton("🎙️ Áudio", callback_data="act:audio"),
                InlineKeyboardButton("📝 Quiz", callback_data="act:quiz"),
            ],
            [
                InlineKeyboardButton("🃏 Flashcards", callback_data="act:flash"),
                InlineKeyboardButton("🖼️ Info", callback_data="act:info"),
            ],
            [InlineKeyboardButton("⬅️ Voltar para Lista", callback_data="act:list")],
        ]
        await query.edit_message_text(
            f"✅ <b>Caderno Selecionado:</b> {_escape_html(title)}\n"
            f"🆔 <code>{_escape_html(nb_id)}</code>\n\n"
            "Escolha uma ação abaixo:",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode=ParseMode.HTML,
        )

    elif data == "act:list":
        # CORREÇÃO: usa _render_notebook_list diretamente, sem FakeMsg hack
        await _render_notebook_list(query, context)

    elif data == "act:ask":
        await query.message.reply_text(
            "💬 <b>Dica:</b> Use <code>/p sua pergunta</code> para conversar com este caderno!",
            parse_mode=ParseMode.HTML,
        )

    elif data.startswith("act:"):
        action = data.split(":")[1]
        nb_id = context.user_data.get("active_nb_id")
        if not nb_id:
            await query.answer("⚠️ Nenhum caderno ativo.", show_alert=True)
            return

        context.args = [nb_id]
        if action == "audio":
            await cmd_audio(update, context)
        elif action == "quiz":
            await cmd_quiz(update, context)
        elif action == "flash":
            await cmd_flashcards(update, context)
        elif action == "info":
            await cmd_infografico(update, context)


# ──────────────────────────────────────────────────────────────────────────────
# Lógica de Ferramentas
# ──────────────────────────────────────────────────────────────────────────────


async def _get_id_or_active(update: Update, context: ContextTypes.DEFAULT_TYPE) -> str | None:
    """Extrai ID do argumento ou do contexto ativo."""
    if context.args and len(context.args[0]) > 20:
        return context.args[0]
    return context.user_data.get("active_nb_id")


async def cmd_criar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.message.reply_text(
            "⚠️ Forneça um nome: <code>/criar Nome do Caderno</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    title = " ".join(context.args)
    msg = await update.message.reply_text(
        f"✨ Criando caderno <b>{_escape_html(title)}</b>...",
        parse_mode=ParseMode.HTML,
    )

    try:
        async with await _get_client() as client:
            nb = await client.notebooks.create(title)

        context.user_data["active_nb_id"] = nb.id
        context.user_data["active_nb_title"] = nb.title

        await msg.edit_text(
            f"✅ <b>Caderno Criado com Sucesso!</b>\n\n"
            f"📓 Título: {_escape_html(nb.title)}\n"
            f"🆔 <code>{_escape_html(nb.id)}</code>\n\n"
            f"Ele já está definido como seu caderno ativo.",
            parse_mode=ParseMode.HTML,
        )
    except Exception as e:
        logger.exception("Erro ao criar caderno")
        await msg.edit_text(
            f"❌ Erro na criação: <code>{_escape_html(str(e))}</code>",
            parse_mode=ParseMode.HTML,
        )


async def cmd_perguntar_alias(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    nb_id = await _get_id_or_active(update, context)

    if context.args and len(context.args[0]) > 20:
        question = " ".join(context.args[1:])
    else:
        question = " ".join(context.args) if context.args else ""

    if not nb_id:
        await update.message.reply_text(
            "📍 Selecione um caderno primeiro no /listar ou forneça o ID."
        )
        return
    if not question:
        await update.message.reply_text(
            "❓ Qual sua dúvida? Use: <code>/p Minha pergunta</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    caveman = context.user_data.get("caveman_mode", False)
    if caveman:
        question = question + _CAVEMAN_SUFFIX

    thinking_msg = (
        "🦴 <b>CAVEMAN PENSAR...</b>" if caveman else "🤔 <b>Consultando o conhecimento...</b>"
    )
    msg = await update.message.reply_text(thinking_msg, parse_mode=ParseMode.HTML)
    try:
        async with await _get_client() as client:
            result = await client.chat.ask(nb_id, question)

        resp_html = _md_to_html(result.answer)
        # Deleta a mensagem de busca e manda a resposta real (que pode ser longa)
        await msg.delete()
        await _reply_long(update, resp_html, title="💡 <b>Insight:</b>")
    except Exception as e:
        logger.exception("Erro ao perguntar")
        await msg.edit_text(
            f"❌ Erro na resposta: <code>{_escape_html(str(e))}</code>",
            parse_mode=ParseMode.HTML,
        )


async def cmd_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    nb_id = await _get_id_or_active(update, context)
    if not nb_id:
        await update.effective_message.reply_text("⚠️ Selecione um caderno primeiro com /listar.")
        return

    msg = await update.effective_message.reply_text(
        "📝 <b>Gerando Quiz Inteligente...</b>",
        parse_mode=ParseMode.HTML,
    )
    try:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = os.path.join(context.bot_data["download_dir"], f"quiz_{nb_id}_{ts}.md")
        async with await _get_client() as client:
            task = await client.artifacts.generate_quiz(nb_id)
            if not task.task_id:
                await msg.edit_text("❌ Falha ao iniciar geração do Quiz.")
                return
            await client.artifacts.wait_for_completion(nb_id, task.task_id, timeout=900.0)
            path = await client.artifacts.download_quiz(nb_id, out_path, output_format="markdown")

        with open(path, encoding="utf-8") as f:
            content = f.read()

        # Deleta msg de espera e manda o conteúdo particionado
        await msg.delete()
        await _reply_long(update, _md_to_html(content), title="✅ <b>Seu Quiz está pronto!</b>")
        # CORREÇÃO: usa 'with' para garantir fechamento do file handle
        with open(path, "rb") as doc_file:
            await update.effective_message.reply_document(
                document=doc_file, filename=f"quiz_{nb_id[:8]}.md", caption="📄 Quiz em Markdown."
            )

        await msg.delete()
    except Exception as e:
        logger.exception("Erro no Quiz")
        await msg.edit_text(
            f"❌ Erro no Quiz: <code>{_escape_html(str(e))}</code>",
            parse_mode=ParseMode.HTML,
        )


async def cmd_audio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    nb_id = await _get_id_or_active(update, context)
    if not nb_id:
        await update.effective_message.reply_text("⚠️ Selecione um caderno primeiro com /listar.")
        return

    msg = await update.effective_message.reply_text(
        "🎙️ <b>Gerando Podcast (3-5 min)...</b>",
        parse_mode=ParseMode.HTML,
    )
    try:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = os.path.join(context.bot_data["download_dir"], f"audio_{nb_id}_{ts}.wav")
        async with await _get_client() as client:
            task = await client.artifacts.generate_audio(nb_id)
            if not task.task_id:
                await msg.edit_text(
                    "❌ O NotebookLM não iniciou a geração do áudio. Tente novamente em instantes."
                )
                return
            await client.artifacts.wait_for_completion(nb_id, task.task_id, timeout=900.0)
            path = await client.artifacts.download_audio(nb_id, out_path)

        # CORREÇÃO: usa 'with' para garantir fechamento do file handle
        with open(path, "rb") as audio_file:
            await update.effective_message.reply_audio(
                audio=audio_file,
                title=f"Podcast - {context.user_data.get('active_nb_title', nb_id[:8])}",
                caption="🎧 Podcast gerado!",
            )

        await msg.delete()
    except Exception as e:
        logger.exception("Erro no Áudio")
        # CORREÇÃO: parse_mode + escape para evitar crash com chars especiais no erro
        await msg.edit_text(
            f"❌ Erro no Áudio: <code>{_escape_html(str(e))}</code>",
            parse_mode=ParseMode.HTML,
        )


async def cmd_flashcards(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    nb_id = await _get_id_or_active(update, context)
    if not nb_id:
        await update.effective_message.reply_text("⚠️ Selecione um caderno primeiro com /listar.")
        return

    msg = await update.effective_message.reply_text(
        "🃏 <b>Criando Flashcards...</b>",
        parse_mode=ParseMode.HTML,
    )
    try:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = os.path.join(context.bot_data["download_dir"], f"flash_{nb_id}_{ts}.md")
        async with await _get_client() as client:
            task = await client.artifacts.generate_flashcards(nb_id)
            if not task.task_id:
                await msg.edit_text(
                    "❌ Falha ao iniciar geração dos Flashcards. Verifique se o caderno contém fontes válidas."
                )
                return
            await client.artifacts.wait_for_completion(nb_id, task.task_id, timeout=900.0)
            path = await client.artifacts.download_flashcards(
                nb_id, out_path, output_format="markdown"
            )

        with open(path, encoding="utf-8") as f:
            content = f.read()

        await msg.delete()
        await _reply_long(update, _md_to_html(content), title="✅ <b>Flashcards:</b>")
        # CORREÇÃO: usa 'with' para garantir fechamento do file handle
        with open(path, "rb") as doc_file:
            await update.effective_message.reply_document(
                document=doc_file, filename=f"flashcards_{nb_id[:8]}.md", caption="📄 Flashcards."
            )

        await msg.delete()
    except Exception as e:
        logger.exception("Erro nos Flashcards")
        # CORREÇÃO: parse_mode + escape para evitar crash com chars especiais no erro
        await msg.edit_text(
            f"❌ Erro nos Flashcards: <code>{_escape_html(str(e))}</code>",
            parse_mode=ParseMode.HTML,
        )


async def cmd_infografico(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    nb_id = await _get_id_or_active(update, context)
    if not nb_id:
        await update.effective_message.reply_text("⚠️ Selecione um caderno primeiro com /listar.")
        return

    msg = await update.effective_message.reply_text(
        "🖼️ <b>Gerando Infográfico...</b>",
        parse_mode=ParseMode.HTML,
    )
    try:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = os.path.join(context.bot_data["download_dir"], f"info_{nb_id}_{ts}.png")
        async with await _get_client() as client:
            task = await client.artifacts.generate_infographic(nb_id)

            task_id = task.task_id
            if not task_id:
                # Tentar encontrar um infográfico recém-criado como fallback (Google retorna null às vezes)
                await msg.edit_text(
                    "⏳ Geração iniciada, mas o ID não foi retornado. Buscando na lista..."
                )
                await asyncio.sleep(8)
                arts = await client.artifacts.list_infographics(nb_id)
                if arts:
                    # O mais provável é o último da lista ser o novo
                    task_id = arts[-1].id
                else:
                    await msg.edit_text("❌ O NotebookLM não confirmou a criação do infográfico.")
                    return

            await client.artifacts.wait_for_completion(nb_id, task_id, timeout=900.0)
            path = await client.artifacts.download_infographic(nb_id, out_path)

        # CORREÇÃO: usa 'with' para garantir fechamento do file handle
        with open(path, "rb") as photo_file:
            await update.effective_message.reply_photo(photo=photo_file, caption="🖼️ Resumo Visual!")

        await msg.delete()
    except Exception as e:
        logger.exception("Erro no Infográfico")
        # CORREÇÃO: parse_mode + escape para evitar crash com chars especiais no erro
        await msg.edit_text(
            f"❌ Erro no Infográfico: <code>{_escape_html(str(e))}</code>",
            parse_mode=ParseMode.HTML,
        )


async def cmd_pesquisar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.message.reply_text(
            "⚠️ Use: <code>/pesquisar assunto</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    query_text = " ".join(context.args)
    msg = await update.message.reply_text(
        f"🔎 <b>Semeando conhecimento sobre '{_escape_html(query_text)}'...</b>",
        parse_mode=ParseMode.HTML,
    )
    try:
        if not DDGS:
            await msg.edit_text(
                "❌ Recurso de pesquisa não disponível (biblioteca duckduckgo-search faltando)."
            )
            return

        with DDGS() as ddgs:
            results = list(ddgs.text(query_text, max_results=3))

        if not results:
            await msg.edit_text("❌ Não encontrei boas referências na web.")
            return

        await msg.edit_text("📂 Criando caderno e adicionando fontes...", parse_mode=ParseMode.HTML)

        async with await _get_client() as client:
            nb = await client.notebooks.create(f"Pesquisa: {query_text}")
            failed = 0
            for res in results:
                try:
                    await client.sources.add_url(nb.id, res["href"], wait=True)
                except Exception as url_err:
                    # CORREÇÃO: loga o erro em vez de silenciar com bare except
                    logger.warning("Falha ao adicionar URL %s: %s", res.get("href"), url_err)
                    failed += 1

        context.user_data["active_nb_id"] = nb.id
        context.user_data["active_nb_title"] = nb.title

        suffix = f" ({failed} fonte(s) falharam)" if failed else ""
        await msg.edit_text(
            f"✅ <b>Caderno Inteligente Pronto!</b>\nTítulo: {_escape_html(nb.title)}{suffix}",
            parse_mode=ParseMode.HTML,
        )
    except Exception as e:
        logger.exception("Erro na pesquisa")
        await msg.edit_text(
            f"❌ Erro na pesquisa: <code>{_escape_html(str(e))}</code>",
            parse_mode=ParseMode.HTML,
        )


async def cmd_addurl(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    nb_id = await _get_id_or_active(update, context)
    if not nb_id:
        await update.message.reply_text("⚠️ Selecione um caderno primeiro com /listar.")
        return
    if not context.args:
        await update.message.reply_text(
            "⚠️ Use: <code>/addurl [url]</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    url = context.args[-1]
    msg = await update.message.reply_text("⏳ Adicionando...")
    try:
        async with await _get_client() as client:
            await client.sources.add_url(nb_id, url, wait=True)
        await msg.edit_text(
            f"✅ Fonte <code>{_escape_html(url)}</code> adicionada!",
            parse_mode=ParseMode.HTML,
        )
    except Exception as e:
        logger.exception("Erro ao adicionar URL")
        await msg.edit_text(
            f"❌ Erro: <code>{_escape_html(str(e))}</code>",
            parse_mode=ParseMode.HTML,
        )


async def cmd_addtexto(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    nb_id = await _get_id_or_active(update, context)
    if not nb_id:
        await update.message.reply_text("⚠️ Selecione um caderno primeiro com /listar.")
        return
    if not context.args:
        await update.message.reply_text(
            "⚠️ Use: <code>/addtexto Título | Conteúdo</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    content = " ".join(context.args)
    title, _, text = content.partition("|")
    msg = await update.message.reply_text("⏳ Salvando nota...", parse_mode=ParseMode.HTML)
    try:
        async with await _get_client() as client:
            await client.sources.add_text(nb_id, title.strip(), text.strip(), wait=True)
        await msg.edit_text(
            f"✅ Texto <b>{_escape_html(title.strip())}</b> salvo!",
            parse_mode=ParseMode.HTML,
        )
    except Exception as e:
        logger.exception("Erro ao salvar texto")
        await msg.edit_text(
            f"❌ Erro ao salvar: <code>{_escape_html(str(e))}</code>",
            parse_mode=ParseMode.HTML,
        )


async def cmd_caveman(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    current = context.user_data.get("caveman_mode", False)
    context.user_data["caveman_mode"] = not current

    if context.user_data["caveman_mode"]:
        await update.message.reply_text(
            "🦴 <b>MODO CAVERNA ATIVADO!</b>\n\nUGH! EU RESPONDER AGORA! PERGUNTAR COM /p!",
            parse_mode=ParseMode.HTML,
        )
    else:
        await update.message.reply_text(
            "🎩 <b>Modo civilizado restaurado.</b>\n\n"
            "O assistente voltará a responder de forma elaborada.",
            parse_mode=ParseMode.HTML,
        )


async def handle_unknown(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("❓ Comando não reconhecido. Use /ajuda para ver as opções.")
