"""Comandos gerais da interface do Telegram."""

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from pycriptocoin_bot.interfaces.telegram.menu import (
    HELP_TEXT,
    pop_pending_menu_action,
    send_main_menu,
)


async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Inicia o bot e apresenta o menu principal."""

    if update.effective_user is not None:
        pop_pending_menu_action(context, update.effective_user.id)

    if update.effective_message is None:
        return

    await send_main_menu(update.effective_message)


async def ajuda(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Apresenta o guia de uso organizado por finalidade."""

    del context

    if update.effective_message is None:
        return

    await update.effective_message.reply_text(
        HELP_TEXT,
        parse_mode=ParseMode.HTML,
    )
