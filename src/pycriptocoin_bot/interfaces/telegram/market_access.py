"""Acesso compartilhado ao catálogo Spot da Binance."""

from telegram.ext import ContextTypes

from pycriptocoin_bot.infrastructure.binance.catalog import (
    BinanceSymbolCatalog,
    SpotSymbol,
)


def get_symbol_catalog(
    context: ContextTypes.DEFAULT_TYPE,
) -> BinanceSymbolCatalog:
    """Obtém o catálogo compartilhado ou cria uma instância sob demanda."""

    bot_data = context.application.bot_data
    catalog = bot_data.get("symbol_catalog")

    if catalog is None:
        settings = bot_data["settings"]
        catalog = BinanceSymbolCatalog(
            base_url=settings.binance_base_url,
            client=getattr(settings, "http_client", None),
        )
        bot_data["symbol_catalog"] = catalog

    return catalog


async def resolve_market_symbol(
    context: ContextTypes.DEFAULT_TYPE,
    query: str,
) -> SpotSymbol | None:
    """Resolve ticker, nome conhecido ou par Spot completo."""

    return await get_symbol_catalog(context).resolve(query)
