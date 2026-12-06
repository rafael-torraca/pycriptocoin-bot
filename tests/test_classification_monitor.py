
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from telegram.error import TelegramError

from pycriptocoin_bot.features.alerts import classification_monitor


@pytest.fixture
def settings(tmp_path):
    return SimpleNamespace(
        database_path=tmp_path / "test.db",
    )


@pytest.fixture
def application(settings):
    return SimpleNamespace(
        bot_data={
            "settings": settings,
        },
        bot=SimpleNamespace(
            send_message=AsyncMock(),
        ),
    )


def make_state(
    confirmed_code="bullish",
    candidate_code=None,
    candidate_count=0,
    close_time=1000,
):
    return SimpleNamespace(
        symbol="BTCUSDT",
        confirmed_code=confirmed_code,
        candidate_code=candidate_code,
        candidate_count=candidate_count,
        last_evaluated_close_time=close_time,
        updated_at=1000.0,
    )


def make_classification(
    code="bullish",
    available=True,
):
    return SimpleNamespace(
        code=code,
        available=available,
        reason="Dados insuficientes.",
    )


def install_analysis_mock(
    monkeypatch,
    close_time=2000,
):
    """Simula consultas aos diferentes timeframes."""

    calls = []

    async def fake_get_timeframe_analysis(
        symbol,
        interval,
        settings,
        force_refresh=False,
    ):
        calls.append(
            (symbol, interval, force_refresh)
        )

        return {
            "symbol": symbol,
            "interval": interval,
            "payload": {
                "close_time": close_time,
            },
        }

    monkeypatch.setattr(
        classification_monitor,
        "get_timeframe_analysis",
        fake_get_timeframe_analysis,
    )

    return calls


@pytest.mark.anyio
async def test_initial_classification_does_not_notify(
    monkeypatch,
    application,
):
    """A primeira análise estabelece a referência inicial."""

    initial_state = make_state(
        confirmed_code="bullish",
        close_time=2000,
    )

    calls = install_analysis_mock(monkeypatch)

    monkeypatch.setattr(
        classification_monitor,
        "get_classification_state",
        Mock(return_value=None),
    )

    register_mock = Mock(
        return_value=(initial_state, False)
    )

    monkeypatch.setattr(
        classification_monitor,
        "register_classification_evaluation",
        register_mock,
    )

    monkeypatch.setattr(
        classification_monitor,
        "classify_market",
        Mock(return_value=make_classification("bullish")),
    )

    notification_mock = AsyncMock()

    monkeypatch.setattr(
        classification_monitor,
        "send_classification_notification",
        notification_mock,
    )

    await classification_monitor.process_classification_for_symbol(
        application=application,
        symbol="BTCUSDT",
        users=[],
    )

    register_mock.assert_called_once()

    assert notification_mock.await_count == 0

    assert len(calls) == 4


@pytest.mark.anyio
async def test_same_hour_candle_is_not_processed_again(
    monkeypatch,
    application,
):
    """Um candle já processado não gera nova análise."""

    previous_state = make_state(
        confirmed_code="bullish",
        close_time=2000,
    )

    calls = install_analysis_mock(
        monkeypatch,
        close_time=2000,
    )

    monkeypatch.setattr(
        classification_monitor,
        "get_classification_state",
        Mock(return_value=previous_state),
    )

    classifier_mock = Mock()

    monkeypatch.setattr(
        classification_monitor,
        "classify_market",
        classifier_mock,
    )

    await classification_monitor.process_classification_for_symbol(
        application=application,
        symbol="BTCUSDT",
        users=[],
    )

    classifier_mock.assert_not_called()

    assert len(calls) == 1
    assert calls[0][1] == "1h"


@pytest.mark.anyio
async def test_insufficient_data_does_not_update_state(
    monkeypatch,
    application,
):
    """Dados insuficientes não alteram a classificação armazenada."""

    previous_state = make_state(
        confirmed_code="bullish",
        close_time=1000,
    )

    install_analysis_mock(monkeypatch)

    monkeypatch.setattr(
        classification_monitor,
        "get_classification_state",
        Mock(return_value=previous_state),
    )

    monkeypatch.setattr(
        classification_monitor,
        "classify_market",
        Mock(
            return_value=make_classification(
                code="insufficient_data",
                available=False,
            )
        ),
    )

    register_mock = Mock()

    monkeypatch.setattr(
        classification_monitor,
        "register_classification_evaluation",
        register_mock,
    )

    await classification_monitor.process_classification_for_symbol(
        application=application,
        symbol="BTCUSDT",
        users=[],
    )

    register_mock.assert_not_called()


@pytest.mark.anyio
async def test_unconfirmed_change_does_not_notify(
    monkeypatch,
    application,
):
    """Uma candidata ainda não confirmada não gera notificação."""

    previous_state = make_state(
        confirmed_code="bullish",
        close_time=1000,
    )

    candidate_state = make_state(
        confirmed_code="bullish",
        candidate_code="correction",
        candidate_count=1,
        close_time=2000,
    )

    install_analysis_mock(monkeypatch)

    monkeypatch.setattr(
        classification_monitor,
        "get_classification_state",
        Mock(return_value=previous_state),
    )

    monkeypatch.setattr(
        classification_monitor,
        "classify_market",
        Mock(
            return_value=make_classification("correction")
        ),
    )

    monkeypatch.setattr(
        classification_monitor,
        "register_classification_evaluation",
        Mock(return_value=(candidate_state, False)),
    )

    notification_mock = AsyncMock()

    monkeypatch.setattr(
        classification_monitor,
        "send_classification_notification",
        notification_mock,
    )

    await classification_monitor.process_classification_for_symbol(
        application=application,
        symbol="BTCUSDT",
        users=[],
    )

    notification_mock.assert_not_awaited()


@pytest.mark.anyio
async def test_confirmed_change_sends_notification(
    monkeypatch,
    application,
):
    """Uma mudança confirmada gera uma notificação."""

    previous_state = make_state(
        confirmed_code="bullish",
        close_time=1000,
    )

    current_state = make_state(
        confirmed_code="correction",
        close_time=3000,
    )

    install_analysis_mock(monkeypatch)

    monkeypatch.setattr(
        classification_monitor,
        "get_classification_state",
        Mock(return_value=previous_state),
    )

    monkeypatch.setattr(
        classification_monitor,
        "classify_market",
        Mock(
            return_value=make_classification("correction")
        ),
    )

    monkeypatch.setattr(
        classification_monitor,
        "register_classification_evaluation",
        Mock(return_value=(current_state, True)),
    )

    notification_mock = AsyncMock()

    monkeypatch.setattr(
        classification_monitor,
        "send_classification_notification",
        notification_mock,
    )

    users = [
        SimpleNamespace(chat_id=123),
    ]

    await classification_monitor.process_classification_for_symbol(
        application=application,
        symbol="BTCUSDT",
        users=users,
    )

    notification_mock.assert_awaited_once()

    kwargs = notification_mock.await_args.kwargs

    assert kwargs["symbol"] == "BTCUSDT"
    assert kwargs["previous_code"] == "bullish"
    assert kwargs["current_code"] == "correction"


def test_build_classification_message():
    """A mensagem apresenta a classificação anterior e a nova."""

    message = classification_monitor.build_classification_message(
        symbol="BTCUSDT",
        asset_name="Bitcoin",
        previous_code="bullish",
        current_code="correction",
    )

    assert "Bitcoin" in message
    assert "BTCUSDT" in message
    assert "Tendência de alta" in message
    assert "Correção" in message
    assert "candles" in message


@pytest.mark.anyio
async def test_notification_sends_only_once_per_chat(
    application,
):
    """Usuários do mesmo chat não recebem mensagens duplicadas."""

    users = [
        SimpleNamespace(chat_id=123),
        SimpleNamespace(chat_id=123),
        SimpleNamespace(chat_id=456),
    ]

    await classification_monitor.send_classification_notification(
        application=application,
        symbol="BTCUSDT",
        previous_code="bullish",
        current_code="correction",
        users=users,
    )

    assert application.bot.send_message.await_count == 2


@pytest.mark.anyio
async def test_notification_continues_after_telegram_error(
    application,
):
    """Uma falha em um chat não impede as próximas notificações."""

    application.bot.send_message = AsyncMock(
        side_effect=[
            TelegramError("Erro simulado"),
            None,
        ]
    )

    users = [
        SimpleNamespace(chat_id=123),
        SimpleNamespace(chat_id=456),
    ]

    await classification_monitor.send_classification_notification(
        application=application,
        symbol="BTCUSDT",
        previous_code="bullish",
        current_code="correction",
        users=users,
    )

    assert application.bot.send_message.await_count == 2



@pytest.mark.anyio
async def test_dynamic_spot_pair_uses_the_registered_asset_name(
    application,
):
    """Pares fora da antiga lista fixa também geram notificações."""

    users = [
        SimpleNamespace(
            chat_id=123,
            asset_name="Chainlink",
        )
    ]

    await classification_monitor.send_classification_notification(
        application=application,
        symbol="LINKBTC",
        previous_code="bullish",
        current_code="correction",
        users=users,
    )

    application.bot.send_message.assert_awaited_once()
    message = application.bot.send_message.await_args.kwargs["text"]

    assert "Chainlink (LINKBTC)" in message
