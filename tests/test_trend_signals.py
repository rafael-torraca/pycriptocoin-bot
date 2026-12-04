
from decimal import Decimal

import pytest

from pycriptocoin_bot.alerts.trend_signals import (
    TrendSignal,
    detect_trend_signals,
)

from pycriptocoin_bot.database.models import TrendSignalState


def make_state(
    close_time: int = 1000,
    symbol: str = "BTCUSDT",
    interval: str = "15m",
    rsi: str = "50",
    ema_short: str = "90",
    ema_medium: str = "100",
    macd_line: str = "-10",
    macd_signal: str = "-8",
) -> TrendSignalState:
    """Cria um estado de indicadores para os testes."""

    return TrendSignalState(
        symbol=symbol,
        interval=interval,
        close_time=close_time,
        rsi=Decimal(rsi),
        ema_short=Decimal(ema_short),
        ema_medium=Decimal(ema_medium),
        macd_line=Decimal(macd_line),
        macd_signal=Decimal(macd_signal),
    )


def detect(
    previous: TrendSignalState,
    current: TrendSignalState,
    volume_ratio: str | None = None,
    change: str | None = None,
) -> list[TrendSignal]:
    """Executa a detecção com configurações padrão."""

    return detect_trend_signals(
        previous=previous,
        current=current,
        volume_ratio=(
            Decimal(volume_ratio)
            if volume_ratio is not None
            else None
        ),
        change_5_candles=(
            Decimal(change)
            if change is not None
            else None
        ),
        rsi_oversold=Decimal("30"),
        rsi_overbought=Decimal("70"),
        volume_multiplier=Decimal("2"),
        movement_threshold=Decimal("1"),
    )


def signal_types(
    signals: list[TrendSignal],
) -> set[tuple[str, str]]:
    """Transforma os sinais em pares tipo/direção para comparação."""

    return {
        (signal.signal_type, signal.direction)
        for signal in signals
    }


# ======================================================
# CRUZAMENTO DE EMA
# ======================================================


def test_detect_bullish_ema_cross():
    previous = make_state(
        ema_short="90",
        ema_medium="100",
    )

    current = make_state(
        close_time=2000,
        ema_short="110",
        ema_medium="100",
    )

    signals = detect(previous, current)

    assert signal_types(signals) == {
        ("ema_cross", "bullish"),
    }


def test_detect_bearish_ema_cross():
    previous = make_state(
        ema_short="110",
        ema_medium="100",
    )

    current = make_state(
        close_time=2000,
        ema_short="90",
        ema_medium="100",
    )

    signals = detect(previous, current)

    assert signal_types(signals) == {
        ("ema_cross", "bearish"),
    }


def test_no_ema_signal_without_cross():
    previous = make_state(
        ema_short="110",
        ema_medium="100",
    )

    current = make_state(
        close_time=2000,
        ema_short="120",
        ema_medium="100",
    )

    signals = detect(previous, current)

    assert not any(
        signal.signal_type == "ema_cross"
        for signal in signals
    )


# ======================================================
# CRUZAMENTO DO MACD
# ======================================================


def test_detect_bullish_macd_cross():
    previous = make_state(
        macd_line="-10",
        macd_signal="-8",
    )

    current = make_state(
        close_time=2000,
        macd_line="-6",
        macd_signal="-8",
    )

    signals = detect(previous, current)

    assert signal_types(signals) == {
        ("macd_cross", "bullish"),
    }


def test_detect_bearish_macd_cross():
    previous = make_state(
        macd_line="-6",
        macd_signal="-8",
    )

    current = make_state(
        close_time=2000,
        macd_line="-10",
        macd_signal="-8",
    )

    signals = detect(previous, current)

    assert signal_types(signals) == {
        ("macd_cross", "bearish"),
    }


def test_no_macd_signal_without_cross():
    previous = make_state(
        macd_line="-6",
        macd_signal="-8",
    )

    current = make_state(
        close_time=2000,
        macd_line="-4",
        macd_signal="-8",
    )

    signals = detect(previous, current)

    assert not any(
        signal.signal_type == "macd_cross"
        for signal in signals
    )


# ======================================================
# SAÍDA DO RSI
# ======================================================


def test_detect_bullish_rsi_exit():
    previous = make_state(rsi="25")
    current = make_state(
        close_time=2000,
        rsi="35",
    )

    signals = detect(previous, current)

    assert signal_types(signals) == {
        ("rsi_exit", "bullish"),
    }


def test_detect_bearish_rsi_exit():
    previous = make_state(rsi="75")
    current = make_state(
        close_time=2000,
        rsi="65",
    )

    signals = detect(previous, current)

    assert signal_types(signals) == {
        ("rsi_exit", "bearish"),
    }


def test_no_rsi_signal_without_exit():
    previous = make_state(rsi="25")
    current = make_state(
        close_time=2000,
        rsi="28",
    )

    signals = detect(previous, current)

    assert not any(
        signal.signal_type == "rsi_exit"
        for signal in signals
    )


# ======================================================
# CONFIRMAÇÃO DE VOLUME
# ======================================================


def test_detect_bullish_volume_confirmation():
    previous = make_state()
    current = make_state(close_time=2000)

    signals = detect(
        previous,
        current,
        volume_ratio="2.5",
        change="1.5",
    )

    assert signal_types(signals) == {
        ("volume_confirmation", "bullish"),
    }


def test_detect_bearish_volume_confirmation():
    previous = make_state()
    current = make_state(close_time=2000)

    signals = detect(
        previous,
        current,
        volume_ratio="3",
        change="-1.5",
    )

    assert signal_types(signals) == {
        ("volume_confirmation", "bearish"),
    }


def test_no_volume_confirmation_below_multiplier():
    previous = make_state()
    current = make_state(close_time=2000)

    signals = detect(
        previous,
        current,
        volume_ratio="1.5",
        change="2",
    )

    assert not any(
        signal.signal_type == "volume_confirmation"
        for signal in signals
    )


def test_no_volume_confirmation_without_significant_movement():
    previous = make_state()
    current = make_state(close_time=2000)

    signals = detect(
        previous,
        current,
        volume_ratio="3",
        change="0.5",
    )

    assert not any(
        signal.signal_type == "volume_confirmation"
        for signal in signals
    )


# ======================================================
# CONFLUÊNCIA
# ======================================================


def test_detect_bullish_confluence():
    previous = make_state(
        ema_short="90",
        ema_medium="100",
        macd_line="-10",
        macd_signal="-8",
    )

    current = make_state(
        close_time=2000,
        ema_short="110",
        ema_medium="100",
        macd_line="-6",
        macd_signal="-8",
    )

    signals = detect(previous, current)

    assert signal_types(signals) == {
        ("ema_cross", "bullish"),
        ("macd_cross", "bullish"),
        ("confluence", "bullish"),
    }


def test_detect_bearish_confluence():
    previous = make_state(
        ema_short="110",
        ema_medium="100",
        macd_line="-6",
        macd_signal="-8",
    )

    current = make_state(
        close_time=2000,
        ema_short="90",
        ema_medium="100",
        macd_line="-10",
        macd_signal="-8",
    )

    signals = detect(previous, current)

    assert signal_types(signals) == {
        ("ema_cross", "bearish"),
        ("macd_cross", "bearish"),
        ("confluence", "bearish"),
    }


def test_opposite_signals_do_not_create_confluence():
    previous = make_state(
        ema_short="90",
        ema_medium="100",
        macd_line="-6",
        macd_signal="-8",
    )

    current = make_state(
        close_time=2000,
        ema_short="110",
        ema_medium="100",
        macd_line="-10",
        macd_signal="-8",
    )

    signals = detect(previous, current)

    assert ("ema_cross", "bullish") in signal_types(signals)
    assert ("macd_cross", "bearish") in signal_types(signals)

    assert not any(
        signal.signal_type == "confluence"
        for signal in signals
    )


def test_volume_does_not_count_as_independent_confluence():
    previous = make_state()
    current = make_state(close_time=2000)

    signals = detect(
        previous,
        current,
        volume_ratio="3",
        change="2",
    )

    assert signal_types(signals) == {
        ("volume_confirmation", "bullish"),
    }


# ======================================================
# VALIDAÇÃO DOS CANDLES
# ======================================================


def test_same_candle_does_not_generate_signals():
    previous = make_state(
        close_time=1000,
        ema_short="90",
        ema_medium="100",
    )

    current = make_state(
        close_time=1000,
        ema_short="110",
        ema_medium="100",
    )

    signals = detect(previous, current)

    assert signals == []


def test_older_candle_does_not_generate_signals():
    previous = make_state(
        close_time=2000,
        ema_short="90",
        ema_medium="100",
    )

    current = make_state(
        close_time=1000,
        ema_short="110",
        ema_medium="100",
    )

    signals = detect(previous, current)

    assert signals == []


def test_reject_different_symbols():
    previous = make_state(
        symbol="BTCUSDT",
    )

    current = make_state(
        symbol="ETHUSDT",
        close_time=2000,
    )

    with pytest.raises(ValueError):
        detect(previous, current)


def test_reject_different_timeframes():
    previous = make_state(
        interval="15m",
    )

    current = make_state(
        interval="1h",
        close_time=2000,
    )

    with pytest.raises(ValueError):
        detect(previous, current)


def test_reject_invalid_rsi_limits():
    previous = make_state()
    current = make_state(close_time=2000)

    with pytest.raises(ValueError):
        detect_trend_signals(
            previous=previous,
            current=current,
            volume_ratio=None,
            change_5_candles=None,
            rsi_oversold=Decimal("75"),
            rsi_overbought=Decimal("70"),
            volume_multiplier=Decimal("2"),
            movement_threshold=Decimal("1"),
        )
