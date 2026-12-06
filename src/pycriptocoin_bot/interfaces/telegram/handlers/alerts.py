"""Handlers para criação e gerenciamento de alertas de preço."""

from decimal import Decimal, InvalidOperation

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from pycriptocoin_bot.infrastructure.persistence.connection import (
    add_price_alert,
    list_price_alerts,
    reactivate_price_alert,
    remove_price_alert,
)
from pycriptocoin_bot.infrastructure.binance.prices import (
    BinanceAPIError,
    format_number,
)
from pycriptocoin_bot.interfaces.telegram.market_access import resolve_market_symbol
from pycriptocoin_bot.interfaces.telegram.menu import build_alerts_screen


async def alerta(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Cria um alerta personalizado de preço."""

    if update.effective_message is None:
        return

    if (
        update.effective_user is None
        or update.effective_chat is None
    ):
        return

    if len(context.args) != 3:
        await update.effective_message.reply_text(
            "Formato incorreto.\n\n"
            "Exemplos:\n"
            "/alerta bitcoin abaixo 50000\n"
            "/alerta ethereum acima 3000"
        )
        return

    asset_name = context.args[0]
    condition = context.args[1].lower()
    raw_price = context.args[2].replace(",", ".")

    try:
        market_symbol = await resolve_market_symbol(
            context,
            asset_name,
        )
    except BinanceAPIError as error:
        await update.effective_message.reply_text(
            f"Não foi possível consultar o catálogo da Binance: {error}"
        )
        return

    if market_symbol is None:
        await update.effective_message.reply_text(
            "Par ou ativo não encontrado entre os pares Spot ativos.\n\n"
            "Use /buscar para pesquisar ou informe o par completo."
        )
        return

    symbol = market_symbol.symbol
    asset_name = market_symbol.asset_name
    quote_asset = market_symbol.quote_asset

    if condition not in ("acima", "abaixo"):
        await update.effective_message.reply_text(
            "Condição inválida.\n\n"
            "Utilize 'acima' ou 'abaixo'."
        )
        return

    try:
        target_price = Decimal(raw_price)

        if (
            not target_price.is_finite()
            or target_price <= 0
        ):
            raise InvalidOperation

    except (InvalidOperation, ValueError):
        await update.effective_message.reply_text(
            "Preço inválido. Informe um número positivo.\n\n"
            "Exemplo: /alerta bitcoin abaixo 50000"
        )
        return

    direction = (
        "above" if condition == "acima"
        else "below"
    )

    settings = context.application.bot_data["settings"]

    alert_id = add_price_alert(
        db_path=settings.database_path,
        user_id=update.effective_user.id,
        chat_id=update.effective_chat.id,
        symbol=symbol,
        asset_name=asset_name,
        target_price=target_price,
        direction=direction,
    )

    await update.effective_message.reply_text(
        "✅ ALERTA CADASTRADO!\n\n"
        f"🆔 Identificação: #{alert_id}\n"
        f"🪙 Ativo: {asset_name} ({symbol})\n"
        f"🎯 Meta: {format_number(target_price)} {quote_asset}\n"
        f"📋 Condição: preço {condition}\n\n"
        f"⏱ Verificação: a cada "
        f"{settings.monitor_interval_seconds} segundos.\n\n"
        "Você receberá uma notificação quando "
        "a condição for atingida."
    )


async def alertas(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Lista os alertas e apresenta botões para gerenciá-los."""

    if update.effective_message is None:
        return

    if (
        update.effective_user is None
        or update.effective_chat is None
    ):
        return

    text, keyboard = await build_alerts_screen(
        context,
        update.effective_user.id,
        update.effective_chat.id,
    )

    await update.effective_message.reply_text(
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=keyboard,
    )


async def remover_alerta(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Exclui um alerta de preço do usuário."""

    if update.effective_message is None:
        return

    if (
        update.effective_user is None
        or update.effective_chat is None
    ):
        return

    if len(context.args) != 1:
        await update.effective_message.reply_text(
            "Informe o ID do alerta.\n\n"
            "Exemplo: /remover_alerta 1"
        )
        return

    try:
        alert_id = int(context.args[0])

        if alert_id <= 0:
            raise ValueError

    except ValueError:
        await update.effective_message.reply_text(
            "ID inválido. Informe um número inteiro positivo."
        )
        return

    settings = context.application.bot_data["settings"]

    removed = remove_price_alert(
        settings.database_path,
        update.effective_user.id,
        update.effective_chat.id,
        alert_id,
    )

    if not removed:
        await update.effective_message.reply_text(
            "Alerta não encontrado."
        )
        return

    await update.effective_message.reply_text(
        f"✅ Alerta #{alert_id} removido."
    )


async def reativar_alerta(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Reativa um alerta de preço que já foi disparado."""

    if update.effective_message is None:
        return

    if (
        update.effective_user is None
        or update.effective_chat is None
    ):
        return

    if len(context.args) != 1:
        await update.effective_message.reply_text(
            "Informe o ID do alerta.\n\n"
            "Exemplo: /reativar_alerta 1"
        )
        return

    try:
        alert_id = int(context.args[0])

        if alert_id <= 0:
            raise ValueError

    except ValueError:
        await update.effective_message.reply_text(
            "ID inválido."
        )
        return

    settings = context.application.bot_data["settings"]

    reactivated = reactivate_price_alert(
        settings.database_path,
        update.effective_user.id,
        update.effective_chat.id,
        alert_id,
    )

    if not reactivated:
        await update.effective_message.reply_text(
            "Não foi possível reativar o alerta.\n"
            "Verifique se ele existe e já foi disparado."
        )
        return

    await update.effective_message.reply_text(
        f"✅ Alerta #{alert_id} reativado!\n\n"
        "Ele será novamente verificado pelo monitor."
    )
