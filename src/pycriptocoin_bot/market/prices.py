from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

import httpx

from pycriptocoin_bot.market.http import request_json


SUPPORTED_ASSETS = {
    "bitcoin": "BTCUSDT",
    "btc": "BTCUSDT",
    "ethereum": "ETHUSDT",
    "eth": "ETHUSDT",
    "solana": "SOLUSDT",
    "sol": "SOLUSDT",
    "binancecoin": "BNBUSDT",
    "bnb": "BNBUSDT",
    "cardano": "ADAUSDT",
    "ada": "ADAUSDT",
    "ripple": "XRPUSDT",
    "xrp": "XRPUSDT",
    "dogecoin": "DOGEUSDT",
    "doge": "DOGEUSDT",
}

ASSET_NAMES = {
    "BTCUSDT": "Bitcoin",
    "ETHUSDT": "Ethereum",
    "SOLUSDT": "Solana",
    "BNBUSDT": "BNB",
    "ADAUSDT": "Cardano",
    "XRPUSDT": "XRP",
    "DOGEUSDT": "Dogecoin",
}


class BinanceAPIError(Exception):
    """Representa erros de comunicação com a Binance."""


@dataclass(frozen=True)
class Ticker24h:
    symbol: str
    last_price: Decimal
    price_change: Decimal
    price_change_percent: Decimal
    high_price: Decimal
    low_price: Decimal
    quote_volume: Decimal


def resolve_symbol(asset_name: str) -> str | None:
    """Converte nome ou sigla em um par da Binance."""

    return SUPPORTED_ASSETS.get(asset_name.strip().lower())


def format_number(value: Decimal) -> str:
    """Formata números no padrão brasileiro."""

    formatted = f"{value:,.2f}"
    return (
        formatted.replace(",", "X")
        .replace(".", ",")
        .replace("X", ".")
    )


async def _fetch_json(
    url: str,
    params: dict[str, str],
    client: httpx.AsyncClient | None,
):
    try:
        return await request_json(url, params, client)
    except httpx.HTTPStatusError as error:
        raise BinanceAPIError(
            f"A Binance respondeu com HTTP {error.response.status_code}."
        ) from error
    except httpx.RequestError as error:
        raise BinanceAPIError(
            "Não foi possível obter uma resposta válida da Binance."
        ) from error


async def get_current_price(
    symbol: str,
    base_url: str,
    client: httpx.AsyncClient | None = None,
) -> Decimal:
    """Consulta o preço atual, reutilizando o cliente quando fornecido."""

    data = await _fetch_json(
        f"{base_url.rstrip('/')}/api/v3/ticker/price",
        {"symbol": symbol},
        client,
    )

    try:
        price = Decimal(data["price"])
        if not price.is_finite() or price <= 0:
            raise InvalidOperation
        return price
    except (KeyError, TypeError, InvalidOperation, ValueError) as error:
        raise BinanceAPIError(
            "A Binance retornou um preço inválido."
        ) from error


async def get_ticker_24h(
    symbol: str,
    base_url: str,
    client: httpx.AsyncClient | None = None,
) -> Ticker24h:
    """Consulta estatísticas de 24 horas, reutilizando o cliente."""

    data = await _fetch_json(
        f"{base_url.rstrip('/')}/api/v3/ticker/24hr",
        {"symbol": symbol},
        client,
    )

    try:
        return Ticker24h(
            symbol=data["symbol"],
            last_price=Decimal(data["lastPrice"]),
            price_change=Decimal(data["priceChange"]),
            price_change_percent=Decimal(data["priceChangePercent"]),
            high_price=Decimal(data["highPrice"]),
            low_price=Decimal(data["lowPrice"]),
            quote_volume=Decimal(data["quoteVolume"]),
        )
    except (KeyError, InvalidOperation, TypeError, ValueError) as error:
        raise BinanceAPIError(
            "Não foi possível interpretar os dados da Binance."
        ) from error
