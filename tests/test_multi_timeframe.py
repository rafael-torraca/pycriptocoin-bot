
import asyncio

from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pycriptocoin_bot.market.multi_timeframe as multi_timeframe

from pycriptocoin_bot.database.analysis_cache import (
    initialize_analysis_cache,
)

from pycriptocoin_bot.database.connection import (
    initialize_database,
)

from pycriptocoin_bot.database.models import MarketCandle


def create_settings(tmp_path):
    database_path = tmp_path / "analysis.db"

    initialize_database(database_path)
    initialize_analysis_cache(database_path)

    return SimpleNamespace(
        database_path=database_path,
        binance_base_url="https://data-api.binance.vision",

        technical_candle_limit=500,

        smart_rsi_period=14,

        technical_ema_short_period=9,
        technical_ema_medium_period=21,
        technical_ema_long_period=200,

        technical_macd_fast_period=12,
        technical_macd_slow_period=26,
        technical_macd_signal_period=9,
    )


def create_candles(quantity=300):
    candles = []

    for index in range(quantity):

        price = Decimal("100") + Decimal(index) / Decimal("10")

        candle = MarketCandle(
            open_time=index * 60000,
            close_time=(index + 1) * 60000 - 1,
            open_price=price,
            high_price=price,
            low_price=price,
            close_price=price,
            quote_volume=Decimal("1000"),
        )

        candles.append(candle)

    return candles


def test_timeframe_analysis_uses_cache(
    monkeypatch,
    tmp_path,
):
    settings = create_settings(tmp_path)

    fake_candles = create_candles()

    fake_api = AsyncMock(
        return_value=fake_candles
    )

    monkeypatch.setattr(
        multi_timeframe,
        "get_closed_candles",
        fake_api,
    )

    async def run_test():

        first_result = await multi_timeframe.get_timeframe_analysis(
            "BTCUSDT",
            "1m",
            settings,
        )

        second_result = await multi_timeframe.get_timeframe_analysis(
            "BTCUSDT",
            "1m",
            settings,
        )

        return first_result, second_result

    first_result, second_result = asyncio.run(
        run_test()
    )

    assert first_result["cached"] is False
    assert second_result["cached"] is True

    assert first_result["payload"]["ema_long"] is not None
    assert second_result["payload"] == first_result["payload"]

    # A Binance foi consultada somente uma vez.
    fake_api.assert_awaited_once()


def test_timeframe_cache_has_different_ttls():
    assert multi_timeframe.TIMEFRAMES["1m"]["cache_ttl"] == 30
    assert multi_timeframe.TIMEFRAMES["5m"]["cache_ttl"] == 60
    assert multi_timeframe.TIMEFRAMES["15m"]["cache_ttl"] == 120
    assert multi_timeframe.TIMEFRAMES["1h"]["cache_ttl"] == 300
    assert multi_timeframe.TIMEFRAMES["4h"]["cache_ttl"] == 600
    assert multi_timeframe.TIMEFRAMES["1d"]["cache_ttl"] == 1800


def test_market_confluence():

    analyses = {}

    for interval in [
        "1m",
        "5m",
        "15m",
        "1h",
        "4h",
        "1d",
    ]:

        analyses[interval] = {
            "payload": {
                "short_trend": "bullish",
                "long_trend": "bullish",
                "macd_trend": "bullish",
            }
        }

    result = multi_timeframe.determine_market_confluence(
        analyses
    )

    assert result["summary"] == "bullish"
    assert len(result["bullish"]) == 6
    assert len(result["bearish"]) == 0


def test_mixed_market_confluence():

    analyses = {}

    for interval in [
        "1m",
        "5m",
        "15m",
        "1h",
    ]:

        analyses[interval] = {
            "payload": {
                "short_trend": "bullish",
                "long_trend": "bullish",
                "macd_trend": "bullish",
            }
        }

    for interval in [
        "4h",
        "1d",
    ]:

        analyses[interval] = {
            "payload": {
                "short_trend": "bearish",
                "long_trend": "bearish",
                "macd_trend": "bearish",
            }
        }

    result = multi_timeframe.determine_market_confluence(
        analyses
    )

    assert result["summary"] == "mixed_bullish"
    assert len(result["bullish"]) == 4
    assert len(result["bearish"]) == 2
