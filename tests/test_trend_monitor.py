
import asyncio

from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from telegram.error import TelegramError

from pycriptocoin_bot.alerts.trend_monitor import (
    build_trend_signal_message,
    build_trend_signal_state,
    is_timeframe_due,
    notify_trend_signal,
    process_timeframe,
)

from pycriptocoin_bot.alerts.trend_signals import (
    TrendSignal,
)

from pycriptocoin_bot.database.connection import (
    add_trend_alert,
    get_trend_signal_last_sent,
    get_trend_signal_state,
    initialize_database,
    save_trend_signal_notification,
    save_trend_signal_state,
)

from pycriptocoin_bot.database.models import (
    TrendAlert,
    TrendSignalState,
)


# ======================================================
# FUNÇÕES AUXILIARES
# ======================================================


def create_database(tmp_path: Path) -> Path:
    """Cria um banco temporário para os testes."""

    database_path = tmp_path / "trend_monitor.db"

    initialize_database(database_path)

    return database_path


def make_settings(
    database_path: Path,
) -> SimpleNamespace:
    """Cria configurações simuladas."""

    return SimpleNamespace(
        database_path=database_path,
        smart_rsi_oversold=Decimal("30"),
        smart_rsi_overbought=Decimal("70"),
        smart_volume_multiplier=Decimal("2"),
        smart_movement_threshold_percent=Decimal("1"),
        smart_signal_cooldown_seconds=1800,
    )


def make_application(
    settings: SimpleNamespace,
    send_side_effect=None,
) -> SimpleNamespace:
    """Cria uma aplicação Telegram simulada."""

    bot = SimpleNamespace(
        send_message=AsyncMock(
            side_effect=send_side_effect,
        )
    )

    return SimpleNamespace(
        bot_data={
            "settings": settings,
        },
        bot=bot,
    )


def make_state(
    close_time: int = 900000,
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


def make_alert(
    direction: str = "bullish",
    symbol: str = "BTCUSDT",
    intervals: tuple[str, ...] = ("15m",),
    active: bool = True,
) -> TrendAlert:
    """Cria uma assinatura de tendência."""

    return TrendAlert(
        id=1,
        user_id=123,
        chat_id=123,
        symbol=symbol,
        asset_name="Bitcoin",
        direction=direction,
        intervals=intervals,
        active=active,
    )


def make_payload(
    close_time: int = 1800000,
) -> dict:
    """Cria um payload de análise técnica."""

    return {
        "close_time": close_time,
        "close_price": "50000",
        "rsi": "50",
        "volume_ratio": "1.0",
        "change_5_candles": "0",
        "ema_short": "110",
        "ema_medium": "100",
        "macd_line": "-6",
        "macd_signal": "-8",
    }


# ======================================================
# CONVERSÃO DE INDICADORES
# ======================================================


def test_build_trend_signal_state():
    payload = make_payload()

    state = build_trend_signal_state(
        symbol="BTCUSDT",
        interval="15m",
        payload=payload,
    )

    assert state.symbol == "BTCUSDT"
    assert state.interval == "15m"
    assert state.close_time == 1800000

    assert state.rsi == Decimal("50")
    assert state.ema_short == Decimal("110")
    assert state.ema_medium == Decimal("100")

    assert state.macd_line == Decimal("-6")
    assert state.macd_signal == Decimal("-8")


def test_build_trend_signal_state_with_missing_indicators():
    payload = {
        "close_time": 1800000,
        "rsi": None,
        "ema_short": None,
        "ema_medium": None,
        "macd_line": None,
        "macd_signal": None,
    }

    state = build_trend_signal_state(
        symbol="BTCUSDT",
        interval="15m",
        payload=payload,
    )

    assert state.rsi is None
    assert state.ema_short is None
    assert state.ema_medium is None
    assert state.macd_line is None
    assert state.macd_signal is None


# ======================================================
# CONTROLE DE FECHAMENTO DOS TIMEFRAMES
# ======================================================


def test_first_timeframe_processing_is_due():
    result = is_timeframe_due(
        previous_state=None,
        interval="15m",
        current_time_ms=1000000,
    )

    assert result is True


def test_unknown_timeframe_is_not_due():
    result = is_timeframe_due(
        previous_state=None,
        interval="2m",
        current_time_ms=1000000,
    )

    assert result is False


def test_timeframe_is_not_due_before_next_close():
    previous = make_state(
        close_time=900000,
    )

    result = is_timeframe_due(
        previous_state=previous,
        interval="15m",
        current_time_ms=1799999,
    )

    assert result is False


def test_timeframe_is_not_due_at_expected_close_millisecond():
    previous = make_state(
        close_time=900000,
    )

    result = is_timeframe_due(
        previous_state=previous,
        interval="15m",
        current_time_ms=1800000,
    )

    assert result is False


def test_timeframe_is_due_after_next_close():
    previous = make_state(
        close_time=900000,
    )

    result = is_timeframe_due(
        previous_state=previous,
        interval="15m",
        current_time_ms=1800001,
    )

    assert result is True


def test_one_minute_timeframe_schedule():
    previous = make_state(
        close_time=59999,
        interval="1m",
    )

    # O próximo candle ainda não fechou.
    result = is_timeframe_due(
        previous_state=previous,
        interval="1m",
        current_time_ms=119999,
    )

    assert result is False

    # O próximo candle já fechou.
    result = is_timeframe_due(
        previous_state=previous,
        interval="1m",
        current_time_ms=120000,
    )

    assert result is True


# ======================================================
# MENSAGENS
# ======================================================


def test_build_bullish_trend_signal_message():
    settings = SimpleNamespace(
        smart_signal_cooldown_seconds=1800,
    )

    alert = make_alert()

    payload = make_payload()

    signals = [
        TrendSignal(
            signal_type="ema_cross",
            direction="bullish",
        ),
        TrendSignal(
            signal_type="macd_cross",
            direction="bullish",
        ),
        TrendSignal(
            signal_type="confluence",
            direction="bullish",
        ),
    ]

    message = build_trend_signal_message(
        alert=alert,
        interval="15m",
        payload=payload,
        signals=signals,
        settings=settings,
    )

    assert "ALERTA DE TENDÊNCIA: ALTA" in message
    assert "Bitcoin (BTCUSDT)" in message
    assert "15 minutos (15m)" in message

    assert "Cruzamento das médias EMA" in message
    assert "Cruzamento do MACD" in message
    assert "Confluência de indicadores" in message

    assert "RSI: 50" in message
    assert "Volume relativo: 1,00x" in message
    assert "1800 segundos" in message


def test_build_bearish_trend_signal_message():
    settings = SimpleNamespace(
        smart_signal_cooldown_seconds=1800,
    )

    alert = make_alert(
        direction="bearish",
    )

    message = build_trend_signal_message(
        alert=alert,
        interval="15m",
        payload=make_payload(),
        signals=[
            TrendSignal(
                signal_type="macd_cross",
                direction="bearish",
            ),
        ],
        settings=settings,
    )

    assert "ALERTA DE TENDÊNCIA: BAIXA" in message
    assert "Cruzamento do MACD" in message


# ======================================================
# NOTIFICAÇÃO E COOLDOWN
# ======================================================


def test_notify_trend_signal_sends_message(tmp_path):
    database_path = create_database(tmp_path)

    settings = make_settings(database_path)

    application = make_application(settings)

    alert = make_alert()

    signals = [
        TrendSignal(
            signal_type="ema_cross",
            direction="bullish",
        ),
    ]

    asyncio.run(
        notify_trend_signal(
            application=application,
            alert=alert,
            interval="15m",
            payload=make_payload(),
            signals=signals,
            current_time=2000.0,
        )
    )

    application.bot.send_message.assert_awaited_once()

    sent_message = application.bot.send_message.await_args.kwargs

    assert sent_message["chat_id"] == 123
    assert "ALERTA DE TENDÊNCIA: ALTA" in sent_message["text"]

    last_sent = get_trend_signal_last_sent(
        database_path,
        123,
        123,
        "BTCUSDT",
        "15m",
        "ema_cross",
        "bullish",
    )

    assert last_sent == 2000.0


def test_notify_trend_signal_respects_cooldown(tmp_path):
    database_path = create_database(tmp_path)

    settings = make_settings(database_path)

    application = make_application(settings)

    save_trend_signal_notification(
        database_path,
        123,
        123,
        "BTCUSDT",
        "15m",
        "ema_cross",
        "bullish",
        1500.0,
    )

    asyncio.run(
        notify_trend_signal(
            application=application,
            alert=make_alert(),
            interval="15m",
            payload=make_payload(),
            signals=[
                TrendSignal(
                    signal_type="ema_cross",
                    direction="bullish",
                ),
            ],
            current_time=2000.0,
        )
    )

    application.bot.send_message.assert_not_awaited()


def test_notify_trend_signal_filters_wrong_direction(tmp_path):
    database_path = create_database(tmp_path)

    settings = make_settings(database_path)

    application = make_application(settings)

    asyncio.run(
        notify_trend_signal(
            application=application,
            alert=make_alert(direction="bullish"),
            interval="15m",
            payload=make_payload(),
            signals=[
                TrendSignal(
                    signal_type="ema_cross",
                    direction="bearish",
                ),
            ],
            current_time=2000.0,
        )
    )

    application.bot.send_message.assert_not_awaited()


def test_notify_trend_signal_ignores_inactive_alert(tmp_path):
    database_path = create_database(tmp_path)

    settings = make_settings(database_path)

    application = make_application(settings)

    asyncio.run(
        notify_trend_signal(
            application=application,
            alert=make_alert(active=False),
            interval="15m",
            payload=make_payload(),
            signals=[
                TrendSignal(
                    signal_type="ema_cross",
                    direction="bullish",
                ),
            ],
            current_time=2000.0,
        )
    )

    application.bot.send_message.assert_not_awaited()


def test_notify_trend_signal_handles_wrong_timeframe(tmp_path):
    database_path = create_database(tmp_path)

    settings = make_settings(database_path)

    application = make_application(settings)

    asyncio.run(
        notify_trend_signal(
            application=application,
            alert=make_alert(intervals=("1h",)),
            interval="15m",
            payload=make_payload(),
            signals=[
                TrendSignal(
                    signal_type="ema_cross",
                    direction="bullish",
                ),
            ],
            current_time=2000.0,
        )
    )

    application.bot.send_message.assert_not_awaited()


def test_notify_trend_signal_handles_telegram_error(tmp_path):
    database_path = create_database(tmp_path)

    settings = make_settings(database_path)

    application = make_application(
        settings,
        send_side_effect=TelegramError("Falha simulada"),
    )

    result = asyncio.run(
        notify_trend_signal(
            application=application,
            alert=make_alert(),
            interval="15m",
            payload=make_payload(),
            signals=[
                TrendSignal(
                    signal_type="ema_cross",
                    direction="bullish",
                ),
            ],
            current_time=2000.0,
        )
    )

    assert result is False

    last_sent = get_trend_signal_last_sent(
        database_path,
        123,
        123,
        "BTCUSDT",
        "15m",
        "ema_cross",
        "bullish",
    )

    assert last_sent is None


# ======================================================
# PROCESSAMENTO DO TIMEFRAME
# ======================================================


def test_process_timeframe_establishes_initial_reference(
    tmp_path,
    monkeypatch,
):
    database_path = create_database(tmp_path)

    settings = make_settings(database_path)

    application = make_application(settings)

    alert = make_alert()

    payload = make_payload()

    get_analysis = AsyncMock(
        return_value={
            "payload": payload,
        }
    )

    monkeypatch.setattr(
        "pycriptocoin_bot.alerts.trend_monitor.get_timeframe_analysis",
        get_analysis,
    )

    asyncio.run(
        process_timeframe(
            application=application,
            symbol="BTCUSDT",
            interval="15m",
            alerts=[alert],
            current_time=2000.0,
        )
    )

    get_analysis.assert_awaited_once()

    assert (
        get_analysis.await_args.kwargs["force_refresh"]
        is True
    )

    stored = get_trend_signal_state(
        database_path,
        "BTCUSDT",
        "15m",
    )

    assert stored is not None
    assert stored.close_time == 1800000

    application.bot.send_message.assert_not_awaited()


def test_process_timeframe_does_not_query_before_close(
    tmp_path,
    monkeypatch,
):
    database_path = create_database(tmp_path)

    settings = make_settings(database_path)

    application = make_application(settings)

    save_trend_signal_state(
        database_path,
        make_state(close_time=900000),
    )

    get_analysis = AsyncMock()

    monkeypatch.setattr(
        "pycriptocoin_bot.alerts.trend_monitor.get_timeframe_analysis",
        get_analysis,
    )

    asyncio.run(
        process_timeframe(
            application=application,
            symbol="BTCUSDT",
            interval="15m",
            alerts=[make_alert()],
            current_time=1799.0,
        )
    )

    get_analysis.assert_not_awaited()


def test_process_timeframe_sends_bullish_cross(
    tmp_path,
    monkeypatch,
):
    database_path = create_database(tmp_path)

    settings = make_settings(database_path)

    application = make_application(settings)

    alert_id = add_trend_alert(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
        "bullish",
        ("15m",),
    )

    assert alert_id is not None

    save_trend_signal_state(
        database_path,
        make_state(
            close_time=900000,
            ema_short="90",
            ema_medium="100",
            macd_line="-10",
            macd_signal="-8",
        ),
    )

    payload = make_payload(
        close_time=1800000,
    )

    get_analysis = AsyncMock(
        return_value={
            "payload": payload,
        }
    )

    monkeypatch.setattr(
        "pycriptocoin_bot.alerts.trend_monitor.get_timeframe_analysis",
        get_analysis,
    )

    alert = make_alert()

    asyncio.run(
        process_timeframe(
            application=application,
            symbol="BTCUSDT",
            interval="15m",
            alerts=[alert],
            current_time=1900.0,
        )
    )

    application.bot.send_message.assert_awaited_once()

    message = (
        application.bot.send_message.await_args.kwargs["text"]
    )

    assert "ALERTA DE TENDÊNCIA: ALTA" in message
    assert "Cruzamento das médias EMA" in message
    assert "Cruzamento do MACD" in message
    assert "Confluência de indicadores" in message

    updated = get_trend_signal_state(
        database_path,
        "BTCUSDT",
        "15m",
    )

    assert updated is not None
    assert updated.close_time == 1800000


def test_process_timeframe_does_not_send_to_other_asset(
    tmp_path,
    monkeypatch,
):
    database_path = create_database(tmp_path)

    settings = make_settings(database_path)

    application = make_application(settings)

    save_trend_signal_state(
        database_path,
        make_state(
            close_time=900000,
            ema_short="90",
            ema_medium="100",
        ),
    )

    get_analysis = AsyncMock(
        return_value={
            "payload": make_payload(),
        }
    )

    monkeypatch.setattr(
        "pycriptocoin_bot.alerts.trend_monitor.get_timeframe_analysis",
        get_analysis,
    )

    asyncio.run(
        process_timeframe(
            application=application,
            symbol="BTCUSDT",
            interval="15m",
            alerts=[
                make_alert(symbol="ETHUSDT"),
            ],
            current_time=1900.0,
        )
    )

    get_analysis.assert_not_awaited()

    application.bot.send_message.assert_not_awaited()


def test_process_timeframe_does_not_advance_after_delivery_failure(
    tmp_path,
    monkeypatch,
):
    database_path = create_database(tmp_path)

    settings = make_settings(database_path)

    application = make_application(
        settings,
        send_side_effect=TelegramError("Falha simulada"),
    )

    save_trend_signal_state(
        database_path,
        make_state(
            close_time=900000,
            ema_short="90",
            ema_medium="100",
            macd_line="-10",
            macd_signal="-8",
        ),
    )

    get_analysis = AsyncMock(
        return_value={
            "payload": make_payload(
                close_time=1800000,
            ),
        }
    )

    monkeypatch.setattr(
        "pycriptocoin_bot.alerts.trend_monitor.get_timeframe_analysis",
        get_analysis,
    )

    asyncio.run(
        process_timeframe(
            application=application,
            symbol="BTCUSDT",
            interval="15m",
            alerts=[make_alert()],
            current_time=1900.0,
        )
    )

    previous = get_trend_signal_state(
        database_path,
        "BTCUSDT",
        "15m",
    )

    assert previous is not None
    assert previous.close_time == 900000

    last_sent = get_trend_signal_last_sent(
        database_path,
        123,
        123,
        "BTCUSDT",
        "15m",
        "ema_cross",
        "bullish",
    )

    assert last_sent is None
