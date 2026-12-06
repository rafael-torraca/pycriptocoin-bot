"""Comandos voltados à consulta pontual de análises técnicas."""

import logging
from html import escape

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from pycriptocoin_bot.interfaces.telegram.market_access import resolve_market_symbol
from pycriptocoin_bot.features.analysis.service import analyze_asset
from pycriptocoin_bot.interfaces.telegram.reports import build_technical_report
from pycriptocoin_bot.infrastructure.binance.prices import BinanceAPIError
from pycriptocoin_bot.interfaces.telegram.presentation import (
    classification_emoji,
    split_telegram_message,
)
from pycriptocoin_bot.features.analysis.interpretation import build_asset_interpretation


logger = logging.getLogger(__name__)


async def analisar(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Gera uma análise técnica sem cadastrar o ativo no monitoramento."""

    message = update.effective_message

    if message is None:
        return

    if len(context.args) != 1:
        await message.reply_text(
            "Informe uma criptomoeda para analisar.\n\n"
            "Exemplos:\n"
            "/analisar bitcoin\n"
            "/analisar ethereum\n"
            "/analisar LINKUSDT"
        )
        return

    try:
        market_symbol = await resolve_market_symbol(
            context,
            context.args[0],
        )
    except BinanceAPIError as error:
        await message.reply_text(
            f"Não foi possível consultar o catálogo da Binance: {error}"
        )
        return

    if market_symbol is None:
        await message.reply_text(
            "Par ou ativo não encontrado entre os pares Spot ativos.\n\n"
            "Use /buscar seguido do ticker ou nome para pesquisar."
        )
        return

    symbol = market_symbol.symbol
    asset_name = market_symbol.asset_name
    settings = context.application.bot_data["settings"]

    status_message = await message.reply_text(
        f"🔎 Analisando {asset_name} ({symbol})...\n"
        "Esta consulta não adicionará o ativo à sua lista."
    )

    try:
        analyses, classification = await analyze_asset(
            symbol=symbol,
            settings=settings,
        )
    except Exception:
        logger.exception(
            "Erro ao realizar análise pontual de %s.",
            symbol,
        )
        await status_message.edit_text(
            f"⚠️ Não foi possível concluir a análise de "
            f"{asset_name} ({symbol}) agora.\n"
            "Tente novamente mais tarde."
        )
        return

    technical_report = build_technical_report(
        analyses=analyses,
        settings=settings,
    )
    general_interpretation = build_asset_interpretation(analyses)

    introduction = (
        f"🔎 <b>ANÁLISE PONTUAL</b>\n\n"
        f"🪙 <b>{escape(asset_name)} ({escape(symbol)})</b>\n"
        "Este ativo não foi adicionado à sua lista."
    )

    if not classification.available:
        classification_reason = escape(
            str(classification.reason or "")
        )
        classification_text = (
            f"{classification_reason}\n\n"
            "<b>CLASSIFICAÇÃO DO MERCADO</b> — "
            "⚪ Classificação indisponível"
        )
    else:
        emoji = classification_emoji(classification.code)
        classification_text = (
            "<b>CLASSIFICAÇÃO DO MERCADO</b> — "
            f"{emoji} {escape(classification.label)}"
        )

    report = (
        "<b>ANÁLISE TÉCNICA</b>\n\n"
        f"{technical_report}\n\n"
        "<b>INTERPRETAÇÃO GERAL DA CRIPTOMOEDA</b>\n"
        f"{general_interpretation}\n\n"
        f"{classification_text}"
    )
    complete_message = f"{introduction}\n\n{report}"

    if len(complete_message) <= 4000:
        await status_message.edit_text(
            complete_message,
            parse_mode=ParseMode.HTML,
        )
        return

    await status_message.edit_text(
        f"{introduction}\n\n"
        "O relatório técnico foi dividido em mensagens abaixo.",
        parse_mode=ParseMode.HTML,
    )

    for chunk in split_telegram_message(report):
        await message.reply_text(
            chunk,
            parse_mode=ParseMode.HTML,
        )
