import sqlite3
from datetime import datetime, timedelta, timezone
from os import utime
from types import SimpleNamespace

import pytest

from pycriptocoin_bot.infrastructure.persistence.backup_cli import (
    remove_expired_backups,
    run_backup,
)


def test_run_backup_creates_valid_snapshot_and_prunes_old_files(tmp_path):
    database_path = tmp_path / "crypto.db"
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir()

    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "CREATE TABLE sample (value TEXT)"
        )
        connection.execute(
            "INSERT INTO sample (value) VALUES ('preservado')"
        )

    now = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)
    old_backup = backup_dir / "crypto_alert_old.db"
    recent_backup = backup_dir / "crypto_alert_recent.db"
    unrelated_file = backup_dir / "manual_export.db"

    old_backup.write_bytes(b"backup antigo")
    recent_backup.write_bytes(b"backup recente")
    unrelated_file.write_bytes(b"arquivo fora do padrao")

    old_timestamp = (now - timedelta(days=20)).timestamp()
    recent_timestamp = (now - timedelta(days=2)).timestamp()
    utime(old_backup, (old_timestamp, old_timestamp))
    utime(recent_backup, (recent_timestamp, recent_timestamp))

    settings = SimpleNamespace(
        database_path=database_path,
        database_backup_dir=backup_dir,
        database_backup_retention_days=14,
    )

    backup_path, removed = run_backup(settings, now=now)

    assert backup_path.is_file()
    assert backup_path.name.startswith("crypto_alert_")
    assert removed == 1
    assert not old_backup.exists()
    assert recent_backup.exists()
    assert unrelated_file.exists()

    with sqlite3.connect(backup_path) as connection:
        row = connection.execute(
            "SELECT value FROM sample"
        ).fetchone()
        integrity = connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

    assert row == ("preservado",)
    assert integrity == "ok"


def test_remove_expired_backups_returns_zero_for_missing_directory(tmp_path):
    assert remove_expired_backups(
        tmp_path / "missing",
        retention_days=14,
    ) == 0


def test_remove_expired_backups_rejects_invalid_retention(tmp_path):
    with pytest.raises(ValueError, match="pelo menos 1 dia"):
        remove_expired_backups(
            tmp_path,
            retention_days=0,
        )
