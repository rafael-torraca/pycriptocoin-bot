"""Serviços de consulta de cotação de criptomoedas."""

from pycriptocoin_bot.core.config import Settings
from pycriptocoin_bot.infrastructure.binance.prices import (
    Ticker24h,
    get_ticker_24h,
)


async def get_crypto_quote(
    symbol: str,
    settings: Settings,
) -> Ticker24h:
    """Obtém o ticker de 24 horas para um par Spot."""

    return await get_ticker_24h(
        symbol=symbol,
        base_url=settings.binance_base_url,
        client=settings.http_client,
    )
