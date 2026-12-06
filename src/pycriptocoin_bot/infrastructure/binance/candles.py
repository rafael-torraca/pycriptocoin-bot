import time
from decimal import Decimal, InvalidOperation

import httpx

from pycriptocoin_bot.features.analysis.models import MarketCandle
from pycriptocoin_bot.infrastructure.binance.http import request_json
from pycriptocoin_bot.infrastructure.binance.prices import BinanceAPIError


def _parse_candle_rows(
    data: list,
    closed_before_ms: int,
) -> list[MarketCandle]:
    """Converte as linhas de klines e descarta candles ainda abertos."""

    candles = []

    try:
        for item in data:
            if not isinstance(item, list) or len(item) < 8:
                continue

            open_time = int(item[0])
            close_time = int(item[6])

            if close_time >= closed_before_ms:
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

            values = (
                candle.open_price,
                candle.high_price,
                candle.low_price,
                candle.close_price,
                candle.quote_volume,
            )

            if not all(value.is_finite() for value in values):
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


async def get_closed_candles(
    symbol: str,
    base_url: str,
    interval: str = "1m",
    limit: int = 100,
    client: httpx.AsyncClient | None = None,
) -> list[MarketCandle]:
    """Consulta os candles fechados mais recentes."""

    if not 1 <= limit <= 1000:
        raise ValueError("O limite deve estar entre 1 e 1000.")

    url = f"{base_url.rstrip('/')}/api/v3/klines"

    try:
        data = await request_json(
            url,
            {
                "symbol": symbol,
                "interval": interval,
                "limit": limit,
            },
            client,
        )
    except httpx.HTTPStatusError as error:
        raise BinanceAPIError(
            f"A Binance respondeu com HTTP {error.response.status_code}."
        ) from error
    except httpx.RequestError as error:
        raise BinanceAPIError(
            "Não foi possível consultar os candles da Binance."
        ) from error

    if not isinstance(data, list):
        raise BinanceAPIError(
            "Formato inesperado na resposta de candles."
        )

    return _parse_candle_rows(
        data,
        closed_before_ms=int(time.time() * 1000),
    )


async def get_historical_candles(
    symbol: str,
    base_url: str,
    interval: str,
    start_time_ms: int,
    end_time_ms: int,
    limit: int = 1000,
    client: httpx.AsyncClient | None = None,
    now_ms: int | None = None,
) -> list[MarketCandle]:
    """
    Consulta candles históricos em páginas, do mais antigo ao mais recente.

    Os timestamps são milissegundos Unix UTC. O intervalo solicitado inclui
    os limites informados, mas candles que ainda não fecharam são descartados.
    """

    if not symbol.strip():
        raise ValueError("O símbolo não pode estar vazio.")

    if not interval.strip():
        raise ValueError("O timeframe não pode estar vazio.")

    if start_time_ms < 0 or end_time_ms < start_time_ms:
        raise ValueError("O intervalo de datas informado é inválido.")

    if not 1 <= limit <= 1000:
        raise ValueError("O limite por consulta deve estar entre 1 e 1000.")

    url = f"{base_url.rstrip('/')}/api/v3/klines"
    current_time_ms = (
        int(time.time() * 1000)
        if now_ms is None
        else now_ms
    )

    next_start_time_ms = start_time_ms
    candles_by_open_time: dict[int, MarketCandle] = {}

    while next_start_time_ms <= end_time_ms:
        try:
            data = await request_json(
                url,
                {
                    "symbol": symbol,
                    "interval": interval,
                    "startTime": next_start_time_ms,
                    "endTime": end_time_ms,
                    "limit": limit,
                },
                client,
            )
        except httpx.HTTPStatusError as error:
            raise BinanceAPIError(
                "A Binance respondeu com HTTP "
                f"{error.response.status_code} ao consultar o histórico."
            ) from error
        except httpx.RequestError as error:
            raise BinanceAPIError(
                "Não foi possível consultar o histórico de candles da Binance."
            ) from error

        if not isinstance(data, list):
            raise BinanceAPIError(
                "Formato inesperado na resposta do histórico de candles."
            )

        if not data:
            break

        try:
            last_open_time_ms = int(data[-1][0])
        except (IndexError, TypeError, ValueError) as error:
            raise BinanceAPIError(
                "A Binance retornou uma página de candles sem horário válido."
            ) from error

        if last_open_time_ms < next_start_time_ms:
            raise BinanceAPIError(
                "A paginação do histórico da Binance não avançou."
            )

        page_candles = _parse_candle_rows(
            data,
            closed_before_ms=current_time_ms,
        )

        for candle in page_candles:
            if (
                candle.open_time >= start_time_ms
                and candle.close_time <= end_time_ms
            ):
                candles_by_open_time[candle.open_time] = candle

        if len(data) < limit:
            break

        next_start_time_ms = last_open_time_ms + 1

    return [
        candles_by_open_time[open_time]
        for open_time in sorted(candles_by_open_time)
    ]
