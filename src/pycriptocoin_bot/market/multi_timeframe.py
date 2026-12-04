
import asyncio
import logging
import time

from decimal import Decimal
from typing import Any

from pycriptocoin_bot.core.config import Settings

from pycriptocoin_bot.database.analysis_cache import (
    get_cached_analysis,
    save_cached_analysis,
)

from pycriptocoin_bot.market.candles import get_closed_candles

from pycriptocoin_bot.market.indicators import (
    analyze_candles,
    analyze_trend,
)


logger = logging.getLogger(__name__)


TIMEFRAMES = {
    "1m": {
        "label": "1 minuto",
        "cache_ttl": 30,
    },
    "5m": {
        "label": "5 minutos",
        "cache_ttl": 60,
    },
    "15m": {
        "label": "15 minutos",
        "cache_ttl": 120,
    },
    "1h": {
        "label": "1 hora",
        "cache_ttl": 300,
    },
    "4h": {
        "label": "4 horas",
        "cache_ttl": 600,
    },
    "1d": {
        "label": "1 dia",
        "cache_ttl": 1800,
    },
}


def decimal_to_string(
    value: Decimal | None,
) -> str | None:
    """Converte Decimal para texto compatível com JSON."""

    if value is None:
        return None

    return str(value)


def build_analysis_payload(
    candles,
    settings: Settings,
) -> dict[str, Any]:
    """Calcula os indicadores e prepara os dados para cache."""

    if not candles:
        raise ValueError(
            "Não existem candles disponíveis para análise."
        )

    market = analyze_candles(
        candles,
        rsi_period=settings.smart_rsi_period,
    )

    trend = analyze_trend(
        candles,
        ema_short_period=settings.technical_ema_short_period,
        ema_medium_period=settings.technical_ema_medium_period,
        ema_long_period=settings.technical_ema_long_period,
        macd_fast_period=settings.technical_macd_fast_period,
        macd_slow_period=settings.technical_macd_slow_period,
        macd_signal_period=settings.technical_macd_signal_period,
    )

    last_candle = candles[-1]

    return {
        "candle_count": len(candles),

        "close_time": last_candle.close_time,

        "close_price": str(last_candle.close_price),

        # RSI, volume e variação.
        "rsi": decimal_to_string(market.rsi),
        "volume_ratio": decimal_to_string(market.volume_ratio),
        "change_5_candles": decimal_to_string(
            market.change_5m_percent
        ),

        # Médias exponenciais.
        "ema_short": decimal_to_string(trend.ema_short),
        "ema_medium": decimal_to_string(trend.ema_medium),
        "ema_long": decimal_to_string(trend.ema_long),

        # Tendências.
        "short_trend": trend.short_trend,
        "long_trend": trend.long_trend,

        # MACD.
        "macd_line": decimal_to_string(trend.macd_line),
        "macd_signal": decimal_to_string(trend.macd_signal),
        "macd_histogram": decimal_to_string(
            trend.macd_histogram
        ),

        # Momentum: compara MACD com a linha de sinal.
        "macd_momentum": trend.macd_momentum,

        # Posição: compara MACD com a linha zero.
        "macd_position": trend.macd_position,

        # Cruzamento EMA.
        "ema_cross": trend.ema_cross,
    }


async def get_timeframe_analysis(
    symbol: str,
    interval: str,
    settings: Settings,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """
    Consulta, calcula ou recupera a análise de um timeframe.

    force_refresh=True ignora o cache e consulta a Binance.
    Essa opção é utilizada pelo monitor de alertas técnicos.
    """

    if interval not in TIMEFRAMES:
        raise ValueError(
            f"Timeframe não suportado: {interval}"
        )

    timeframe_config = TIMEFRAMES[interval]

    now = time.time()

    cached = None

    if not force_refresh:

        cached = get_cached_analysis(
            db_path=settings.database_path,
            symbol=symbol,
            interval=interval,
            ttl_seconds=timeframe_config["cache_ttl"],
            now=now,
        )

    # Retorna o resultado armazenado se ainda estiver válido.
    if cached is not None:

        logger.info(
            "Análise de %s em %s recuperada do cache.",
            symbol,
            interval,
        )

        return {
            "symbol": symbol,
            "interval": interval,
            "label": timeframe_config["label"],
            "payload": cached["payload"],
            "cached": True,
            "cache_age_seconds": cached["age_seconds"],
        }

    if force_refresh:
        logger.info(
            "Atualização forçada da Binance: %s em %s.",
            symbol,
            interval,
        )
    else:
        logger.info(
            "Consultando Binance: %s em %s.",
            symbol,
            interval,
        )

    # Busca os candles na Binance.
    candles = await get_closed_candles(
        symbol=symbol,
        base_url=settings.binance_base_url,
        interval=interval,
        limit=settings.technical_candle_limit,
    )

    if not candles:
        raise RuntimeError(
            f"Nenhum candle fechado disponível para {symbol} "
            f"no período {interval}."
        )

    payload = build_analysis_payload(
        candles=candles,
        settings=settings,
    )

    # Mesmo uma atualização forçada renova o cache.
    save_cached_analysis(
        db_path=settings.database_path,
        symbol=symbol,
        interval=interval,
        payload=payload,
        cached_at=now,
    )

    logger.info(
        "Análise de %s em %s armazenada no cache.",
        symbol,
        interval,
    )

    return {
        "symbol": symbol,
        "interval": interval,
        "label": timeframe_config["label"],
        "payload": payload,
        "cached": False,
        "cache_age_seconds": 0,
    }


async def get_multi_timeframe_analysis(
    symbol: str,
    settings: Settings,
) -> dict[str, dict[str, Any]]:
    """
    Executa a análise dos seis períodos simultaneamente.

    Cada timeframe utiliza seu próprio cache.
    """

    semaphore = asyncio.Semaphore(3)

    async def fetch_one(
        interval: str,
    ) -> dict[str, Any] | Exception:

        async with semaphore:

            try:
                return await get_timeframe_analysis(
                    symbol=symbol,
                    interval=interval,
                    settings=settings,
                )

            except Exception as error:

                logger.exception(
                    "Falha na análise de %s em %s.",
                    symbol,
                    interval,
                )

                return error

    tasks = {
        interval: fetch_one(interval)
        for interval in TIMEFRAMES
    }

    results = await asyncio.gather(
        *tasks.values()
    )

    return dict(
        zip(
            tasks.keys(),
            results,
        )
    )


def determine_market_confluence(
    analyses: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """
    Identifica alinhamento entre os indicadores
    dos diferentes timeframes.

    Confluência completa:
        Todos os timeframes disponíveis apontam
        para a mesma direção, sem períodos indisponíveis.

    Predominância:
        Pelo menos quatro timeframes apontam
        para uma direção, mas existem divergências
        ou períodos sem dados suficientes.
    """

    bullish_timeframes = []
    bearish_timeframes = []
    unavailable_timeframes = []

    for interval, result in analyses.items():

        if isinstance(result, Exception):
            unavailable_timeframes.append(interval)
            continue

        payload = result["payload"]

        short_trend = payload["short_trend"]
        long_trend = payload["long_trend"]

        # Compatibilidade com registros antigos do cache.
        macd_momentum = payload.get(
            "macd_momentum",
            payload.get("macd_trend"),
        )

        if (
            short_trend is None
            or long_trend is None
            or macd_momentum is None
        ):
            unavailable_timeframes.append(interval)
            continue

        directions = (
            short_trend,
            long_trend,
            macd_momentum,
        )

        if all(direction == "bullish" for direction in directions):
            bullish_timeframes.append(interval)

        elif all(direction == "bearish" for direction in directions):
            bearish_timeframes.append(interval)

    total = len(analyses)

    # Primeiro identificamos confluência completa.
    if total > 0 and len(bullish_timeframes) == total:
        summary = "bullish"

    elif total > 0 and len(bearish_timeframes) == total:
        summary = "bearish"

    # Depois identificamos predominância com divergências.
    elif len(bullish_timeframes) >= 4:
        summary = "mixed_bullish"

    elif len(bearish_timeframes) >= 4:
        summary = "mixed_bearish"

    elif len(bullish_timeframes) > len(bearish_timeframes):
        summary = "mixed_bullish"

    elif len(bearish_timeframes) > len(bullish_timeframes):
        summary = "mixed_bearish"

    else:
        summary = "mixed"

    return {
        "summary": summary,
        "bullish": bullish_timeframes,
        "bearish": bearish_timeframes,
        "unavailable": unavailable_timeframes,
        "total": total,
    }
