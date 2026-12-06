"""Handler de consulta de cotação."""

from telegram import Update
from telegram.ext import ContextTypes

from pycriptocoin_bot.features.quotes.service import get_crypto_quote
from pycriptocoin_bot.infrastructure.binance.prices import (
    BinanceAPIError,
    format_number,
)
from pycriptocoin_bot.interfaces.telegram.market_access import resolve_market_symbol


async def cotacao(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Consulta o preço e as estatísticas de uma criptomoeda."""

    if update.effective_message is None:
        return

    if len(context.args) != 1:
        await update.effective_message.reply_text(
            "Informe uma criptomoeda.\n\n"
            "Exemplo: /cotacao bitcoin"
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
    quote_asset = market_symbol.quote_asset
    settings = context.application.bot_data["settings"]

    try:
        ticker = await get_crypto_quote(
            symbol=symbol,
            settings=settings,
        )

    except BinanceAPIError as error:
        await update.effective_message.reply_text(
            f"Erro ao consultar a Binance:\n{error}"
        )
        return

    asset_display_name = market_symbol.asset_name

    if ticker.price_change_percent > 0:
        emoji = "🟢"
        percent_sign = "+"

    elif ticker.price_change_percent < 0:
        emoji = "🔴"
        percent_sign = ""

    else:
        emoji = "⚪"
        percent_sign = ""

    change_sign = "+" if ticker.price_change > 0 else ""

    message = (
        f"📊 {asset_display_name} ({ticker.symbol})\n\n"

        f"💵 Último preço:\n"
        f"{format_number(ticker.last_price)} {quote_asset}\n\n"

        f"{emoji} Variação em 24h:\n"
        f"{percent_sign}"
        f"{format_number(ticker.price_change_percent)}%\n\n"

        f"💹 Variação de preço:\n"
        f"{change_sign}"
        f"{format_number(ticker.price_change)} {quote_asset}\n\n"

        f"📈 Máxima em 24h:\n"
        f"{format_number(ticker.high_price)} {quote_asset}\n\n"

        f"📉 Mínima em 24h:\n"
        f"{format_number(ticker.low_price)} {quote_asset}\n\n"

        f"📦 Volume negociado:\n"
        f"{format_number(ticker.quote_volume)} {quote_asset}\n\n"

        "Fonte: Binance Spot"
    )

    await update.effective_message.reply_text(message)


# ============================================================
# ANÁLISE INTELIGENTE
# ============================================================
