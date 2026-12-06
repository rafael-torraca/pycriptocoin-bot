
import asyncio

from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pycriptocoin_bot.features.market_monitor.service as monitor


def make_watched_asset(
    user_id=123,
    chat_id=123,
    symbol="BTCUSDT",
    asset_name="Bitcoin",
):
    """Cria um ativo monitorado para os testes."""

    return SimpleNamespace(
        user_id=user_id,
        chat_id=chat_id,
        symbol=symbol,
        asset_name=asset_name,
    )


def make_price_alert(
    symbol="BTCUSDT",
):
    """Cria um alerta de preço simulado."""

    return SimpleNamespace(
        symbol=symbol,
    )


def prepare_monitor_mocks(
    monkeypatch,
    tmp_path,
    watched_assets=None,
    active_alerts=None,
    price_error=None,
):
    """Prepara as dependências do monitor para os testes."""

    settings = SimpleNamespace(
        database_path=tmp_path / "test.db",
        binance_base_url="https://data-api.binance.vision",
        monitor_interval_seconds=60,
    )

    application = SimpleNamespace(
        bot_data={
            "settings": settings,
        },
        bot=SimpleNamespace(
            send_message=AsyncMock(),
        ),
    )

    if watched_assets is None:
        watched_assets = []

    if active_alerts is None:
        active_alerts = []

    get_current_price_mock = AsyncMock(
        return_value=Decimal("100")
    )

    if price_error is not None:
        get_current_price_mock.side_effect = price_error

    check_price_alerts_mock = AsyncMock()

    classification_mock = AsyncMock()

    monkeypatch.setattr(
        monitor,
        "get_all_watched_assets",
        lambda path: watched_assets,
    )

    monkeypatch.setattr(
        monitor,
        "get_all_active_price_alerts",
        lambda path: active_alerts,
    )

    monkeypatch.setattr(
        monitor,
        "get_current_price",
        get_current_price_mock,
    )

    monkeypatch.setattr(
        monitor,
        "check_price_alerts",
        check_price_alerts_mock,
    )

    monkeypatch.setattr(
        monitor,
        "process_classification_for_symbol",
        classification_mock,
    )

    return (
        application,
        get_current_price_mock,
        check_price_alerts_mock,
        classification_mock,
    )


def test_monitor_does_nothing_without_assets_or_alerts(
    monkeypatch,
    tmp_path,
):
    """Não realiza consultas quando não existem ativos."""

    (
        application,
        get_current_price_mock,
        check_price_alerts_mock,
        classification_mock,
    ) = prepare_monitor_mocks(
        monkeypatch,
        tmp_path,
    )

    asyncio.run(
        monitor.monitor_cycle(application)
    )

    get_current_price_mock.assert_not_awaited()
    check_price_alerts_mock.assert_not_awaited()
    classification_mock.assert_not_awaited()


def test_monitor_classifies_watched_asset(
    monkeypatch,
    tmp_path,
):
    """Um ativo cadastrado recebe análise inteligente."""

    asset = make_watched_asset()

    (
        application,
        get_current_price_mock,
        check_price_alerts_mock,
        classification_mock,
    ) = prepare_monitor_mocks(
        monkeypatch,
        tmp_path,
        watched_assets=[asset],
    )

    asyncio.run(
        monitor.monitor_cycle(application)
    )

    classification_mock.assert_awaited_once()

    kwargs = classification_mock.await_args.kwargs

    assert kwargs["symbol"] == "BTCUSDT"
    assert kwargs["users"] == [asset]

    # Sem alerta de preço, não precisamos consultar o ticker.
    get_current_price_mock.assert_not_awaited()
    check_price_alerts_mock.assert_not_awaited()


def test_monitor_checks_price_alert_and_classifies_asset(
    monkeypatch,
    tmp_path,
):
    """Ativos monitorados também podem possuir alertas de preço."""

    asset = make_watched_asset()

    price_alert = make_price_alert()

    (
        application,
        get_current_price_mock,
        check_price_alerts_mock,
        classification_mock,
    ) = prepare_monitor_mocks(
        monkeypatch,
        tmp_path,
        watched_assets=[asset],
        active_alerts=[price_alert],
    )

    asyncio.run(
        monitor.monitor_cycle(application)
    )

    get_current_price_mock.assert_awaited_once_with(
        symbol="BTCUSDT",
        base_url="https://data-api.binance.vision",
    )

    check_price_alerts_mock.assert_awaited_once()

    price_kwargs = check_price_alerts_mock.await_args.kwargs

    assert price_kwargs["symbol"] == "BTCUSDT"
    assert price_kwargs["current_price"] == Decimal("100")
    assert price_kwargs["active_alerts"] == [price_alert]

    classification_mock.assert_awaited_once()


def test_price_alert_without_watched_asset_does_not_classify(
    monkeypatch,
    tmp_path,
):
    """Um ativo com alerta de preço não entra no monitoramento inteligente."""

    price_alert = make_price_alert(
        symbol="BTCUSDT",
    )

    (
        application,
        get_current_price_mock,
        check_price_alerts_mock,
        classification_mock,
    ) = prepare_monitor_mocks(
        monkeypatch,
        tmp_path,
        active_alerts=[price_alert],
    )

    asyncio.run(
        monitor.monitor_cycle(application)
    )

    get_current_price_mock.assert_awaited_once()
    check_price_alerts_mock.assert_awaited_once()

    classification_mock.assert_not_awaited()


def test_classification_continues_when_price_query_fails(
    monkeypatch,
    tmp_path,
):
    """Uma falha na consulta de preço não impede a classificação."""

    asset = make_watched_asset()

    (
        application,
        get_current_price_mock,
        check_price_alerts_mock,
        classification_mock,
    ) = prepare_monitor_mocks(
        monkeypatch,
        tmp_path,
        watched_assets=[asset],
        active_alerts=[make_price_alert()],
        price_error=RuntimeError("Binance indisponível"),
    )

    asyncio.run(
        monitor.monitor_cycle(application)
    )

    get_current_price_mock.assert_awaited_once()

    check_price_alerts_mock.assert_not_awaited()

    classification_mock.assert_awaited_once()


def test_monitor_continues_after_classification_failure(
    monkeypatch,
    tmp_path,
):
    """Uma falha em um ativo não impede a análise dos demais."""

    bitcoin = make_watched_asset(
        user_id=123,
        chat_id=123,
        symbol="BTCUSDT",
        asset_name="Bitcoin",
    )

    ethereum = make_watched_asset(
        user_id=123,
        chat_id=123,
        symbol="ETHUSDT",
        asset_name="Ethereum",
    )

    (
        application,
        _,
        _,
        classification_mock,
    ) = prepare_monitor_mocks(
        monkeypatch,
        tmp_path,
        watched_assets=[
            bitcoin,
            ethereum,
        ],
    )

    classification_mock.side_effect = [
        RuntimeError("Falha simulada no Bitcoin"),
        None,
    ]

    asyncio.run(
        monitor.monitor_cycle(application)
    )

    assert classification_mock.await_count == 2

    analyzed_symbols = [
        call.kwargs["symbol"]
        for call in classification_mock.await_args_list
    ]

    assert analyzed_symbols == [
        "BTCUSDT",
        "ETHUSDT",
    ]


def test_same_asset_is_classified_once_for_multiple_users(
    monkeypatch,
    tmp_path,
):
    """A criptomoeda é analisada uma vez, mesmo com vários usuários."""

    user_one = make_watched_asset(
        user_id=123,
        chat_id=123,
    )

    user_two = make_watched_asset(
        user_id=456,
        chat_id=456,
    )

    (
        application,
        _,
        _,
        classification_mock,
    ) = prepare_monitor_mocks(
        monkeypatch,
        tmp_path,
        watched_assets=[
            user_one,
            user_two,
        ],
    )

    asyncio.run(
        monitor.monitor_cycle(application)
    )

    classification_mock.assert_awaited_once()

    kwargs = classification_mock.await_args.kwargs

    assert kwargs["symbol"] == "BTCUSDT"
    assert kwargs["users"] == [
        user_one,
        user_two,
    ]


def test_classification_continues_when_price_alert_processing_fails(
    monkeypatch,
    tmp_path,
):
    """Uma falha no processamento de preço não impede a classificação."""

    asset = make_watched_asset()

    (
        application,
        _,
        check_price_alerts_mock,
        classification_mock,
    ) = prepare_monitor_mocks(
        monkeypatch,
        tmp_path,
        watched_assets=[asset],
        active_alerts=[make_price_alert()],
    )

    check_price_alerts_mock.side_effect = RuntimeError(
        "Falha simulada no alerta de preço"
    )

    asyncio.run(
        monitor.monitor_cycle(application)
    )

    check_price_alerts_mock.assert_awaited_once()

    classification_mock.assert_awaited_once()



def test_cache_cleanup_removes_entries_older_than_retention(monkeypatch):
    calls = {}

    def fake_clear_expired_analysis_cache(database_path, older_than):
        calls["database_path"] = database_path
        calls["older_than"] = older_than
        return 3

    monkeypatch.setattr(
        monitor,
        "clear_expired_analysis_cache",
        fake_clear_expired_analysis_cache,
    )

    removed = monitor.cleanup_stale_analysis_cache(
        database_path="analysis.db",
        now=100000.0,
    )

    assert removed == 3
    assert calls["database_path"] == "analysis.db"
    assert calls["older_than"] == 100000.0 - monitor.CACHE_RETENTION_SECONDS
