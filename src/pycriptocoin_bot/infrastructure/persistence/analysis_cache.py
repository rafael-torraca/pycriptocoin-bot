
import json
import time
from pathlib import Path
from typing import Any

from pycriptocoin_bot.infrastructure.persistence.connection import database_connection


def initialize_analysis_cache(db_path: Path) -> None:
    """Cria a tabela de cache das análises por timeframe."""

    with database_connection(db_path) as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS timeframe_analysis_cache (
                symbol TEXT NOT NULL,
                interval TEXT NOT NULL,
                payload TEXT NOT NULL,
                cached_at REAL NOT NULL,

                PRIMARY KEY(symbol, interval)
            )
        """)


def get_cached_analysis(
    db_path: Path,
    symbol: str,
    interval: str,
    ttl_seconds: int,
    now: float | None = None,
) -> dict[str, Any] | None:
    """Obtém uma análise armazenada se ainda estiver válida."""

    current_time = time.time() if now is None else now

    with database_connection(db_path) as connection:

        row = connection.execute(
            """
            SELECT payload, cached_at
            FROM timeframe_analysis_cache
            WHERE symbol = ? AND interval = ?
            """,
            (symbol, interval),
        ).fetchone()

    if row is None:
        return None

    cached_at = float(row["cached_at"])

    age_seconds = current_time - cached_at

    if age_seconds < 0 or age_seconds >= ttl_seconds:
        return None

    try:
        payload = json.loads(row["payload"])
    except (json.JSONDecodeError, TypeError):
        return None

    if not isinstance(payload, dict):
        return None

    return {
        "payload": payload,
        "cached_at": cached_at,
        "age_seconds": age_seconds,
        "cached": True,
    }


def save_cached_analysis(
    db_path: Path,
    symbol: str,
    interval: str,
    payload: dict[str, Any],
    cached_at: float | None = None,
) -> None:
    """Salva ou atualiza uma análise no cache."""

    timestamp = (
        time.time()
        if cached_at is None
        else cached_at
    )

    serialized_payload = json.dumps(
        payload,
        ensure_ascii=False,
    )

    with database_connection(db_path) as connection:

        connection.execute(
            """
            INSERT INTO timeframe_analysis_cache (
                symbol,
                interval,
                payload,
                cached_at
            )
            VALUES (?, ?, ?, ?)

            ON CONFLICT(symbol, interval)
            DO UPDATE SET
                payload = excluded.payload,
                cached_at = excluded.cached_at
            """,
            (
                symbol,
                interval,
                serialized_payload,
                timestamp,
            ),
        )


def clear_expired_analysis_cache(
    db_path: Path,
    older_than: float,
) -> int:
    """Remove análises antigas do cache."""

    with database_connection(db_path) as connection:

        cursor = connection.execute(
            """
            DELETE FROM timeframe_analysis_cache
            WHERE cached_at < ?
            """,
            (older_than,),
        )

        return cursor.rowcount
