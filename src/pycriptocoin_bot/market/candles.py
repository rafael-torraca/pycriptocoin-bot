
import time
from decimal import Decimal, InvalidOperation

import httpx

from pycriptocoin_bot.database.models import MarketCandle
from pycriptocoin_bot.market.prices import BinanceAPIError


async def get_closed_candles(
    symbol: str,
    base_url: str,
    interval: str = "1m",
    limit: int = 100,
) -> list[MarketCandle]:
    """
    Consulta candles da Binance e retorna somente
    os candles que já foram encerrados.
    """

    if not 1 <= limit <= 1000:
        raise ValueError("O limite deve estar entre 1 e 1000.")

    url = f"{base_url.rstrip('/')}/api/v3/klines"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:

            response = await client.get(
                url,
                params={
                    "symbol": symbol,
                    "interval": interval,
                    "limit": limit,
                },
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
            "Não foi possível consultar os candles da Binance."
        ) from error

    except ValueError as error:
        raise BinanceAPIError(
            "A Binance retornou uma resposta inválida."
        ) from error

    if not isinstance(data, list):
        raise BinanceAPIError(
            "Formato inesperado na resposta de candles."
        )

    current_time_ms = int(time.time() * 1000)

    candles = []

    try:
        for item in data:

            if not isinstance(item, list) or len(item) < 8:
                continue

            open_time = int(item[0])
            close_time = int(item[6])

            # Ignora o candle que ainda está em formação.
            if close_time >= current_time_ms:
                continue

            candle = MarketCandle(
                open_time=open_time,
                close_time=close_time,
                open_price=Decimal(item[1]),
                high_price=Decimal(item[2]),
                low_price=Decimal(item[3]),
                close_price=Decimal(item[4]),
                quote_volume=Decimal(item[7]),
            )

            prices = (
                candle.open_price,
                candle.high_price,
                candle.low_price,
                candle.close_price,
                candle.quote_volume,
            )

            if not all(value.is_finite() for value in prices):
                continue

            if (
                candle.close_price <= 0
                or candle.high_price <= 0
                or candle.low_price <= 0
                or candle.quote_volume < 0
            ):
                continue

            candles.append(candle)

    except (InvalidOperation, ValueError, TypeError, IndexError) as error:
        raise BinanceAPIError(
            "Não foi possível interpretar os candles recebidos."
        ) from error

    return candles
