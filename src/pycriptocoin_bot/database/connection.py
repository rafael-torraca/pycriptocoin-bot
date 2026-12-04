
import json
import sqlite3
import time

from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from typing import Iterator

from pycriptocoin_bot.database.models import (
    MarketCandle,
    PriceAlert,
    TrendAlert,
    TrendSignalState,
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

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def initialize_database(db_path: Path) -> None:
    """Cria as tabelas necessárias para o projeto."""

    with database_connection(db_path) as connection:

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
            CREATE TABLE IF NOT EXISTS market_snapshots (
                symbol TEXT PRIMARY KEY,
                price TEXT NOT NULL,
                observed_at REAL NOT NULL
            )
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

        connection.execute("""
            CREATE TABLE IF NOT EXISTS market_candles (
                symbol TEXT NOT NULL,
                interval TEXT NOT NULL,
                open_time INTEGER NOT NULL,
                close_time INTEGER NOT NULL,
                open_price TEXT NOT NULL,
                high_price TEXT NOT NULL,
                low_price TEXT NOT NULL,
                close_price TEXT NOT NULL,
                quote_volume TEXT NOT NULL,

                PRIMARY KEY(symbol, interval, open_time)
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_market_candles_symbol_time
            ON market_candles(symbol, open_time)
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS smart_signal_notifications (
                user_id INTEGER NOT NULL,
                chat_id INTEGER NOT NULL,
                symbol TEXT NOT NULL,
                direction TEXT NOT NULL
                    CHECK(direction IN ('bullish', 'bearish')),
                last_sent_at REAL NOT NULL,

                PRIMARY KEY(
                    user_id,
                    chat_id,
                    symbol,
                    direction
                )
            )
        """)

        # --------------------------------------------------
        # ALERTAS INTELIGENTES DE TENDÊNCIA
        # --------------------------------------------------

        connection.execute("""
            CREATE TABLE IF NOT EXISTS trend_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                chat_id INTEGER NOT NULL,
                symbol TEXT NOT NULL,
                asset_name TEXT NOT NULL,

                direction TEXT NOT NULL
                    CHECK(direction IN ('bullish', 'bearish')),

                intervals TEXT NOT NULL,

                active INTEGER NOT NULL DEFAULT 1,

                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                UNIQUE(
                    user_id,
                    chat_id,
                    symbol,
                    direction
                )
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_trend_alerts_active_symbol
            ON trend_alerts(active, symbol)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_trend_alerts_user_chat
            ON trend_alerts(user_id, chat_id)
        """)

        # --------------------------------------------------
        # ESTADO DOS INDICADORES POR TIMEFRAME
        # --------------------------------------------------

        connection.execute("""
            CREATE TABLE IF NOT EXISTS trend_signal_states (
                symbol TEXT NOT NULL,
                interval TEXT NOT NULL,
                close_time INTEGER NOT NULL,

                rsi TEXT,

                ema_short TEXT,
                ema_medium TEXT,

                macd_line TEXT,
                macd_signal TEXT,

                updated_at REAL NOT NULL,

                PRIMARY KEY(symbol, interval)
            )
        """)

        # --------------------------------------------------
        # HISTÓRICO DE NOTIFICAÇÕES DE TENDÊNCIA
        # --------------------------------------------------

        connection.execute("""
            CREATE TABLE IF NOT EXISTS trend_signal_notifications (
                user_id INTEGER NOT NULL,
                chat_id INTEGER NOT NULL,
                symbol TEXT NOT NULL,
                interval TEXT NOT NULL,

                signal_type TEXT NOT NULL,

                direction TEXT NOT NULL
                    CHECK(direction IN ('bullish', 'bearish')),

                last_sent_at REAL NOT NULL,

                PRIMARY KEY(
                    user_id,
                    chat_id,
                    symbol,
                    interval,
                    signal_type,
                    direction
                )
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_trend_notifications_user_chat
            ON trend_signal_notifications(user_id, chat_id)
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
# SNAPSHOTS DE PREÇO
# ======================================================


def get_latest_snapshot(
    db_path: Path,
    symbol: str,
) -> tuple[Decimal, float] | None:
    """Obtém o último preço registrado de um ativo."""

    with database_connection(db_path) as connection:

        row = connection.execute(
            """
            SELECT price, observed_at
            FROM market_snapshots
            WHERE symbol = ?
            """,
            (symbol,),
        ).fetchone()

    if row is None:
        return None

    return (
        Decimal(row["price"]),
        float(row["observed_at"]),
    )


def save_market_snapshot(
    db_path: Path,
    symbol: str,
    price: Decimal,
    observed_at: float,
) -> None:
    """Salva ou atualiza o último preço observado."""

    with database_connection(db_path) as connection:

        connection.execute(
            """
            INSERT INTO market_snapshots (
                symbol,
                price,
                observed_at
            )
            VALUES (?, ?, ?)

            ON CONFLICT(symbol)
            DO UPDATE SET
                price = excluded.price,
                observed_at = excluded.observed_at
            """,
            (symbol, str(price), observed_at),
        )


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
# CANDLES DO MERCADO
# ======================================================


def save_market_candles(
    db_path: Path,
    symbol: str,
    candles: list[MarketCandle],
    retention_days: int = 7,
) -> None:
    """Armazena candles e elimina registros antigos."""

    if retention_days < 1:
        raise ValueError(
            "O período de retenção precisa ser positivo."
        )

    if not candles:
        return

    with database_connection(db_path) as connection:

        connection.executemany(
            """
            INSERT INTO market_candles (
                symbol,
                interval,
                open_time,
                close_time,
                open_price,
                high_price,
                low_price,
                close_price,
                quote_volume
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(symbol, interval, open_time)
            DO UPDATE SET
                close_time = excluded.close_time,
                open_price = excluded.open_price,
                high_price = excluded.high_price,
                low_price = excluded.low_price,
                close_price = excluded.close_price,
                quote_volume = excluded.quote_volume
            """,
            [
                (
                    symbol,
                    "1m",
                    candle.open_time,
                    candle.close_time,
                    str(candle.open_price),
                    str(candle.high_price),
                    str(candle.low_price),
                    str(candle.close_price),
                    str(candle.quote_volume),
                )
                for candle in candles
            ],
        )

        cutoff = (
            int(time.time() * 1000)
            - retention_days * 24 * 60 * 60 * 1000
        )

        connection.execute(
            """
            DELETE FROM market_candles
            WHERE open_time < ?
            """,
            (cutoff,),
        )


def get_recent_market_candles(
    db_path: Path,
    symbol: str,
    limit: int = 100,
) -> list[MarketCandle]:
    """Recupera candles em ordem cronológica."""

    if not 1 <= limit <= 10000:
        raise ValueError(
            "O limite precisa estar entre 1 e 10000."
        )

    with database_connection(db_path) as connection:

        rows = connection.execute(
            """
            SELECT
                open_time,
                close_time,
                open_price,
                high_price,
                low_price,
                close_price,
                quote_volume
            FROM market_candles
            WHERE symbol = ? AND interval = '1m'
            ORDER BY open_time DESC
            LIMIT ?
            """,
            (symbol, limit),
        ).fetchall()

    return [
        MarketCandle(
            open_time=row["open_time"],
            close_time=row["close_time"],
            open_price=Decimal(row["open_price"]),
            high_price=Decimal(row["high_price"]),
            low_price=Decimal(row["low_price"]),
            close_price=Decimal(row["close_price"]),
            quote_volume=Decimal(row["quote_volume"]),
        )
        for row in reversed(rows)
    ]


# ======================================================
# SINAIS INTELIGENTES EXISTENTES
# ======================================================


def get_smart_signal_last_sent(
    db_path: Path,
    user_id: int,
    chat_id: int,
    symbol: str,
    direction: str,
) -> float | None:
    """Obtém o último horário de envio de um sinal."""

    with database_connection(db_path) as connection:

        row = connection.execute(
            """
            SELECT last_sent_at
            FROM smart_signal_notifications
            WHERE user_id = ?
              AND chat_id = ?
              AND symbol = ?
              AND direction = ?
            """,
            (
                user_id,
                chat_id,
                symbol,
                direction,
            ),
        ).fetchone()

    if row is None:
        return None

    return float(row["last_sent_at"])


def save_smart_signal_notification(
    db_path: Path,
    user_id: int,
    chat_id: int,
    symbol: str,
    direction: str,
    sent_at: float,
) -> None:
    """Registra o envio de um sinal inteligente."""

    if direction not in ("bullish", "bearish"):
        raise ValueError("Direção de sinal inválida.")

    with database_connection(db_path) as connection:

        connection.execute(
            """
            INSERT INTO smart_signal_notifications (
                user_id,
                chat_id,
                symbol,
                direction,
                last_sent_at
            )
            VALUES (?, ?, ?, ?, ?)

            ON CONFLICT(
                user_id,
                chat_id,
                symbol,
                direction
            )
            DO UPDATE SET
                last_sent_at = excluded.last_sent_at
            """,
            (
                user_id,
                chat_id,
                symbol,
                direction,
                sent_at,
            ),
        )


# ======================================================
# ALERTAS DE TENDÊNCIA
# ======================================================


def trend_alert_from_row(
    row: sqlite3.Row,
) -> TrendAlert:
    """Converte uma linha SQLite em TrendAlert."""

    intervals_data = json.loads(row["intervals"])

    if not isinstance(intervals_data, list):
        intervals_data = []

    return TrendAlert(
        id=row["id"],
        user_id=row["user_id"],
        chat_id=row["chat_id"],
        symbol=row["symbol"],
        asset_name=row["asset_name"],
        direction=row["direction"],
        intervals=tuple(intervals_data),
        active=bool(row["active"]),
    )


def add_trend_alert(
    db_path: Path,
    user_id: int,
    chat_id: int,
    symbol: str,
    asset_name: str,
    direction: str,
    intervals: tuple[str, ...],
) -> int | None:
    """
    Cadastra uma assinatura de tendência.

    Retorna o ID criado ou None se já existir
    uma assinatura para usuário, ativo e direção.
    """

    if direction not in ("bullish", "bearish"):
        raise ValueError("Direção de tendência inválida.")

    if not intervals:
        raise ValueError("Informe pelo menos um timeframe.")

    normalized_intervals = tuple(dict.fromkeys(intervals))

    if any(not interval for interval in normalized_intervals):
        raise ValueError("Timeframe inválido.")

    serialized_intervals = json.dumps(
        normalized_intervals,
        ensure_ascii=False,
    )

    with database_connection(db_path) as connection:

        cursor = connection.execute(
            """
            INSERT OR IGNORE INTO trend_alerts (
                user_id,
                chat_id,
                symbol,
                asset_name,
                direction,
                intervals
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                chat_id,
                symbol,
                asset_name,
                direction,
                serialized_intervals,
            ),
        )

        if cursor.rowcount == 0:
            return None

        return int(cursor.lastrowid)


def list_trend_alerts(
    db_path: Path,
    user_id: int,
    chat_id: int,
) -> list[TrendAlert]:
    """Lista as assinaturas de tendência de um usuário."""

    with database_connection(db_path) as connection:

        rows = connection.execute(
            """
            SELECT *
            FROM trend_alerts
            WHERE user_id = ?
              AND chat_id = ?
            ORDER BY id
            """,
            (user_id, chat_id),
        ).fetchall()

    return [
        trend_alert_from_row(row)
        for row in rows
    ]


def get_all_active_trend_alerts(
    db_path: Path,
) -> list[TrendAlert]:
    """Obtém todas as assinaturas de tendência ativas."""

    with database_connection(db_path) as connection:

        rows = connection.execute(
            """
            SELECT *
            FROM trend_alerts
            WHERE active = 1
            ORDER BY symbol, id
            """
        ).fetchall()

    return [
        trend_alert_from_row(row)
        for row in rows
    ]


def remove_trend_alert(
    db_path: Path,
    user_id: int,
    chat_id: int,
    alert_id: int,
) -> bool:
    """Remove uma assinatura pertencente ao usuário."""

    with database_connection(db_path) as connection:

        cursor = connection.execute(
            """
            DELETE FROM trend_alerts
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


# ======================================================
# ESTADO DOS INDICADORES DE TENDÊNCIA
# ======================================================


def get_trend_signal_state(
    db_path: Path,
    symbol: str,
    interval: str,
) -> TrendSignalState | None:
    """Obtém o último estado processado de um timeframe."""

    with database_connection(db_path) as connection:

        row = connection.execute(
            """
            SELECT *
            FROM trend_signal_states
            WHERE symbol = ?
              AND interval = ?
            """,
            (
                symbol,
                interval,
            ),
        ).fetchone()

    if row is None:
        return None

    return TrendSignalState(
        symbol=row["symbol"],
        interval=row["interval"],
        close_time=row["close_time"],
        rsi=(
            Decimal(row["rsi"])
            if row["rsi"] is not None
            else None
        ),
        ema_short=(
            Decimal(row["ema_short"])
            if row["ema_short"] is not None
            else None
        ),
        ema_medium=(
            Decimal(row["ema_medium"])
            if row["ema_medium"] is not None
            else None
        ),
        macd_line=(
            Decimal(row["macd_line"])
            if row["macd_line"] is not None
            else None
        ),
        macd_signal=(
            Decimal(row["macd_signal"])
            if row["macd_signal"] is not None
            else None
        ),
    )


def save_trend_signal_state(
    db_path: Path,
    state: TrendSignalState,
) -> bool:
    """
    Registra o estado mais recente de um timeframe.

    A atualização só acontece quando o candle recebido
    é mais novo que o candle já registrado.
    """

    if state.close_time <= 0:
        raise ValueError(
            "O horário de fechamento precisa ser positivo."
        )

    with database_connection(db_path) as connection:

        cursor = connection.execute(
            """
            INSERT INTO trend_signal_states (
                symbol,
                interval,
                close_time,
                rsi,
                ema_short,
                ema_medium,
                macd_line,
                macd_signal,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(symbol, interval)
            DO UPDATE SET
                close_time = excluded.close_time,
                rsi = excluded.rsi,
                ema_short = excluded.ema_short,
                ema_medium = excluded.ema_medium,
                macd_line = excluded.macd_line,
                macd_signal = excluded.macd_signal,
                updated_at = excluded.updated_at

            WHERE excluded.close_time >
                trend_signal_states.close_time
            """,
            (
                state.symbol,
                state.interval,
                state.close_time,
                (
                    str(state.rsi)
                    if state.rsi is not None
                    else None
                ),
                (
                    str(state.ema_short)
                    if state.ema_short is not None
                    else None
                ),
                (
                    str(state.ema_medium)
                    if state.ema_medium is not None
                    else None
                ),
                (
                    str(state.macd_line)
                    if state.macd_line is not None
                    else None
                ),
                (
                    str(state.macd_signal)
                    if state.macd_signal is not None
                    else None
                ),
                time.time(),
            ),
        )

        return cursor.rowcount > 0


# ======================================================
# COOLDOWN DOS ALERTAS DE TENDÊNCIA
# ======================================================


def get_trend_signal_last_sent(
    db_path: Path,
    user_id: int,
    chat_id: int,
    symbol: str,
    interval: str,
    signal_type: str,
    direction: str,
) -> float | None:
    """Obtém o último envio de um sinal técnico específico."""

    with database_connection(db_path) as connection:

        row = connection.execute(
            """
            SELECT last_sent_at
            FROM trend_signal_notifications
            WHERE user_id = ?
              AND chat_id = ?
              AND symbol = ?
              AND interval = ?
              AND signal_type = ?
              AND direction = ?
            """,
            (
                user_id,
                chat_id,
                symbol,
                interval,
                signal_type,
                direction,
            ),
        ).fetchone()

    if row is None:
        return None

    return float(row["last_sent_at"])


def save_trend_signal_notification(
    db_path: Path,
    user_id: int,
    chat_id: int,
    symbol: str,
    interval: str,
    signal_type: str,
    direction: str,
    sent_at: float,
) -> None:
    """Registra o envio de uma notificação técnica."""

    if direction not in ("bullish", "bearish"):
        raise ValueError("Direção de sinal inválida.")

    with database_connection(db_path) as connection:

        connection.execute(
            """
            INSERT INTO trend_signal_notifications (
                user_id,
                chat_id,
                symbol,
                interval,
                signal_type,
                direction,
                last_sent_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(
                user_id,
                chat_id,
                symbol,
                interval,
                signal_type,
                direction
            )
            DO UPDATE SET
                last_sent_at = excluded.last_sent_at
            """,
            (
                user_id,
                chat_id,
                symbol,
                interval,
                signal_type,
                direction,
                sent_at,
            ),
        )
