import sqlite3

from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from typing import Iterator

from pycriptocoin_bot.infrastructure.persistence.models import (
    PriceAlert,
    WatchedAsset,
)


@contextmanager
def database_connection(
    db_path: Path,
) -> Iterator[sqlite3.Connection]:
    """Abre e gerencia uma conexão SQLite."""

    db_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    connection = sqlite3.connect(
        db_path,
        timeout=10,
    )

    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 10000")
    connection.execute("PRAGMA foreign_keys = ON")

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def initialize_database(db_path: Path) -> None:
    """
    Cria somente as tabelas utilizadas atualmente.

    Tabelas antigas que já existam no arquivo SQLite permanecem intactas.
    Esta função não executa DROP TABLE nem apaga registros.
    """

    with database_connection(db_path) as connection:
        # WAL melhora a convivência entre leitores e o escritor do monitor.
        # O SQLite mantém a recuperação transacional após encerramento abrupto.
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA synchronous = NORMAL")

        connection.execute("""
            CREATE TABLE IF NOT EXISTS watched_assets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                chat_id INTEGER NOT NULL,
                symbol TEXT NOT NULL,
                asset_name TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                UNIQUE(user_id, chat_id, symbol)
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_watched_assets_symbol
            ON watched_assets(symbol)
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS price_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                chat_id INTEGER NOT NULL,
                symbol TEXT NOT NULL,
                asset_name TEXT NOT NULL,
                target_price TEXT NOT NULL,
                direction TEXT NOT NULL
                    CHECK(direction IN ('above', 'below')),
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                triggered_at REAL
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_price_alerts_active_symbol
            ON price_alerts(active, symbol)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_price_alerts_user_chat
            ON price_alerts(user_id, chat_id)
        """)


# ======================================================
# CRIPTOMOEDAS MONITORADAS
# ======================================================


def add_watched_asset(
    db_path: Path,
    user_id: int,
    chat_id: int,
    symbol: str,
    asset_name: str,
) -> bool:
    """Cadastra uma criptomoeda para um usuário."""

    with database_connection(db_path) as connection:

        cursor = connection.execute(
            """
            INSERT OR IGNORE INTO watched_assets (
                user_id,
                chat_id,
                symbol,
                asset_name
            )
            VALUES (?, ?, ?, ?)
            """,
            (user_id, chat_id, symbol, asset_name),
        )

        return cursor.rowcount == 1


def list_watched_assets(
    db_path: Path,
    user_id: int,
    chat_id: int,
) -> list[WatchedAsset]:
    """Lista as criptomoedas cadastradas pelo usuário."""

    with database_connection(db_path) as connection:

        rows = connection.execute(
            """
            SELECT user_id, chat_id, symbol, asset_name
            FROM watched_assets
            WHERE user_id = ? AND chat_id = ?
            ORDER BY asset_name
            """,
            (user_id, chat_id),
        ).fetchall()

    return [
        WatchedAsset(
            user_id=row["user_id"],
            chat_id=row["chat_id"],
            symbol=row["symbol"],
            asset_name=row["asset_name"],
        )
        for row in rows
    ]


def get_all_watched_assets(
    db_path: Path,
) -> list[WatchedAsset]:
    """Obtém todas as moedas monitoradas pelos usuários."""

    with database_connection(db_path) as connection:

        rows = connection.execute(
            """
            SELECT user_id, chat_id, symbol, asset_name
            FROM watched_assets
            ORDER BY symbol
            """
        ).fetchall()

    return [
        WatchedAsset(
            user_id=row["user_id"],
            chat_id=row["chat_id"],
            symbol=row["symbol"],
            asset_name=row["asset_name"],
        )
        for row in rows
    ]


def remove_watched_asset(
    db_path: Path,
    user_id: int,
    chat_id: int,
    symbol: str,
) -> bool:
    """Remove uma criptomoeda do monitoramento."""

    with database_connection(db_path) as connection:

        cursor = connection.execute(
            """
            DELETE FROM watched_assets
            WHERE user_id = ?
              AND chat_id = ?
              AND symbol = ?
            """,
            (user_id, chat_id, symbol),
        )

        return cursor.rowcount > 0


# ======================================================


# ======================================================
# ALERTAS DE PREÇO
# ======================================================


def add_price_alert(
    db_path: Path,
    user_id: int,
    chat_id: int,
    symbol: str,
    asset_name: str,
    target_price: Decimal,
    direction: str,
) -> int:
    """Cadastra um alerta e retorna seu ID."""

    if direction not in ("above", "below"):
        raise ValueError("Direção de alerta inválida.")

    with database_connection(db_path) as connection:

        cursor = connection.execute(
            """
            INSERT INTO price_alerts (
                user_id,
                chat_id,
                symbol,
                asset_name,
                target_price,
                direction
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                chat_id,
                symbol,
                asset_name,
                str(target_price),
                direction,
            ),
        )

        return int(cursor.lastrowid)


def list_price_alerts(
    db_path: Path,
    user_id: int,
    chat_id: int,
) -> list[PriceAlert]:
    """Lista todos os alertas de um usuário."""

    with database_connection(db_path) as connection:

        rows = connection.execute(
            """
            SELECT *
            FROM price_alerts
            WHERE user_id = ? AND chat_id = ?
            ORDER BY id
            """,
            (user_id, chat_id),
        ).fetchall()

    return [
        PriceAlert(
            id=row["id"],
            user_id=row["user_id"],
            chat_id=row["chat_id"],
            symbol=row["symbol"],
            asset_name=row["asset_name"],
            target_price=Decimal(row["target_price"]),
            direction=row["direction"],
            active=bool(row["active"]),
            triggered_at=row["triggered_at"],
        )
        for row in rows
    ]


def get_all_active_price_alerts(
    db_path: Path,
) -> list[PriceAlert]:
    """Obtém todos os alertas ainda ativos."""

    with database_connection(db_path) as connection:

        rows = connection.execute(
            """
            SELECT *
            FROM price_alerts
            WHERE active = 1
            ORDER BY symbol, id
            """
        ).fetchall()

    return [
        PriceAlert(
            id=row["id"],
            user_id=row["user_id"],
            chat_id=row["chat_id"],
            symbol=row["symbol"],
            asset_name=row["asset_name"],
            target_price=Decimal(row["target_price"]),
            direction=row["direction"],
            active=bool(row["active"]),
            triggered_at=row["triggered_at"],
        )
        for row in rows
    ]


def mark_price_alert_triggered(
    db_path: Path,
    alert_id: int,
    triggered_at: float,
) -> bool:
    """Desativa um alerta depois do disparo."""

    with database_connection(db_path) as connection:

        cursor = connection.execute(
            """
            UPDATE price_alerts
            SET active = 0,
                triggered_at = ?
            WHERE id = ? AND active = 1
            """,
            (triggered_at, alert_id),
        )

        return cursor.rowcount > 0


def remove_price_alert(
    db_path: Path,
    user_id: int,
    chat_id: int,
    alert_id: int,
) -> bool:
    """Exclui um alerta pertencente ao usuário."""

    with database_connection(db_path) as connection:

        cursor = connection.execute(
            """
            DELETE FROM price_alerts
            WHERE id = ?
              AND user_id = ?
              AND chat_id = ?
            """,
            (
                alert_id,
                user_id,
                chat_id,
            ),
        )

        return cursor.rowcount > 0


def reactivate_price_alert(
    db_path: Path,
    user_id: int,
    chat_id: int,
    alert_id: int,
) -> bool:
    """Reativa um alerta previamente disparado."""

    with database_connection(db_path) as connection:

        cursor = connection.execute(
            """
            UPDATE price_alerts
            SET active = 1,
                triggered_at = NULL
            WHERE id = ?
              AND user_id = ?
              AND chat_id = ?
              AND active = 0
            """,
            # A consulta possui exatamente três parâmetros.
            (alert_id, user_id, chat_id),
        )

        return cursor.rowcount > 0


# ======================================================
