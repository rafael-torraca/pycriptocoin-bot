
from decimal import Decimal

import pytest

from pycriptocoin_bot.database.connection import (
    add_watched_asset,
    get_latest_snapshot,
    initialize_database,
    list_watched_assets,
    remove_watched_asset,
    save_market_snapshot,
)


@pytest.fixture
def database_path(tmp_path):
    """Cria um banco temporário para os testes."""

    path = tmp_path / "test_crypto.db"

    initialize_database(path)

    return path


def test_add_watched_asset(database_path):
    created = add_watched_asset(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
    )

    assert created is True


def test_prevent_duplicate_asset(database_path):
    first = add_watched_asset(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
    )

    second = add_watched_asset(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
    )

    assert first is True
    assert second is False


def test_list_watched_assets(database_path):
    add_watched_asset(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
    )

    assets = list_watched_assets(
        database_path,
        123,
        123,
    )

    assert len(assets) == 1
    assert assets[0].symbol == "BTCUSDT"
    assert assets[0].asset_name == "Bitcoin"


def test_remove_watched_asset(database_path):
    add_watched_asset(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
    )

    removed = remove_watched_asset(
        database_path,
        123,
        123,
        "BTCUSDT",
    )

    assert removed is True

    assets = list_watched_assets(
        database_path,
        123,
        123,
    )

    assert len(assets) == 0


def test_save_and_get_market_snapshot(database_path):
    save_market_snapshot(
        database_path,
        "BTCUSDT",
        Decimal("50000.00"),
        1000.0,
    )

    snapshot = get_latest_snapshot(
        database_path,
        "BTCUSDT",
    )

    assert snapshot == (Decimal("50000.00"), 1000.0)


def test_users_have_independent_watchlists(database_path):
    add_watched_asset(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
    )

    add_watched_asset(
        database_path,
        456,
        456,
        "ETHUSDT",
        "Ethereum",
    )

    user_one = list_watched_assets(
        database_path,
        123,
        123,
    )

    user_two = list_watched_assets(
        database_path,
        456,
        456,
    )

    assert len(user_one) == 1
    assert user_one[0].symbol == "BTCUSDT"

    assert len(user_two) == 1
    assert user_two[0].symbol == "ETHUSDT"
