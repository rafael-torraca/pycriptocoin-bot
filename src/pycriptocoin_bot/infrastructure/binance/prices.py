from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

import httpx

from pycriptocoin_bot.infrastructure.binance.http import request_json


ASSET_NAMES_BY_CODE = {
    "BTC": "Bitcoin",
    "ETH": "Ethereum",
    "SOL": "Solana",
    "BNB": "BNB",
    "ADA": "Cardano",
    "XRP": "XRP",
    "DOGE": "Dogecoin",
}


def get_asset_name(base_asset: str) -> str:
    """Retorna o nome conhecido ou o ticker do ativo-base."""

    normalized = base_asset.strip().upper()
    return ASSET_NAMES_BY_CODE.get(normalized, normalized)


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


def format_number(value: Decimal) -> str:
    """
    Formata números no padrão brasileiro sem ocultar preços muito pequenos.

    Valores a partir de 1 usam duas casas decimais. Abaixo de 1, a
    precisão aumenta para manter aproximadamente quatro algarismos
    significativos, com limite máximo de 16 casas decimais.
    """

    try:
        number = (
            value
            if isinstance(value, Decimal)
            else Decimal(str(value))
        )
    except (InvalidOperation, ValueError, TypeError):
        return "Indisponível"

    if not number.is_finite():
        return "Indisponível"

    absolute = abs(number)

    if absolute >= 1 or absolute == 0:
        decimal_places = 2
    else:
        decimal_places = min(16, max(2, 3 - absolute.adjusted()))

    formatted = f"{number:,.{decimal_places}f}"
    integer_part, decimal_part = formatted.rsplit(".", 1)
    decimal_part = decimal_part.rstrip("0").ljust(2, "0")

    return (
        f"{integer_part.replace(',', '.')},"
        f"{decimal_part}"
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
        ticker = Ticker24h(
            symbol=data["symbol"],
            last_price=Decimal(data["lastPrice"]),
            price_change=Decimal(data["priceChange"]),
            price_change_percent=Decimal(data["priceChangePercent"]),
            high_price=Decimal(data["highPrice"]),
            low_price=Decimal(data["lowPrice"]),
            quote_volume=Decimal(data["quoteVolume"]),
        )

        values = (
            ticker.last_price,
            ticker.price_change,
            ticker.price_change_percent,
            ticker.high_price,
            ticker.low_price,
            ticker.quote_volume,
        )
        if not all(value.is_finite() for value in values):
            raise InvalidOperation

        if (
            ticker.last_price <= 0
            or ticker.high_price <= 0
            or ticker.low_price <= 0
            or ticker.quote_volume < 0
        ):
            raise InvalidOperation

        return ticker
    except (KeyError, InvalidOperation, TypeError, ValueError) as error:
        raise BinanceAPIError(
            "Não foi possível interpretar os dados da Binance."
        ) from error
