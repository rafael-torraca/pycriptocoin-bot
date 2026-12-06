"""Handlers de cadastro, consulta e remoção de criptomoedas."""

import logging
from html import escape

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from pycriptocoin_bot.features.analysis.interpretation import (
    build_asset_interpretation,
)
from pycriptocoin_bot.features.analysis.service import analyze_asset
from pycriptocoin_bot.infrastructure.persistence.connection import (
    add_watched_asset,
    list_watched_assets,
    remove_watched_asset,
)
from pycriptocoin_bot.infrastructure.binance.prices import BinanceAPIError
from pycriptocoin_bot.interfaces.telegram.market_access import (
    get_symbol_catalog,
    resolve_market_symbol,
)
from pycriptocoin_bot.interfaces.telegram.menu import build_assets_screen
from pycriptocoin_bot.interfaces.telegram.presentation import (
    classification_emoji,
    split_telegram_message,
)
from pycriptocoin_bot.interfaces.telegram.reports import build_technical_report
from pycriptocoin_bot.features.cryptocurrencies.service import (
    find_tracked_symbol_for_removal,
)


logger = logging.getLogger(__name__)


async def buscar(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Pesquisa pares Spot disponíveis na Binance."""

    if update.effective_message is None:
        return

    if not context.args:
        await update.effective_message.reply_text(
            "Informe o nome, ticker ou par que deseja pesquisar.\n\n"
            "Exemplos:\n"
            "/buscar link\n"
            "/buscar LTC\n"
            "/buscar ETHBTC"
        )
        return

    query = " ".join(context.args)

    try:
        matches = await get_symbol_catalog(context).search(
            query,
            limit=10,
        )
    except BinanceAPIError as error:
        await update.effective_message.reply_text(
            f"Não foi possível consultar o catálogo da Binance: {error}"
        )
        return

    if not matches:
        await update.effective_message.reply_text(
            "Nenhum par Spot ativo encontrado para essa pesquisa."
        )
        return

    lines = [
        "🔎 PARES SPOT ENCONTRADOS",
        "",
    ]

    for item in matches:
        lines.append(
            f"🪙 {item.asset_name} — {item.symbol} "
            f"({item.base_asset}/{item.quote_asset})"
        )

    lines.extend([
        "",
        "Use o par completo para escolher a cotação:",
        f"/cotacao {matches[0].symbol}",
        f"/adicionar {matches[0].symbol}",
    ])

    await update.effective_message.reply_text("\n".join(lines))


async def adicionar(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Cadastra uma criptomoeda e apresenta seu relatório técnico."""

    if update.effective_message is None:
        return

    if (
        update.effective_user is None
        or update.effective_chat is None
    ):
        return

    if len(context.args) != 1:
        await update.effective_message.reply_text(
            "Informe uma criptomoeda.\n\n"
            "Exemplos:\n"
            "/adicionar bitcoin\n"
            "/adicionar ethereum\n"
            "/adicionar solana"
        )
        return

    try:
        market_symbol = await resolve_market_symbol(
            context,
            context.args[0],
        )
    except BinanceAPIError as error:
        await update.effective_message.reply_text(
            f"Não foi possível consultar o catálogo da Binance: {error}"
        )
        return

    if market_symbol is None:
        await update.effective_message.reply_text(
            "Par ou ativo não encontrado entre os pares Spot ativos.\n\n"
            "Use /buscar seguido do ticker ou nome para pesquisar."
        )
        return

    symbol = market_symbol.symbol
    settings = context.application.bot_data["settings"]
    asset_name = market_symbol.asset_name

    created = add_watched_asset(
        db_path=settings.database_path,
        user_id=update.effective_user.id,
        chat_id=update.effective_chat.id,
        symbol=symbol,
        asset_name=asset_name,
    )

    if created:
        status_text = (
            f"✅ {asset_name} ({symbol}) cadastrada com sucesso!"
        )

    else:
        status_text = (
            f"ℹ️ {asset_name} ({symbol}) já estava cadastrada."
        )

    status_message = await update.effective_message.reply_text(
        f"{status_text}\n\n"
        "🔎 Consultando a Binance e analisando o mercado..."
    )

    try:
        analyses, classification = await analyze_asset(
            symbol=symbol,
            settings=settings,
        )

    except Exception:
        logger.exception(
            "Erro ao realizar análise inicial de %s.",
            symbol,
        )

        await status_message.edit_text(
            f"{status_text}\n\n"
            "⚠️ Não foi possível concluir a análise agora.\n"
            "O ativo continua cadastrado e será "
            "considerado pelo monitoramento."
        )

        return

    technical_report = build_technical_report(
        analyses=analyses,
        settings=settings,
    )

    # Uma única interpretação geral, considerando os seis períodos.
    general_interpretation = build_asset_interpretation(
        analyses
    )

    # Nome e símbolo vêm do catálogo interno de ativos.
    introduction = (
        f"{status_text}\n\n"
        f"🪙 <b>{asset_name} ({symbol})</b>"
    )

    # --------------------------------------------------------
    # CLASSIFICAÇÃO INDISPONÍVEL
    # --------------------------------------------------------

    if not classification.available:

        classification_reason = escape(
            str(classification.reason or "")
        )

        report = (
            "<b>ANÁLISE TÉCNICA</b>\n\n"
            f"{technical_report}\n\n"

            f"{classification_reason}\n\n"

            "O ativo continua cadastrado e será "
            "considerado pelo monitoramento.\n\n"

            "<b>INTERPRETAÇÃO GERAL DA CRIPTOMOEDA</b>\n"
            f"{general_interpretation}\n\n"

            "<b>CLASSIFICAÇÃO DO MERCADO</b> — "
            "⚪ Classificação indisponível"
        )

        complete_message = (
            f"{introduction}\n\n{report}"
        )

        if len(complete_message) <= 4000:

            await status_message.edit_text(
                complete_message,
                parse_mode=ParseMode.HTML,
            )

        else:

            await status_message.edit_text(
                f"{introduction}\n\n"
                "O relatório técnico será enviado em mensagens abaixo.",
                parse_mode=ParseMode.HTML,
            )

            report_chunks = split_telegram_message(
                report
            )

            for chunk in report_chunks:
                await update.effective_message.reply_text(
                    chunk,
                    parse_mode=ParseMode.HTML,
                )

        return

    # --------------------------------------------------------
    # CLASSIFICAÇÃO DISPONÍVEL
    # --------------------------------------------------------

    emoji = classification_emoji(
        classification.code
    )

    # A classificação fica depois da interpretação geral.
    # O título e o resultado permanecem juntos na mesma linha,
    # inclusive quando o relatório é dividido em mensagens.
    report = (
        "<b>ANÁLISE TÉCNICA</b>\n\n"
        f"{technical_report}\n\n"

        "<b>INTERPRETAÇÃO GERAL DA CRIPTOMOEDA</b>\n"
        f"{general_interpretation}\n\n"

        "<b>CLASSIFICAÇÃO DO MERCADO</b> — "
        f"{emoji} {classification.label}"
    )

    complete_message = (
        f"{introduction}\n\n{report}"
    )

    if len(complete_message) <= 4000:

        await status_message.edit_text(
            complete_message,
            parse_mode=ParseMode.HTML,
        )

    else:

        # A confirmação aparece somente nesta primeira mensagem.
        await status_message.edit_text(
            f"{introduction}\n\n"
            "O relatório técnico foi dividido "
            "em mensagens abaixo.",
            parse_mode=ParseMode.HTML,
        )

        report_chunks = split_telegram_message(
            report
        )

        for chunk in report_chunks:
            await update.effective_message.reply_text(
                chunk,
                parse_mode=ParseMode.HTML,
            )


async def ativos(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Lista as criptomoedas e apresenta ações para removê-las."""

    if update.effective_message is None:
        return

    if (
        update.effective_user is None
        or update.effective_chat is None
    ):
        return

    text, keyboard = build_assets_screen(
        context,
        update.effective_user.id,
        update.effective_chat.id,
    )

    await update.effective_message.reply_text(
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=keyboard,
    )


async def remover(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Remove uma criptomoeda do monitoramento."""

    if update.effective_message is None:
        return

    if (
        update.effective_user is None
        or update.effective_chat is None
    ):
        return

    if len(context.args) != 1:
        await update.effective_message.reply_text(
            "Informe uma criptomoeda.\n\n"
            "Exemplo: /remover bitcoin"
        )
        return

    try:
        market_symbol = await resolve_market_symbol(
            context,
            context.args[0],
        )
    except BinanceAPIError as error:
        await update.effective_message.reply_text(
            f"Não foi possível consultar o catálogo da Binance: {error}"
        )
        return

    settings = context.application.bot_data["settings"]

    if market_symbol is None:
        # Um par pode deixar de negociar na Binance depois de ter sido
        # cadastrado. Ainda assim, o usuário precisa conseguir removê-lo.
        # Para isso, procuramos apenas na própria lista do usuário e só
        # aceitamos um resultado inequívoco.
        existing_assets = list_watched_assets(
            settings.database_path,
            update.effective_user.id,
            update.effective_chat.id,
        )
        existing_assets = list_watched_assets(
            settings.database_path,
            update.effective_user.id,
            update.effective_chat.id,
        )
        match = find_tracked_symbol_for_removal(
            context.args[0],
            existing_assets,
        )

        if match is None:
            await update.effective_message.reply_text(
                "Par não encontrado entre os pares Spot ativos ou não está "
                "cadastrado.\n\n"
                "Se o ativo já estiver na sua lista, informe o par completo "
                "(por exemplo, /remover BTCUSDT)."
            )
            return

        symbol, asset_name = match
    else:
        symbol = market_symbol.symbol
        asset_name = market_symbol.asset_name

    removed = remove_watched_asset(
        settings.database_path,
        update.effective_user.id,
        update.effective_chat.id,
        symbol,
    )

    if not removed:
        await update.effective_message.reply_text(
            "Essa criptomoeda não está na sua lista."
        )
        return

    await update.effective_message.reply_text(
        f"✅ {asset_name} ({symbol}) removida do monitoramento."
    )


# ============================================================
# ALERTAS DE PREÇO
# ============================================================
