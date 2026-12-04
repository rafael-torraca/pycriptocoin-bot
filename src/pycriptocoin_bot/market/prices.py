
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

import httpx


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

    normalized_name = asset_name.strip().lower()

    return SUPPORTED_ASSETS.get(normalized_name)


def format_number(value: Decimal) -> str:
    """Formata números no padrão brasileiro."""

    formatted = f"{value:,.2f}"

    return (
        formatted
        .replace(",", "X")
        .replace(".", ",")
        .replace("X", ".")
    )


async def get_current_price(
    symbol: str,
    base_url: str,
) -> Decimal:
    """Consulta somente o preço atual de um ativo."""

    url = f"{base_url.rstrip('/')}/api/v3/ticker/price"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                url,
                params={"symbol": symbol},
            )

            response.raise_for_status()
            data = response.json()

    except httpx.HTTPStatusError as error:
        raise BinanceAPIError(
            f"A Binance respondeu com HTTP "
            f"{error.response.status_code}."
        ) from error

    except httpx.RequestError as error:
        raise BinanceAPIError(
            "Não foi possível conectar à Binance."
        ) from error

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
) -> Ticker24h:
    """Consulta as estatísticas de 24 horas de um par."""

    url = f"{base_url.rstrip('/')}/api/v3/ticker/24hr"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                url,
                params={"symbol": symbol},
            )

            response.raise_for_status()
            data = response.json()

    except httpx.HTTPStatusError as error:
        raise BinanceAPIError(
            f"A Binance respondeu com HTTP "
            f"{error.response.status_code}."
        ) from error

    except httpx.RequestError as error:
        raise BinanceAPIError(
            "Não foi possível conectar à Binance."
        ) from error

    except ValueError as error:
        raise BinanceAPIError(
            "A Binance retornou uma resposta inválida."
        ) from error

    try:
        return Ticker24h(
            symbol=data["symbol"],
            last_price=Decimal(data["lastPrice"]),
            price_change=Decimal(data["priceChange"]),
            price_change_percent=Decimal(
                data["priceChangePercent"]
            ),
            high_price=Decimal(data["highPrice"]),
            low_price=Decimal(data["lowPrice"]),
            quote_volume=Decimal(data["quoteVolume"]),
        )

    except (KeyError, InvalidOperation, TypeError) as error:
        raise BinanceAPIError(
            "Não foi possível interpretar os dados da Binance."
        ) from error
