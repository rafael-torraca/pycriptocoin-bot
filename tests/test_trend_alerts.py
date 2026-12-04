
from decimal import Decimal

import pytest

from pycriptocoin_bot.database.connection import (
    add_trend_alert,
    get_all_active_trend_alerts,
    get_trend_signal_last_sent,
    get_trend_signal_state,
    initialize_database,
    list_trend_alerts,
    remove_trend_alert,
    save_trend_signal_notification,
    save_trend_signal_state,
)

from pycriptocoin_bot.database.models import TrendSignalState


def create_database(tmp_path):
    """Cria um banco temporário para os testes."""

    database_path = tmp_path / "trend_alerts.db"

    initialize_database(database_path)

    return database_path


def make_trend_state(
    close_time: int = 1000,
    rsi: str = "35",
    ema_short: str = "49000",
    ema_medium: str = "50000",
    macd_line: str = "-100",
    macd_signal: str = "-80",
) -> TrendSignalState:
    """Cria um estado de indicadores para testes."""

    return TrendSignalState(
        symbol="BTCUSDT",
        interval="15m",
        close_time=close_time,
        rsi=Decimal(rsi),
        ema_short=Decimal(ema_short),
        ema_medium=Decimal(ema_medium),
        macd_line=Decimal(macd_line),
        macd_signal=Decimal(macd_signal),
    )


# ======================================================
# CADASTRO DE ALERTAS
# ======================================================


def test_add_and_list_trend_alert(tmp_path):
    database_path = create_database(tmp_path)

    alert_id = add_trend_alert(
        database_path,
        user_id=123,
        chat_id=123,
        symbol="BTCUSDT",
        asset_name="Bitcoin",
        direction="bullish",
        intervals=("1m", "15m", "1h"),
    )

    assert alert_id is not None

    alerts = list_trend_alerts(
        database_path,
        user_id=123,
        chat_id=123,
    )

    assert len(alerts) == 1

    alert = alerts[0]

    assert alert.id == alert_id
    assert alert.symbol == "BTCUSDT"
    assert alert.asset_name == "Bitcoin"
    assert alert.direction == "bullish"
    assert alert.intervals == ("1m", "15m", "1h")
    assert alert.active is True


def test_prevent_duplicate_trend_alert(tmp_path):
    database_path = create_database(tmp_path)

    first_id = add_trend_alert(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
        "bullish",
        ("1m", "15m"),
    )

    second_id = add_trend_alert(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
        "bullish",
        ("5m", "1h"),
    )

    assert first_id is not None
    assert second_id is None

    alerts = list_trend_alerts(
        database_path,
        123,
        123,
    )

    assert len(alerts) == 1


def test_allow_opposite_trend_directions(tmp_path):
    database_path = create_database(tmp_path)

    bullish_id = add_trend_alert(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
        "bullish",
        ("15m", "1h"),
    )

    bearish_id = add_trend_alert(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
        "bearish",
        ("15m", "1h"),
    )

    assert bullish_id is not None
    assert bearish_id is not None
    assert bullish_id != bearish_id

    alerts = list_trend_alerts(
        database_path,
        123,
        123,
    )

    assert len(alerts) == 2


def test_reject_invalid_trend_direction(tmp_path):
    database_path = create_database(tmp_path)

    with pytest.raises(ValueError):
        add_trend_alert(
            database_path,
            123,
            123,
            "BTCUSDT",
            "Bitcoin",
            "sideways",
            ("15m",),
        )


def test_reject_empty_timeframes(tmp_path):
    database_path = create_database(tmp_path)

    with pytest.raises(ValueError):
        add_trend_alert(
            database_path,
            123,
            123,
            "BTCUSDT",
            "Bitcoin",
            "bullish",
            (),
        )


# ======================================================
# ISOLAMENTO ENTRE USUÁRIOS
# ======================================================


def test_users_have_independent_trend_alerts(tmp_path):
    database_path = create_database(tmp_path)

    add_trend_alert(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
        "bullish",
        ("15m",),
    )

    add_trend_alert(
        database_path,
        456,
        456,
        "BTCUSDT",
        "Bitcoin",
        "bullish",
        ("1h",),
    )

    user_one_alerts = list_trend_alerts(
        database_path,
        123,
        123,
    )

    user_two_alerts = list_trend_alerts(
        database_path,
        456,
        456,
    )

    assert len(user_one_alerts) == 1
    assert len(user_two_alerts) == 1

    assert user_one_alerts[0].intervals == ("15m",)
    assert user_two_alerts[0].intervals == ("1h",)


def test_user_cannot_remove_another_users_trend_alert(tmp_path):
    database_path = create_database(tmp_path)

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

    result = remove_trend_alert(
        database_path,
        user_id=456,
        chat_id=456,
        alert_id=alert_id,
    )

    assert result is False

    alerts = list_trend_alerts(
        database_path,
        123,
        123,
    )

    assert len(alerts) == 1


def test_remove_own_trend_alert(tmp_path):
    database_path = create_database(tmp_path)

    alert_id = add_trend_alert(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
        "bearish",
        ("1h",),
    )

    assert alert_id is not None

    removed = remove_trend_alert(
        database_path,
        123,
        123,
        alert_id,
    )

    assert removed is True

    alerts = list_trend_alerts(
        database_path,
        123,
        123,
    )

    assert alerts == []


def test_list_all_active_trend_alerts(tmp_path):
    database_path = create_database(tmp_path)

    add_trend_alert(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
        "bullish",
        ("15m",),
    )

    add_trend_alert(
        database_path,
        456,
        456,
        "ETHUSDT",
        "Ethereum",
        "bearish",
        ("1h",),
    )

    alerts = get_all_active_trend_alerts(
        database_path
    )

    assert len(alerts) == 2

    symbols = {
        alert.symbol
        for alert in alerts
    }

    assert symbols == {"BTCUSDT", "ETHUSDT"}


# ======================================================
# ESTADO DOS INDICADORES
# ======================================================


def test_save_and_retrieve_trend_signal_state(tmp_path):
    database_path = create_database(tmp_path)

    state = make_trend_state()

    saved = save_trend_signal_state(
        database_path,
        state,
    )

    assert saved is True

    retrieved = get_trend_signal_state(
        database_path,
        "BTCUSDT",
        "15m",
    )

    assert retrieved is not None
    assert retrieved.symbol == "BTCUSDT"
    assert retrieved.interval == "15m"
    assert retrieved.close_time == 1000

    assert retrieved.rsi == Decimal("35")
    assert retrieved.ema_short == Decimal("49000")
    assert retrieved.ema_medium == Decimal("50000")
    assert retrieved.macd_line == Decimal("-100")
    assert retrieved.macd_signal == Decimal("-80")


def test_trend_signal_state_is_independent_by_timeframe(tmp_path):
    database_path = create_database(tmp_path)

    first_state = make_trend_state(
        close_time=1000,
    )

    second_state = TrendSignalState(
        symbol="BTCUSDT",
        interval="1h",
        close_time=2000,
        rsi=Decimal("45"),
        ema_short=Decimal("51000"),
        ema_medium=Decimal("50000"),
        macd_line=Decimal("100"),
        macd_signal=Decimal("80"),
    )

    save_trend_signal_state(
        database_path,
        first_state,
    )

    save_trend_signal_state(
        database_path,
        second_state,
    )

    first = get_trend_signal_state(
        database_path,
        "BTCUSDT",
        "15m",
    )

    second = get_trend_signal_state(
        database_path,
        "BTCUSDT",
        "1h",
    )

    assert first is not None
    assert second is not None

    assert first.close_time == 1000
    assert second.close_time == 2000

    assert first.interval == "15m"
    assert second.interval == "1h"


def test_trend_signal_state_only_accepts_newer_candles(tmp_path):
    database_path = create_database(tmp_path)

    original_state = make_trend_state(
        close_time=1000,
        rsi="35",
    )

    saved = save_trend_signal_state(
        database_path,
        original_state,
    )

    assert saved is True

    same_candle = make_trend_state(
        close_time=1000,
        rsi="50",
    )

    older_candle = make_trend_state(
        close_time=900,
        rsi="60",
    )

    assert save_trend_signal_state(
        database_path,
        same_candle,
    ) is False

    assert save_trend_signal_state(
        database_path,
        older_candle,
    ) is False

    retrieved = get_trend_signal_state(
        database_path,
        "BTCUSDT",
        "15m",
    )

    assert retrieved is not None
    assert retrieved.close_time == 1000
    assert retrieved.rsi == Decimal("35")


def test_trend_signal_state_updates_with_newer_candle(tmp_path):
    database_path = create_database(tmp_path)

    original_state = make_trend_state(
        close_time=1000,
        rsi="35",
    )

    save_trend_signal_state(
        database_path,
        original_state,
    )

    newer_state = make_trend_state(
        close_time=2000,
        rsi="45",
    )

    updated = save_trend_signal_state(
        database_path,
        newer_state,
    )

    assert updated is True

    retrieved = get_trend_signal_state(
        database_path,
        "BTCUSDT",
        "15m",
    )

    assert retrieved is not None
    assert retrieved.close_time == 2000
    assert retrieved.rsi == Decimal("45")


def test_get_missing_trend_signal_state(tmp_path):
    database_path = create_database(tmp_path)

    result = get_trend_signal_state(
        database_path,
        "BTCUSDT",
        "15m",
    )

    assert result is None


# ======================================================
# COOLDOWN DAS NOTIFICAÇÕES
# ======================================================


def test_trend_notification_last_sent(tmp_path):
    database_path = create_database(tmp_path)

    initial = get_trend_signal_last_sent(
        database_path,
        user_id=123,
        chat_id=123,
        symbol="BTCUSDT",
        interval="15m",
        signal_type="ema_cross",
        direction="bullish",
    )

    assert initial is None

    save_trend_signal_notification(
        database_path,
        user_id=123,
        chat_id=123,
        symbol="BTCUSDT",
        interval="15m",
        signal_type="ema_cross",
        direction="bullish",
        sent_at=1000.0,
    )

    last_sent = get_trend_signal_last_sent(
        database_path,
        user_id=123,
        chat_id=123,
        symbol="BTCUSDT",
        interval="15m",
        signal_type="ema_cross",
        direction="bullish",
    )

    assert last_sent == 1000.0


def test_trend_notifications_have_independent_cooldowns(tmp_path):
    database_path = create_database(tmp_path)

    save_trend_signal_notification(
        database_path,
        123,
        123,
        "BTCUSDT",
        "15m",
        "ema_cross",
        "bullish",
        1000.0,
    )

    save_trend_signal_notification(
        database_path,
        123,
        123,
        "BTCUSDT",
        "15m",
        "macd_cross",
        "bullish",
        1200.0,
    )

    save_trend_signal_notification(
        database_path,
        456,
        456,
        "BTCUSDT",
        "15m",
        "ema_cross",
        "bullish",
        1400.0,
    )

    ema_user_one = get_trend_signal_last_sent(
        database_path,
        123,
        123,
        "BTCUSDT",
        "15m",
        "ema_cross",
        "bullish",
    )

    macd_user_one = get_trend_signal_last_sent(
        database_path,
        123,
        123,
        "BTCUSDT",
        "15m",
        "macd_cross",
        "bullish",
    )

    ema_user_two = get_trend_signal_last_sent(
        database_path,
        456,
        456,
        "BTCUSDT",
        "15m",
        "ema_cross",
        "bullish",
    )

    assert ema_user_one == 1000.0
    assert macd_user_one == 1200.0
    assert ema_user_two == 1400.0


def test_trend_notification_updates_last_sent(tmp_path):
    database_path = create_database(tmp_path)

    arguments = (
        database_path,
        123,
        123,
        "BTCUSDT",
        "1h",
        "macd_cross",
        "bearish",
    )

    save_trend_signal_notification(
        *arguments,
        sent_at=1000.0,
    )

    save_trend_signal_notification(
        *arguments,
        sent_at=2000.0,
    )

    result = get_trend_signal_last_sent(
        *arguments,
    )

    assert result == 2000.0


def test_reject_invalid_trend_notification_direction(tmp_path):
    database_path = create_database(tmp_path)

    with pytest.raises(ValueError):
        save_trend_signal_notification(
            database_path,
            123,
            123,
            "BTCUSDT",
            "15m",
            "ema_cross",
            "sideways",
            1000.0,
        )
