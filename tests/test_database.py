import sqlite3

import pytest

from pycriptocoin_bot.infrastructure.persistence.backup import backup_database
from pycriptocoin_bot.infrastructure.persistence.connection import (
    add_watched_asset,
    initialize_database,
    list_watched_assets,
    remove_watched_asset,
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
    assert list_watched_assets(database_path, 123, 123) == []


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


def test_initialize_database_does_not_remove_existing_tables(tmp_path):
    path = tmp_path / "existing.db"

    with sqlite3.connect(path) as connection:
        connection.execute(
            "CREATE TABLE legacy_table (value TEXT)"
        )
        connection.execute(
            "INSERT INTO legacy_table (value) VALUES ('preservado')"
        )

    initialize_database(path)

    with sqlite3.connect(path) as connection:
        row = connection.execute(
            "SELECT value FROM legacy_table"
        ).fetchone()

        tables = {
            item[0]
            for item in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }

    assert row == ("preservado",)
    assert "watched_assets" in tables
    assert "price_alerts" in tables
    assert "legacy_table" in tables


def test_initialize_database_does_not_create_retired_tables(database_path):
    with sqlite3.connect(database_path) as connection:
        tables = {
            item[0]
            for item in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }

    assert "market_snapshots" not in tables
    assert "market_candles" not in tables
    assert "smart_signal_notifications" not in tables
    assert "trend_alerts" not in tables
    assert "trend_signal_states" not in tables
    assert "trend_signal_notifications" not in tables


def test_database_uses_wal_mode(database_path):
    with sqlite3.connect(database_path) as connection:
        mode = connection.execute(
            "PRAGMA journal_mode"
        ).fetchone()[0]

    assert mode.lower() == "wal"


def test_backup_database_preserves_data(database_path, tmp_path):
    add_watched_asset(
        database_path,
        123,
        123,
        "BTCUSDT",
        "Bitcoin",
    )
    backup_path = tmp_path / "backups" / "snapshot.db"

    backup_database(database_path, backup_path)

    with sqlite3.connect(backup_path) as connection:
        row = connection.execute(
            "SELECT symbol, asset_name FROM watched_assets"
        ).fetchone()
        integrity = connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

    assert row == ("BTCUSDT", "Bitcoin")
    assert integrity == "ok"


def test_backup_database_requires_existing_source(tmp_path):
    with pytest.raises(FileNotFoundError):
        backup_database(
            tmp_path / "missing.db",
            tmp_path / "backup.db",
        )


def test_backup_database_rejects_same_source_and_destination(database_path):
    with pytest.raises(ValueError):
        backup_database(database_path, database_path)
