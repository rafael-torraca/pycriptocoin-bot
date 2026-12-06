import asyncio
from unittest.mock import AsyncMock

import pytest

from pycriptocoin_bot.infrastructure.binance.candles import (
    get_historical_candles,
)
from pycriptocoin_bot.infrastructure.binance.prices import BinanceAPIError


def make_kline(
    open_time: int,
    close_time: int,
    close_price: str = "100",
) -> list:
    return [
        open_time,
        close_price,
        close_price,
        close_price,
        close_price,
        "10",
        close_time,
        "1000",
        10,
        "5",
        "500",
        "0",
    ]


def test_historical_candles_are_fetched_in_pages(monkeypatch):
    first_page = [
        make_kline(1000, 1999),
        make_kline(2000, 2999),
    ]
    second_page = [
        make_kline(3000, 3999),
    ]
    calls = []

    async def fake_request_json(url, params, client):
        calls.append(dict(params))
        return first_page if len(calls) == 1 else second_page

    monkeypatch.setattr(
        "pycriptocoin_bot.infrastructure.binance.candles.request_json",
        fake_request_json,
    )

    candles = asyncio.run(
        get_historical_candles(
            symbol="BTCUSDT",
            base_url="https://data-api.binance.vision",
            interval="1h",
            start_time_ms=1000,
            end_time_ms=4000,
            limit=2,
            now_ms=10_000,
        )
    )

    assert [candle.open_time for candle in candles] == [1000, 2000, 3000]
    assert calls[0]["startTime"] == 1000
    assert calls[0]["endTime"] == 4000
    assert calls[1]["startTime"] == 2001


def test_historical_candles_exclude_a_candle_that_has_not_closed(
    monkeypatch,
):
    request = AsyncMock(
        return_value=[
            make_kline(1000, 1999),
            make_kline(2000, 10_000),
        ]
    )
    monkeypatch.setattr(
        "pycriptocoin_bot.infrastructure.binance.candles.request_json",
        request,
    )

    candles = asyncio.run(
        get_historical_candles(
            symbol="BTCUSDT",
            base_url="https://data-api.binance.vision",
            interval="1h",
            start_time_ms=1000,
            end_time_ms=20_000,
            limit=10,
            now_ms=10_000,
        )
    )

    assert [candle.open_time for candle in candles] == [1000]


def test_historical_candles_reject_invalid_ranges_and_limits():
    with pytest.raises(ValueError, match="intervalo de datas"):
        asyncio.run(
            get_historical_candles(
                symbol="BTCUSDT",
                base_url="https://data-api.binance.vision",
                interval="1h",
                start_time_ms=2000,
                end_time_ms=1000,
            )
        )

    with pytest.raises(ValueError, match="entre 1 e 1000"):
        asyncio.run(
            get_historical_candles(
                symbol="BTCUSDT",
                base_url="https://data-api.binance.vision",
                interval="1h",
                start_time_ms=1000,
                end_time_ms=2000,
                limit=1001,
            )
        )


def test_historical_pagination_rejects_a_page_that_does_not_advance(
    monkeypatch,
):
    repeated_page = [make_kline(1000, 1999)]
    request = AsyncMock(side_effect=[repeated_page, repeated_page])
    monkeypatch.setattr(
        "pycriptocoin_bot.infrastructure.binance.candles.request_json",
        request,
    )

    with pytest.raises(BinanceAPIError, match="não avançou"):
        asyncio.run(
            get_historical_candles(
                symbol="BTCUSDT",
                base_url="https://data-api.binance.vision",
                interval="1h",
                start_time_ms=1000,
                end_time_ms=5000,
                limit=1,
                now_ms=10_000,
            )
        )
