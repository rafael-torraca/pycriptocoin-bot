from collections.abc import Mapping
from decimal import Decimal

from pycriptocoin_bot.features.analysis.scoring.common import (
    compare_values,
    direction_to_score,
    to_decimal,
)


def calculate_momentum_score(
    payload: Mapping[str, Any],
) -> Decimal | None:
    """
    Avalia o momentum do MACD.

    O momentum tem maior peso que a posição em relação
    à linha zero.
    """

    momentum = direction_to_score(
        payload.get(
            "macd_momentum",
            payload.get("macd_trend"),
        )
    )

    macd_line = to_decimal(
        payload.get("macd_line")
    )

    macd_signal = to_decimal(
        payload.get("macd_signal")
    )

    # Calcula o momentum caso falte o campo textual.
    if momentum is None:
        momentum = compare_values(
            macd_line,
            macd_signal,
        )

    position = None

    position_value = payload.get("macd_position")

    if isinstance(position_value, str):
        positions = {
            "above_zero": Decimal("1"),
            "below_zero": Decimal("-1"),
            "at_zero": Decimal("0"),
        }

        position = positions.get(
            position_value.lower()
        )

    # Recupera a posição diretamente pelo MACD.
    if position is None and macd_line is not None:

        if macd_line > 0:
            position = Decimal("1")

        elif macd_line < 0:
            position = Decimal("-1")

        else:
            position = Decimal("0")

    if momentum is None and position is None:
        return None

    if momentum is None:
        return position

    if position is None:
        return momentum

    return (
        momentum * Decimal("2")
        + position
    ) / Decimal("3")


# ============================================================
# AVALIAÇÃO DO RSI
# ============================================================
