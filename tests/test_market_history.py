
import time
from decimal import Decimal

from pycriptocoin_bot.database.connection import (
    get_recent_market_candles,
    get_smart_signal_last_sent,
    initialize_database,
    save_market_candles,
    save_smart_signal_notification,
)

from pycriptocoin_bot.database.models import MarketCandle


def make_candle(index, close):
    price = Decimal(str(close))

    current_minute = (
        int(time.time() * 1000) // 60000
    ) * 60000

    open_time = current_minute - 600000 + index * 60000

    return MarketCandle(
        open_time=open_time,
        close_time=open_time + 59999,
        open_price=price,
        high_price=price,
        low_price=price,
        close_price=price,
        quote_volume=Decimal("1000"),
    )


def test_save_and_get_market_candles(tmp_path):
    database_path = tmp_path / "market.db"

    initialize_database(database_path)

    candles = [
        make_candle(1, "100"),
        make_candle(2, "101"),
        make_candle(3, "102"),
    ]

    save_market_candles(
        database_path,
        "BTCUSDT",
        candles,
    )

    result = get_recent_market_candles(
        database_path,
        "BTCUSDT",
    )

    assert len(result) == 3
    assert result[0].close_price == Decimal("100")
    assert result[1].close_price == Decimal("101")
    assert result[2].close_price == Decimal("102")


def test_market_candles_are_updated_without_duplicates(tmp_path):
    database_path = tmp_path / "market.db"

    initialize_database(database_path)

    first_candle = make_candle(1, "100")

    updated_candle = MarketCandle(
        open_time=first_candle.open_time,
        close_time=first_candle.close_time,
        open_price=Decimal("100"),
        high_price=Decimal("105"),
        low_price=Decimal("99"),
        close_price=Decimal("104"),
        quote_volume=Decimal("2000"),
    )

    save_market_candles(
        database_path,
        "BTCUSDT",
        [first_candle],
    )

    save_market_candles(
        database_path,
        "BTCUSDT",
        [updated_candle],
    )

    result = get_recent_market_candles(
        database_path,
        "BTCUSDT",
    )

    assert len(result) == 1
    assert result[0].close_price == Decimal("104")
    assert result[0].quote_volume == Decimal("2000")


def test_smart_signal_cooldown_storage(tmp_path):
    database_path = tmp_path / "market.db"

    initialize_database(database_path)

    assert get_smart_signal_last_sent(
        database_path,
        123,
        123,
        "BTCUSDT",
        "bullish",
    ) is None

    save_smart_signal_notification(
        database_path,
        user_id=123,
        chat_id=123,
        symbol="BTCUSDT",
        direction="bullish",
        sent_at=1000.0,
    )

    result = get_smart_signal_last_sent(
        database_path,
        123,
        123,
        "BTCUSDT",
        "bullish",
    )

    assert result == 1000.0
