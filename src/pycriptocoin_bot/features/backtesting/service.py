import asyncio
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Mapping, Sequence

import httpx

from pycriptocoin_bot.core.config import Settings
from pycriptocoin_bot.features.analysis.classification import (
    CLASSIFICATION_LABELS,
    classify_market,
)
from pycriptocoin_bot.features.analysis.models import MarketCandle
from pycriptocoin_bot.features.analysis.multi_timeframe import (
    build_analysis_payload,
)
from pycriptocoin_bot.features.backtesting.models import (
    BacktestObservation,
    BacktestResult,
)
from pycriptocoin_bot.infrastructure.binance.candles import (
    get_historical_candles,
)


HOUR_MILLISECONDS = 60 * 60 * 1000

HORIZON_HOURS = (1, 4, 24)
HORIZON_MILLISECONDS = {
    f"{hours}h": hours * HOUR_MILLISECONDS
    for hours in HORIZON_HOURS
}

ANALYSIS_INTERVALS = ("1d", "4h", "1h", "15m")
INTERVAL_MILLISECONDS = {
    "1d": 24 * HOUR_MILLISECONDS,
    "4h": 4 * HOUR_MILLISECONDS,
    "1h": HOUR_MILLISECONDS,
    "15m": 15 * 60 * 1000,
}

# Somente classificações direcionais inequívocas entram na taxa de acerto.
# Recuperação inicial, correção e lateralização continuam no retorno por classe.
DIRECTIONAL_CLASSIFICATIONS = {
    "strong_bullish": 1,
    "bullish": 1,
    "strong_bearish": -1,
    "bearish": -1,
}


class BacktestError(RuntimeError):
    """Indica que não foi possível executar o backtesting solicitado."""


@dataclass(frozen=True)
class _CandleSeries:
    candles: tuple[MarketCandle, ...]
    close_times: tuple[int, ...]


def _prepare_candle_series(
    candles_by_interval: Mapping[str, Sequence[MarketCandle]],
) -> dict[str, _CandleSeries]:
    """Prepara timestamps ordenados para consultas históricas eficientes."""

    prepared = {}

    for interval in ANALYSIS_INTERVALS:
        candles = tuple(candles_by_interval.get(interval) or ())
        close_times = tuple(candle.close_time for candle in candles)

        if any(
            current <= previous
            for previous, current in zip(close_times, close_times[1:])
        ):
            raise BacktestError(
                f"Os candles de {interval} não estão em ordem cronológica "
                "ou possuem horários de fechamento duplicados."
            )

        prepared[interval] = _CandleSeries(
            candles=candles,
            close_times=close_times,
        )

    return prepared


def build_historical_analyses(
    evaluated_at_ms: int,
    series_by_interval: Mapping[str, _CandleSeries],
    settings: Settings,
    payload_cache: dict[str, tuple[int, dict[str, Any]]] | None = None,
) -> dict[str, dict[str, Any]]:
    """
    Calcula os indicadores usando somente candles fechados até o instante.

    O cache local evita recalcular timeframes cujo último candle fechado
    ainda não mudou. Ele existe apenas durante a execução do backtesting.
    """

    cache = payload_cache if payload_cache is not None else {}
    analyses = {}

    for interval in ANALYSIS_INTERVALS:
        series = series_by_interval[interval]
        end_index = bisect_right(
            series.close_times,
            evaluated_at_ms,
        )

        if end_index == 0:
            continue

        window_start = max(
            0,
            end_index - settings.technical_candle_limit,
        )
        candle_window = series.candles[window_start:end_index]

        if not candle_window:
            continue

        latest_close_time = candle_window[-1].close_time
        cached = cache.get(interval)

        if cached is not None and cached[0] == latest_close_time:
            payload = cached[1]
        else:
            payload = build_analysis_payload(
                candles=list(candle_window),
                settings=settings,
            )
            cache[interval] = (latest_close_time, payload)

        analyses[interval] = {
            "payload": payload,
        }

    return analyses


def _forward_return_percent(
    signal_price: Decimal,
    future_price: Decimal,
) -> Decimal:
    return (
        (future_price - signal_price)
        / signal_price
    ) * Decimal("100")


def simulate_backtest(
    symbol: str,
    start_time_ms: int,
    end_time_ms: int,
    candles_by_interval: Mapping[str, Sequence[MarketCandle]],
    settings: Settings,
) -> BacktestResult:
    """
    Reproduz a classificação a cada fechamento de candle de 1 hora.

    Cada avaliação utiliza apenas candles cujo fechamento ocorreu até
    o instante avaliado. Os retornos futuros são medidos separadamente.
    """

    normalized_symbol = symbol.strip().upper()

    if not normalized_symbol or not normalized_symbol.isalnum():
        raise ValueError("Informe um símbolo Spot válido.")

    if start_time_ms < 0 or end_time_ms < start_time_ms:
        raise ValueError("O intervalo de datas informado é inválido.")

    prepared = _prepare_candle_series(candles_by_interval)
    hourly_series = prepared["1h"]

    if not hourly_series.candles:
        raise BacktestError(
            "A Binance não retornou candles de 1 hora para o período."
        )

    hourly_candles = hourly_series.candles
    payload_cache: dict[str, tuple[int, dict[str, Any]]] = {}

    observations = []
    evaluation_count = 0
    insufficient_data_count = 0

    for signal_candle in hourly_candles:
        evaluated_at_ms = signal_candle.close_time

        if not start_time_ms <= evaluated_at_ms <= end_time_ms:
            continue

        evaluation_count += 1

        analyses = build_historical_analyses(
            evaluated_at_ms=evaluated_at_ms,
            series_by_interval=prepared,
            settings=settings,
            payload_cache=payload_cache,
        )

        classification = classify_market(analyses)

        if not classification.available or classification.score is None:
            insufficient_data_count += 1
            continue

        if signal_candle.close_price <= 0:
            insufficient_data_count += 1
            continue

        forward_returns = {}

        for horizon, horizon_milliseconds in HORIZON_MILLISECONDS.items():
            target_close_time = evaluated_at_ms + horizon_milliseconds
            future_index = bisect_left(
                hourly_series.close_times,
                target_close_time,
            )

            future_return = None

            if (
                future_index < len(hourly_candles)
                and hourly_series.close_times[future_index] == target_close_time
            ):
                future_price = hourly_candles[future_index].close_price

                if future_price > 0:
                    future_return = _forward_return_percent(
                        signal_candle.close_price,
                        future_price,
                    )

            forward_returns[horizon] = future_return

        observations.append(
            BacktestObservation(
                evaluated_at_ms=evaluated_at_ms,
                close_price=signal_candle.close_price,
                classification_code=classification.code,
                classification_score=classification.score,
                forward_returns_percent=forward_returns,
            )
        )

    return BacktestResult(
        symbol=normalized_symbol,
        start_time_ms=start_time_ms,
        end_time_ms=end_time_ms,
        evaluation_count=evaluation_count,
        insufficient_data_count=insufficient_data_count,
        observations=tuple(observations),
    )


async def run_backtest(
    symbol: str,
    start_time_ms: int,
    end_time_ms: int,
    settings: Settings,
    client: httpx.AsyncClient,
) -> BacktestResult:
    """Baixa o histórico necessário e executa a simulação."""

    if start_time_ms < 0 or end_time_ms < start_time_ms:
        raise ValueError("O intervalo de datas informado é inválido.")

    symbol = symbol.strip().upper()
    if not symbol or not symbol.isalnum():
        raise ValueError("Informe um símbolo Spot válido.")

    semaphore = asyncio.Semaphore(2)

    async def fetch_interval(interval: str) -> tuple[str, list[MarketCandle]]:
        async with semaphore:
            interval_start = (
                start_time_ms
                - settings.technical_candle_limit
                * INTERVAL_MILLISECONDS[interval]
            )
            interval_end = end_time_ms

            # A série horária também fornece os preços futuros dos horizontes.
            if interval == "1h":
                interval_end += HORIZON_MILLISECONDS["24h"]

            candles = await get_historical_candles(
                symbol=symbol,
                base_url=settings.binance_base_url,
                interval=interval,
                start_time_ms=interval_start,
                end_time_ms=interval_end,
                limit=1000,
                client=client,
            )

            return interval, candles

    fetched = await asyncio.gather(
        *(fetch_interval(interval) for interval in ANALYSIS_INTERVALS)
    )
    candles_by_interval = dict(fetched)

    return simulate_backtest(
        symbol=symbol,
        start_time_ms=start_time_ms,
        end_time_ms=end_time_ms,
        candles_by_interval=candles_by_interval,
        settings=settings,
    )


def _mean(values: Sequence[Decimal]) -> Decimal | None:
    if not values:
        return None

    return sum(values, Decimal("0")) / Decimal(len(values))


def _median(values: Sequence[Decimal]) -> Decimal | None:
    if not values:
        return None

    ordered = sorted(values)
    middle = len(ordered) // 2

    if len(ordered) % 2:
        return ordered[middle]

    return (
        ordered[middle - 1] + ordered[middle]
    ) / Decimal("2")


def _build_horizon_metrics(
    observations: Sequence[BacktestObservation],
    horizon: str,
) -> dict[str, int | Decimal | None]:
    available_returns = [
        observation.forward_returns_percent[horizon]
        for observation in observations
        if observation.forward_returns_percent[horizon] is not None
    ]

    returns = [
        value
        for value in available_returns
        if value is not None
    ]

    positive_count = sum(value > 0 for value in returns)
    negative_count = sum(value < 0 for value in returns)

    directional_observations = [
        observation
        for observation in observations
        if (
            observation.classification_code in DIRECTIONAL_CLASSIFICATIONS
            and observation.forward_returns_percent[horizon] is not None
        )
    ]

    directional_hits = 0

    for observation in directional_observations:
        future_return = observation.forward_returns_percent[horizon]
        expected_direction = DIRECTIONAL_CLASSIFICATIONS[
            observation.classification_code
        ]

        if future_return is not None and expected_direction * future_return > 0:
            directional_hits += 1

    directional_count = len(directional_observations)

    return {
        "samples": len(returns),
        "mean_return_percent": _mean(returns),
        "median_return_percent": _median(returns),
        "positive_return_percent": (
            Decimal(positive_count) / Decimal(len(returns)) * Decimal("100")
            if returns
            else None
        ),
        "negative_return_percent": (
            Decimal(negative_count) / Decimal(len(returns)) * Decimal("100")
            if returns
            else None
        ),
        "directional_samples": directional_count,
        "directional_hits": directional_hits,
        "directional_accuracy_percent": (
            Decimal(directional_hits)
            / Decimal(directional_count)
            * Decimal("100")
            if directional_count
            else None
        ),
    }


def summarize_backtest(
    result: BacktestResult,
) -> dict[str, Any]:
    """Gera métricas gerais e separadas por classificação e horizonte."""

    classification_counts = Counter(
        observation.classification_code
        for observation in result.observations
    )

    known_classifications = tuple(
        code
        for code in CLASSIFICATION_LABELS
        if code != "insufficient_data"
    )

    overall_by_horizon = {
        horizon: _build_horizon_metrics(
            result.observations,
            horizon,
        )
        for horizon in HORIZON_MILLISECONDS
    }

    by_classification = {}

    for code in known_classifications:
        matching = [
            observation
            for observation in result.observations
            if observation.classification_code == code
        ]

        by_classification[code] = {
            "samples": classification_counts.get(code, 0),
            "by_horizon": {
                horizon: _build_horizon_metrics(matching, horizon)
                for horizon in HORIZON_MILLISECONDS
            },
        }

    return {
        "symbol": result.symbol,
        "start_time_ms": result.start_time_ms,
        "end_time_ms": result.end_time_ms,
        "evaluation_count": result.evaluation_count,
        "valid_classifications": len(result.observations),
        "insufficient_data_count": result.insufficient_data_count,
        "classification_counts": {
            code: classification_counts.get(code, 0)
            for code in known_classifications
        },
        "overall_by_horizon": overall_by_horizon,
        "by_classification": by_classification,
    }
