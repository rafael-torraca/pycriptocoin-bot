from collections.abc import Mapping
from decimal import Decimal

from pycriptocoin_bot.features.analysis.scoring.common import (
    compare_values,
    direction_to_score,
    to_decimal,
)


def calculate_structure_score(
    payload: Mapping[str, Any],
) -> Decimal | None:
    """
    Avalia a estrutura da tendência.

    Considera:
        - EMA curta em relação à EMA intermediária.
        - Preço em relação à EMA longa.
    """

    short_score = direction_to_score(
        payload.get("short_trend")
    )

    # Recupera a direção caso o campo não esteja disponível.
    if short_score is None:
        short_score = compare_values(
            to_decimal(payload.get("ema_short")),
            to_decimal(payload.get("ema_medium")),
        )

    long_score = direction_to_score(
        payload.get("long_trend")
    )

    # Recupera a direção pelo preço e EMA longa.
    if long_score is None:
        long_score = compare_values(
            to_decimal(payload.get("close_price")),
            to_decimal(payload.get("ema_long")),
        )

    available_scores = [
        score
        for score in (
            short_score,
            long_score,
        )
        if score is not None
    ]

    if not available_scores:
        return None

    return sum(
        available_scores,
        Decimal("0"),
    ) / Decimal(len(available_scores))


# ============================================================
# AVALIAÇÃO DO MACD
# ============================================================
