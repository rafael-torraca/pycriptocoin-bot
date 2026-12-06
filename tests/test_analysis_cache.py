
from pycriptocoin_bot.infrastructure.persistence.analysis_cache import (
    clear_expired_analysis_cache,
    get_cached_analysis,
    initialize_analysis_cache,
    save_cached_analysis,
)

from pycriptocoin_bot.infrastructure.persistence.connection import (
    initialize_database,
)


def create_database(tmp_path):
    database_path = tmp_path / "analysis.db"

    initialize_database(database_path)
    initialize_analysis_cache(database_path)

    return database_path


def test_save_and_retrieve_cache(tmp_path):
    database_path = create_database(tmp_path)

    payload = {
        "rsi": "65.5",
        "ema_short": "50000",
        "macd_trend": "bullish",
    }

    save_cached_analysis(
        database_path,
        "BTCUSDT",
        "1m",
        payload,
        cached_at=1000.0,
    )

    result = get_cached_analysis(
        database_path,
        "BTCUSDT",
        "1m",
        ttl_seconds=30,
        now=1010.0,
    )

    assert result is not None
    assert result["payload"] == payload
    assert result["cached"] is True
    assert result["age_seconds"] == 10.0


def test_expired_cache_is_not_retrieved(tmp_path):
    database_path = create_database(tmp_path)

    save_cached_analysis(
        database_path,
        "BTCUSDT",
        "1m",
        {"rsi": "50"},
        cached_at=1000.0,
    )

    result = get_cached_analysis(
        database_path,
        "BTCUSDT",
        "1m",
        ttl_seconds=30,
        now=1030.0,
    )

    assert result is None


def test_cache_is_independent_by_timeframe(tmp_path):
    database_path = create_database(tmp_path)

    save_cached_analysis(
        database_path,
        "BTCUSDT",
        "1m",
        {"value": "one"},
        cached_at=1000.0,
    )

    save_cached_analysis(
        database_path,
        "BTCUSDT",
        "1h",
        {"value": "hour"},
        cached_at=1000.0,
    )

    result_1m = get_cached_analysis(
        database_path,
        "BTCUSDT",
        "1m",
        ttl_seconds=100,
        now=1010.0,
    )

    result_1h = get_cached_analysis(
        database_path,
        "BTCUSDT",
        "1h",
        ttl_seconds=100,
        now=1010.0,
    )

    assert result_1m["payload"]["value"] == "one"
    assert result_1h["payload"]["value"] == "hour"


def test_clear_expired_cache(tmp_path):
    database_path = create_database(tmp_path)

    save_cached_analysis(
        database_path,
        "BTCUSDT",
        "1m",
        {"rsi": "50"},
        cached_at=1000.0,
    )

    save_cached_analysis(
        database_path,
        "ETHUSDT",
        "1m",
        {"rsi": "60"},
        cached_at=2000.0,
    )

    removed = clear_expired_analysis_cache(
        database_path,
        older_than=1500.0,
    )

    assert removed == 1

    expired = get_cached_analysis(
        database_path,
        "BTCUSDT",
        "1m",
        ttl_seconds=1000,
        now=2100.0,
    )

    recent = get_cached_analysis(
        database_path,
        "ETHUSDT",
        "1m",
        ttl_seconds=1000,
        now=2100.0,
    )

    assert expired is None
    assert recent is not None
