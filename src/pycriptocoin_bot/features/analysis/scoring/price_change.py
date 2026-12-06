from collections.abc import Mapping
from decimal import Decimal

from pycriptocoin_bot.features.analysis.scoring.common import clamp, to_decimal
from pycriptocoin_bot.features.analysis.scoring.config import (
    CHANGE_REFERENCE_PERCENT,
)


def calculate_change_score(
    payload: Mapping[str, Any],
    interval: str,
) -> Decimal | None:
    """
    Normaliza a variação percentual dos últimos cinco candles.

    O limite de referência depende do timeframe.
    """

    change = to_decimal(
        payload.get("change_5_candles")
    )

    reference = CHANGE_REFERENCE_PERCENT.get(
        interval
    )

    if change is None or reference is None:
        return None

    return clamp(
        change / reference
    )


# ============================================================
# PONTUAÇÃO DE UM TIMEFRAME
# ============================================================
