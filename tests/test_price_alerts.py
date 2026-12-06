
from decimal import Decimal

from pycriptocoin_bot.features.alerts.price_alerts import (
    is_price_alert_triggered,
)
from pycriptocoin_bot.infrastructure.persistence.connection import (
    add_price_alert,
    get_all_active_price_alerts,
    initialize_database,
    list_price_alerts,
    mark_price_alert_triggered,
    reactivate_price_alert,
    remove_price_alert,
)


def test_alert_below_target():
    assert is_price_alert_triggered(
        "below",
        Decimal("49000"),
        Decimal("50000"),
    )


def test_alert_above_target():
    assert is_price_alert_triggered(
        "above",
        Decimal("61000"),
        Decimal("60000"),
    )


def test_alert_exact_target():
    assert is_price_alert_triggered(
        "below",
        Decimal("50000"),
        Decimal("50000"),
    )

    assert is_price_alert_triggered(
        "above",
        Decimal("50000"),
        Decimal("50000"),
    )


def test_alert_not_triggered():
    assert not is_price_alert_triggered(
        "below",
        Decimal("51000"),
        Decimal("50000"),
    )

    assert not is_price_alert_triggered(
        "above",
        Decimal("59000"),
        Decimal("60000"),
    )


def test_alert_creation_and_listing(tmp_path):
    database_path = tmp_path / "alerts.db"

    initialize_database(database_path)

    alert_id = add_price_alert(
        db_path=database_path,
        user_id=123,
        chat_id=123,
        symbol="BTCUSDT",
        asset_name="Bitcoin",
        target_price=Decimal("50000"),
        direction="below",
    )

    alerts = list_price_alerts(
        database_path,
        123,
        123,
    )

    assert len(alerts) == 1
    assert alerts[0].id == alert_id
    assert alerts[0].target_price == Decimal("50000")
    assert alerts[0].direction == "below"
    assert alerts[0].active is True


def test_alert_becomes_inactive_after_trigger(tmp_path):
    database_path = tmp_path / "alerts.db"

    initialize_database(database_path)

    alert_id = add_price_alert(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
        Decimal("50000"),
        "below",
    )

    result = mark_price_alert_triggered(
        database_path,
        alert_id,
        1000.0,
    )

    assert result is True

    alerts = list_price_alerts(
        database_path,
        123,
        123,
    )

    assert alerts[0].active is False
    assert alerts[0].triggered_at == 1000.0

    active_alerts = get_all_active_price_alerts(
        database_path
    )

    assert len(active_alerts) == 0


def test_alert_can_be_reactivated(tmp_path):
    database_path = tmp_path / "alerts.db"

    initialize_database(database_path)

    alert_id = add_price_alert(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
        Decimal("50000"),
        "below",
    )

    mark_price_alert_triggered(
        database_path,
        alert_id,
        1000.0,
    )

    result = reactivate_price_alert(
        database_path,
        123,
        123,
        alert_id,
    )

    assert result is True

    alerts = get_all_active_price_alerts(database_path)

    assert len(alerts) == 1
    assert alerts[0].active is True
    assert alerts[0].triggered_at is None


def test_user_cannot_remove_another_users_alert(tmp_path):
    database_path = tmp_path / "alerts.db"

    initialize_database(database_path)

    alert_id = add_price_alert(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
        Decimal("50000"),
        "below",
    )

    result = remove_price_alert(
        database_path,
        456,
        456,
        alert_id,
    )

    assert result is False

    alerts = get_all_active_price_alerts(database_path)

    assert len(alerts) == 1


def test_price_alert_is_sent_only_once(tmp_path):
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from pycriptocoin_bot.features.alerts.price_alerts import (
        check_price_alerts,
    )

    database_path = tmp_path / "alerts.db"

    initialize_database(database_path)

    alert_id = add_price_alert(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
        Decimal("50000"),
        "below",
    )

    application = SimpleNamespace(
        bot_data={
            "settings": SimpleNamespace(
                database_path=database_path,
            )
        },
        bot=SimpleNamespace(
            send_message=AsyncMock()
        ),
    )

    async def run_test():
        await check_price_alerts(
            application,
            "BTCUSDT",
            Decimal("49000"),
        )

        await check_price_alerts(
            application,
            "BTCUSDT",
            Decimal("48000"),
        )

    asyncio.run(run_test())

    # Apenas uma mensagem deve ter sido enviada.
    application.bot.send_message.assert_awaited_once()
    sent_text = application.bot.send_message.await_args.kwargs["text"]
    assert "Meta configurada: 50.000,00 cotação não identificada" in sent_text
    assert "Preço atual: 49.000,00 cotação não identificada" in sent_text

    # O alerta deve ter sido desativado.
    alerts = list_price_alerts(
        database_path,
        123,
        123,
    )

    assert len(alerts) == 1
    assert alerts[0].id == alert_id
    assert alerts[0].active is False



def test_price_alert_uses_quote_asset_from_dynamic_catalog(tmp_path):
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from pycriptocoin_bot.features.alerts.price_alerts import check_price_alerts

    database_path = tmp_path / "dynamic-alerts.db"
    initialize_database(database_path)
    add_price_alert(
        database_path,
        123,
        123,
        "LINKBTC",
        "Chainlink",
        Decimal("0.0001"),
        "below",
    )

    catalog = SimpleNamespace(
        get_symbol=AsyncMock(
            return_value=SimpleNamespace(quote_asset="BTC")
        )
    )
    application = SimpleNamespace(
        bot_data={
            "settings": SimpleNamespace(database_path=database_path),
            "symbol_catalog": catalog,
        },
        bot=SimpleNamespace(send_message=AsyncMock()),
    )

    asyncio.run(
        check_price_alerts(
            application,
            "LINKBTC",
            Decimal("0.00009"),
        )
    )

    sent_text = application.bot.send_message.await_args.kwargs["text"]
    assert "BTC" in sent_text
    assert "USDT" not in sent_text
