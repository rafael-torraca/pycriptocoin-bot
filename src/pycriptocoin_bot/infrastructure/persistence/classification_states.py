
import time

from pathlib import Path

from pycriptocoin_bot.infrastructure.persistence.connection import (
    database_connection,
)

from pycriptocoin_bot.infrastructure.persistence.models import (
    MarketClassificationState,
)


VALID_CLASSIFICATIONS = {
    "strong_bullish",
    "bullish",
    "early_recovery",
    "sideways",
    "correction",
    "bearish",
    "strong_bearish",
}


def row_to_state(
    row,
) -> MarketClassificationState:
    """Converte um registro SQLite em estado de classificação."""

    return MarketClassificationState(
        symbol=row["symbol"],
        confirmed_code=row["confirmed_code"],
        candidate_code=row["candidate_code"],
        candidate_count=row["candidate_count"],
        last_evaluated_close_time=row[
            "last_evaluated_close_time"
        ],
        updated_at=float(row["updated_at"]),
    )


def initialize_classification_state_table(
    db_path: Path,
) -> None:
    """Cria a tabela de persistência das classificações."""

    with database_connection(db_path) as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS market_classification_states (
                symbol TEXT PRIMARY KEY,

                confirmed_code TEXT NOT NULL
                    CHECK(confirmed_code IN (
                        'strong_bullish',
                        'bullish',
                        'early_recovery',
                        'sideways',
                        'correction',
                        'bearish',
                        'strong_bearish'
                    )),

                candidate_code TEXT
                    CHECK(
                        candidate_code IS NULL
                        OR candidate_code IN (
                            'strong_bullish',
                            'bullish',
                            'early_recovery',
                            'sideways',
                            'correction',
                            'bearish',
                            'strong_bearish'
                        )
                    ),

                candidate_count INTEGER NOT NULL DEFAULT 0
                    CHECK(candidate_count >= 0),

                last_evaluated_close_time INTEGER NOT NULL,

                updated_at REAL NOT NULL
            )
        """)


def get_classification_state(
    db_path: Path,
    symbol: str,
) -> MarketClassificationState | None:
    """Obtém a classificação armazenada de uma criptomoeda."""

    with database_connection(db_path) as connection:

        row = connection.execute(
            """
            SELECT *
            FROM market_classification_states
            WHERE symbol = ?
            """,
            (symbol,),
        ).fetchone()

    if row is None:
        return None

    return row_to_state(row)


def register_classification_evaluation(
    db_path: Path,
    symbol: str,
    classification_code: str,
    close_time: int,
    required_confirmations: int = 2,
) -> tuple[MarketClassificationState, bool]:
    """
    Registra uma avaliação de classificação.

    Primeira avaliação:
        Estabelece a classificação inicial sem notificação.

    Nova classificação:
        Registra uma candidata e exige confirmações
        em candles diferentes.

    Confirmação:
        Atualiza a classificação principal quando o número
        de confirmações consecutivas é atingido.

    Retorna:
        (estado_atual, classificacao_alterada)
    """

    if not symbol:
        raise ValueError(
            "O símbolo da criptomoeda não pode estar vazio."
        )

    if classification_code not in VALID_CLASSIFICATIONS:
        raise ValueError(
            "Classificação de mercado inválida."
        )

    if close_time <= 0:
        raise ValueError(
            "O horário de fechamento precisa ser positivo."
        )

    if required_confirmations < 1:
        raise ValueError(
            "O número de confirmações precisa ser positivo."
        )

    now = time.time()

    with database_connection(db_path) as connection:

        row = connection.execute(
            """
            SELECT *
            FROM market_classification_states
            WHERE symbol = ?
            """,
            (symbol,),
        ).fetchone()

        # ------------------------------------------------
        # PRIMEIRA AVALIAÇÃO
        # ------------------------------------------------

        if row is None:

            connection.execute(
                """
                INSERT INTO market_classification_states (
                    symbol,
                    confirmed_code,
                    candidate_code,
                    candidate_count,
                    last_evaluated_close_time,
                    updated_at
                )
                VALUES (?, ?, NULL, 0, ?, ?)
                """,
                (
                    symbol,
                    classification_code,
                    close_time,
                    now,
                ),
            )

            created_row = connection.execute(
                """
                SELECT *
                FROM market_classification_states
                WHERE symbol = ?
                """,
                (symbol,),
            ).fetchone()

            return row_to_state(created_row), False

        current_state = row_to_state(row)

        # ------------------------------------------------
        # PROTEÇÃO CONTRA CANDLES REPETIDOS OU ANTIGOS
        # ------------------------------------------------

        if close_time <= current_state.last_evaluated_close_time:
            return current_state, False

        # ------------------------------------------------
        # A CLASSIFICAÇÃO CONTINUA IGUAL
        # ------------------------------------------------

        if classification_code == current_state.confirmed_code:

            candidate_code = None
            candidate_count = 0
            confirmed_code = current_state.confirmed_code
            changed = False

        # ------------------------------------------------
        # A CANDIDATA CONTINUA A MESMA
        # ------------------------------------------------

        elif classification_code == current_state.candidate_code:

            candidate_count = (
                current_state.candidate_count + 1
            )

            if candidate_count >= required_confirmations:

                confirmed_code = classification_code
                candidate_code = None
                candidate_count = 0
                changed = True

            else:

                confirmed_code = current_state.confirmed_code
                candidate_code = classification_code
                changed = False

        # ------------------------------------------------
        # UMA NOVA CANDIDATA FOI IDENTIFICADA
        # ------------------------------------------------

        else:

            confirmed_code = current_state.confirmed_code
            candidate_code = classification_code
            candidate_count = 1
            changed = False

        # ------------------------------------------------
        # ATUALIZAÇÃO DO BANCO
        # ------------------------------------------------

        connection.execute(
            """
            UPDATE market_classification_states
            SET confirmed_code = ?,
                candidate_code = ?,
                candidate_count = ?,
                last_evaluated_close_time = ?,
                updated_at = ?
            WHERE symbol = ?
            """,
            (
                confirmed_code,
                candidate_code,
                candidate_count,
                close_time,
                now,
                symbol,
            ),
        )

        updated_row = connection.execute(
            """
            SELECT *
            FROM market_classification_states
            WHERE symbol = ?
            """,
            (symbol,),
        ).fetchone()

        return row_to_state(updated_row), changed
