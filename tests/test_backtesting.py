from decimal import Decimal

import pytest

from pycriptocoin_bot.features.analysis.classification import (
    CLASSIFICATION_LABELS,
)
from pycriptocoin_bot.features.analysis.models import MarketCandle, MarketClassification
from pycriptocoin_bot.features.backtesting.models import (
    BacktestObservation,
    BacktestResult,
)
from pycriptocoin_bot.features.backtesting import service


HOUR_MS = 60 * 60 * 1000


def make_candle(
    open_time: int,
    close_time: int,
    price: str = "100",
) -> MarketCandle:
    value = Decimal(price)
    return MarketCandle(
        open_time=open_time,
        close_time=close_time,
        open_price=value,
        high_price=value,
        low_price=value,
        close_price=value,
        quote_volume=Decimal("1000"),
    )


def make_hourly_candles(
    start_time_ms: int,
    count: int,
) -> list[MarketCandle]:
    return [
        make_candle(
            open_time=start_time_ms + index * HOUR_MS,
            close_time=start_time_ms + (index + 1) * HOUR_MS - 1,
            price=str(100 + index),
        )
        for index in range(count)
    ]


def make_settings(candle_limit: int = 2):
    from types import SimpleNamespace

    return SimpleNamespace(
        technical_candle_limit=candle_limit,
    )


def test_historical_analyses_use_only_closed_candles_and_respect_limit(
    monkeypatch,
):
    evaluated_at = 2000
    closes = [1000, 2000, 3000, 4000]
    candles = [
        make_candle(
            open_time=close_time - 100,
            close_time=close_time,
            price=str(index + 1),
        )
        for index, close_time in enumerate(closes)
    ]
    candles_by_interval = {
        interval: candles
        for interval in service.ANALYSIS_INTERVALS
    }
    prepared = service._prepare_candle_series(candles_by_interval)
    captured_windows = []

    def fake_build_analysis_payload(candles, settings):
        captured_windows.append(candles)
        return {"close_time": candles[-1].close_time}

    monkeypatch.setattr(
        service,
        "build_analysis_payload",
        fake_build_analysis_payload,
    )

    analyses = service.build_historical_analyses(
        evaluated_at_ms=evaluated_at,
        series_by_interval=prepared,
        settings=make_settings(candle_limit=2),
    )

    assert set(analyses) == set(service.ANALYSIS_INTERVALS)
    assert len(captured_windows) == len(service.ANALYSIS_INTERVALS)

    for window in captured_windows:
        assert len(window) == 2
        assert window[-1].close_time == evaluated_at
        assert all(candle.close_time <= evaluated_at for candle in window)

    assert all(
        analysis["payload"]["close_time"] == evaluated_at
        for analysis in analyses.values()
    )


def test_historical_payload_cache_reuses_an_unchanged_timeframe(monkeypatch):
    candles = [
        make_candle(index * 100, index * 100 + 99, str(index + 1))
        for index in (1, 2, 3)
    ]
    prepared = service._prepare_candle_series(
        {
            interval: candles
            for interval in service.ANALYSIS_INTERVALS
        }
    )
    calls = []

    def fake_build_analysis_payload(candle_window, settings):
        calls.append(candle_window[-1].close_time)
        return {"close_time": candle_window[-1].close_time}

    monkeypatch.setattr(
        service,
        "build_analysis_payload",
        fake_build_analysis_payload,
    )

    cache = {}
    service.build_historical_analyses(
        evaluated_at_ms=250,
        series_by_interval=prepared,
        settings=make_settings(),
        payload_cache=cache,
    )
    first_call_count = len(calls)

    service.build_historical_analyses(
        evaluated_at_ms=275,
        series_by_interval=prepared,
        settings=make_settings(),
        payload_cache=cache,
    )

    assert first_call_count == len(service.ANALYSIS_INTERVALS)
    assert len(calls) == first_call_count


def test_simulation_measures_returns_at_one_four_and_twenty_four_hours(
    monkeypatch,
):
    start_time = 1_700_000_000_000
    hourly = make_hourly_candles(start_time, 30)
    candles_by_interval = {
        interval: hourly
        for interval in service.ANALYSIS_INTERVALS
    }

    monkeypatch.setattr(
        service,
        "build_analysis_payload",
        lambda candles, settings: {
            "close_time": candles[-1].close_time,
            "close_price": str(candles[-1].close_price),
        },
    )
    monkeypatch.setattr(
        service,
        "classify_market",
        lambda analyses: MarketClassification(
            code="bullish",
            label=CLASSIFICATION_LABELS["bullish"],
            score=Decimal("0.8"),
            assessments={},
            reason="Teste",
            available=True,
        ),
    )

    result = service.simulate_backtest(
        symbol="btcusdt",
        start_time_ms=hourly[0].close_time,
        end_time_ms=hourly[0].close_time,
        candles_by_interval=candles_by_interval,
        settings=make_settings(),
    )

    assert result.symbol == "BTCUSDT"
    assert result.evaluation_count == 1
    assert result.insufficient_data_count == 0
    assert len(result.observations) == 1

    observation = result.observations[0]
    assert observation.forward_returns_percent["1h"] == Decimal("1")
    assert observation.forward_returns_percent["4h"] == Decimal("4")
    assert observation.forward_returns_percent["24h"] == Decimal("24")


def test_simulation_does_not_estimate_a_return_when_target_hour_is_missing(
    monkeypatch,
):
    start_time = 1_700_000_000_000
    hourly = make_hourly_candles(start_time, 6)
    hourly = [candle for index, candle in enumerate(hourly) if index != 4]
    candles_by_interval = {
        interval: hourly
        for interval in service.ANALYSIS_INTERVALS
    }

    monkeypatch.setattr(
        service,
        "build_analysis_payload",
        lambda candles, settings: {"close_time": candles[-1].close_time},
    )
    monkeypatch.setattr(
        service,
        "classify_market",
        lambda analyses: MarketClassification(
            code="bullish",
            label=CLASSIFICATION_LABELS["bullish"],
            score=Decimal("0.5"),
            assessments={},
            reason="Teste",
            available=True,
        ),
    )

    result = service.simulate_backtest(
        symbol="BTCUSDT",
        start_time_ms=hourly[0].close_time,
        end_time_ms=hourly[0].close_time,
        candles_by_interval=candles_by_interval,
        settings=make_settings(),
    )

    observation = result.observations[0]
    assert observation.forward_returns_percent["1h"] == Decimal("1")
    assert observation.forward_returns_percent["4h"] is None
    assert observation.forward_returns_percent["24h"] is None


def test_simulation_counts_unavailable_classifications(monkeypatch):
    start_time = 1_700_000_000_000
    hourly = make_hourly_candles(start_time, 3)
    candles_by_interval = {
        interval: hourly
        for interval in service.ANALYSIS_INTERVALS
    }

    monkeypatch.setattr(
        service,
        "build_analysis_payload",
        lambda candles, settings: {"close_time": candles[-1].close_time},
    )
    monkeypatch.setattr(
        service,
        "classify_market",
        lambda analyses: MarketClassification(
            code="insufficient_data",
            label=CLASSIFICATION_LABELS["insufficient_data"],
            score=None,
            assessments={},
            reason="Dados insuficientes",
            available=False,
        ),
    )

    result = service.simulate_backtest(
        symbol="BTCUSDT",
        start_time_ms=hourly[0].close_time,
        end_time_ms=hourly[1].close_time,
        candles_by_interval=candles_by_interval,
        settings=make_settings(),
    )

    assert result.evaluation_count == 2
    assert result.insufficient_data_count == 2
    assert result.observations == ()


def test_summary_excludes_transition_and_sideways_states_from_directional_hit_rate():
    observations = (
        BacktestObservation(
            evaluated_at_ms=1,
            close_price=Decimal("100"),
            classification_code="bullish",
            classification_score=Decimal("0.5"),
            forward_returns_percent={
                "1h": Decimal("1"),
                "4h": Decimal("2"),
                "24h": Decimal("3"),
            },
        ),
        BacktestObservation(
            evaluated_at_ms=2,
            close_price=Decimal("100"),
            classification_code="bearish",
            classification_score=Decimal("-0.5"),
            forward_returns_percent={
                "1h": Decimal("-1"),
                "4h": Decimal("-2"),
                "24h": Decimal("-3"),
            },
        ),
        BacktestObservation(
            evaluated_at_ms=3,
            close_price=Decimal("100"),
            classification_code="early_recovery",
            classification_score=Decimal("0.1"),
            forward_returns_percent={
                "1h": Decimal("-2"),
                "4h": Decimal("1"),
                "24h": Decimal("2"),
            },
        ),
        BacktestObservation(
            evaluated_at_ms=4,
            close_price=Decimal("100"),
            classification_code="sideways",
            classification_score=Decimal("0"),
            forward_returns_percent={
                "1h": Decimal("0.2"),
                "4h": Decimal("0.1"),
                "24h": Decimal("-0.1"),
            },
        ),
    )
    result = BacktestResult(
        symbol="BTCUSDT",
        start_time_ms=1,
        end_time_ms=4,
        evaluation_count=4,
        insufficient_data_count=0,
        observations=observations,
    )

    summary = service.summarize_backtest(result)

    one_hour = summary["overall_by_horizon"]["1h"]
    assert one_hour["samples"] == 4
    assert one_hour["directional_samples"] == 2
    assert one_hour["directional_hits"] == 2
    assert one_hour["directional_accuracy_percent"] == Decimal("100")

    assert summary["classification_counts"]["early_recovery"] == 1
    assert summary["classification_counts"]["sideways"] == 1
    assert (
        summary["by_classification"]["early_recovery"]["by_horizon"]["1h"]
        ["directional_samples"]
        == 0
    )


def test_preparation_rejects_unsorted_candle_data():
    candles = [
        make_candle(100, 199),
        make_candle(200, 299),
        make_candle(300, 299),
    ]

    with pytest.raises(service.BacktestError, match="ordem cronológica"):
        service._prepare_candle_series(
            {
                interval: candles
                for interval in service.ANALYSIS_INTERVALS
            }
        )
