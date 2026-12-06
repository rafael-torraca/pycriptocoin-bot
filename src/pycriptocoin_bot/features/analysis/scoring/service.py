from collections.abc import Mapping
from decimal import Decimal
from typing import Any

from pycriptocoin_bot.features.analysis.models import TimeframeAssessment
from pycriptocoin_bot.features.analysis.scoring.config import (
    COMPONENT_WEIGHTS,
    VOLUME_CONFIRMATION_MULTIPLIER,
)
from pycriptocoin_bot.features.analysis.scoring.structure import (
    calculate_structure_score,
)
from pycriptocoin_bot.features.analysis.scoring.momentum import (
    calculate_momentum_score,
)
from pycriptocoin_bot.features.analysis.scoring.rsi import calculate_rsi_score
from pycriptocoin_bot.features.analysis.scoring.price_change import (
    calculate_change_score,
)
from pycriptocoin_bot.features.analysis.scoring.common import (
    clamp,
    to_decimal,
)


def calculate_timeframe_assessment(
    interval: str,
    payload: Mapping[str, Any],
) -> TimeframeAssessment | None:
    """Calcula a pontuação de um único timeframe."""

    components = {
        "structure": calculate_structure_score(payload),
        "momentum": calculate_momentum_score(payload),
        "rsi": calculate_rsi_score(payload),
        "change": calculate_change_score(
            payload,
            interval,
        ),
    }

    available_components = {
        name: score
        for name, score in components.items()
        if score is not None
    }

    # Exige ao menos dois grupos de indicadores.
    if len(available_components) < 2:
        return None

    total_weight = sum(
        (
            COMPONENT_WEIGHTS[name]
            for name in available_components
        ),
        Decimal("0"),
    )

    weighted_score = sum(
        (
            score * COMPONENT_WEIGHTS[name]
            for name, score in available_components.items()
        ),
        Decimal("0"),
    )

    score = clamp(
        weighted_score / total_weight
    )

    volume_ratio = to_decimal(
        payload.get("volume_ratio")
    )

    change = to_decimal(
        payload.get("change_5_candles")
    )

    # O volume apenas confirma uma direção já identificada.
    volume_confirmed = (
        volume_ratio is not None
        and volume_ratio >= VOLUME_CONFIRMATION_MULTIPLIER
        and change is not None
        and (
            (score > 0 and change > 0)
            or
            (score < 0 and change < 0)
        )
    )

    return TimeframeAssessment(
        interval=interval,
        score=score,
        components=available_components,
        volume_confirmed=volume_confirmed,
    )


# ============================================================
# CLASSIFICAÇÃO CONSOLIDADA
# ============================================================
