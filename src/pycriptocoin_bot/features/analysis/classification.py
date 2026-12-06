from collections.abc import Mapping
from decimal import Decimal
from typing import Any

from pycriptocoin_bot.features.analysis.models import (
    MarketClassification,
    TimeframeAssessment,
)
from pycriptocoin_bot.features.analysis.scoring.config import TIMEFRAME_WEIGHTS
from pycriptocoin_bot.features.analysis.scoring.common import clamp, get_payload
from pycriptocoin_bot.features.analysis.scoring.service import (
    calculate_timeframe_assessment,
)


ALL_TIMEFRAMES = (
    "1m",
    "5m",
    "15m",
    "1h",
    "4h",
    "1d",
)

CLASSIFICATION_LABELS = {
    "strong_bullish": "Forte tendência de alta",
    "bullish": "Tendência de alta",
    "early_recovery": "Recuperação inicial",
    "sideways": "Mercado lateralizado",
    "correction": "Correção",
    "bearish": "Tendência de baixa",
    "strong_bearish": "Forte tendência de baixa",
    "insufficient_data": "Dados insuficientes",
}


def determine_classification(
    market_score: Decimal,
    daily_score: Decimal,
    four_hour_score: Decimal,
    hourly_score: Decimal,
) -> tuple[str, str]:
    """
    Determina uma das sete classificações.

    A decisão considera tanto a pontuação geral quanto
    a relação entre os períodos principais.
    """

    # Recuperação:
    # O diário ainda não confirmou alta, mas 4h e 1h
    # já apresentam sinais consistentes de melhora.
    if (
        daily_score <= Decimal("0.15")
        and four_hour_score >= Decimal("0.20")
        and hourly_score >= Decimal("0.20")
        and market_score >= Decimal("-0.35")
    ):
        return (
            "early_recovery",
            "Os períodos de 4h e 1h mostram recuperação, "
            "mas o diário ainda não confirmou uma tendência de alta.",
        )

    # Correção:
    # O diário continua positivo, mas 4h e 1h apontam queda.
    if (
        daily_score >= Decimal("0.20")
        and four_hour_score <= Decimal("-0.20")
        and hourly_score <= Decimal("-0.10")
    ):
        return (
            "correction",
            "O período diário continua positivo, "
            "mas os períodos de 4h e 1h apresentam enfraquecimento.",
        )

    # Forte tendência de alta.
    if (
        market_score >= Decimal("0.65")
        and daily_score >= Decimal("0.35")
        and four_hour_score >= Decimal("0.30")
        and hourly_score >= Decimal("0.10")
    ):
        return (
            "strong_bullish",
            "Os períodos diário, 4h e 1h apresentam "
            "alinhamento comprador consistente.",
        )

    # Forte tendência de baixa.
    if (
        market_score <= Decimal("-0.65")
        and daily_score <= Decimal("-0.35")
        and four_hour_score <= Decimal("-0.30")
        and hourly_score <= Decimal("-0.10")
    ):
        return (
            "strong_bearish",
            "Os períodos diário, 4h e 1h apresentam "
            "alinhamento vendedor consistente.",
        )

    # Tendência de alta.
    if (
        market_score >= Decimal("0.25")
        and daily_score >= Decimal("0.10")
        and four_hour_score >= Decimal("0.10")
        and hourly_score >= Decimal("-0.10")
    ):
        return (
            "bullish",
            "Os períodos principais apresentam predominância compradora.",
        )

    # Tendência de baixa.
    if (
        market_score <= Decimal("-0.25")
        and daily_score <= Decimal("-0.10")
        and four_hour_score <= Decimal("-0.10")
        and hourly_score <= Decimal("0.10")
    ):
        return (
            "bearish",
            "Os períodos principais apresentam predominância vendedora.",
        )

    # Quando nenhuma condição direcional é satisfeita,
    # classificamos como mercado lateralizado.
    return (
        "sideways",
        "Não existe predominância direcional suficientemente "
        "consistente entre os períodos analisados.",
    )


# ============================================================
# FUNÇÃO PRINCIPAL
# ============================================================


def classify_market(
    analyses: Mapping[str, Any],
) -> MarketClassification:
    """
    Recebe as análises dos seis timeframes e determina
    a classificação geral do mercado.

    1d, 4h e 1h são obrigatórios para a classificação.
    15m é complementar.
    5m e 1m são apenas auxiliares.
    """

    assessments: dict[str, TimeframeAssessment] = {}

    # Avalia cada período disponível.
    for interval in ALL_TIMEFRAMES:

        payload = get_payload(
            analyses.get(interval)
        )

        if payload is None:
            continue

        assessment = calculate_timeframe_assessment(
            interval=interval,
            payload=payload,
        )

        if assessment is not None:
            assessments[interval] = assessment

    # Os períodos principais são necessários para evitar
    # uma classificação baseada em informações incompletas.
    required_timeframes = (
        "1d",
        "4h",
        "1h",
    )

    missing_timeframes = [
        interval
        for interval in required_timeframes
        if interval not in assessments
    ]

    if missing_timeframes:
        return MarketClassification(
            code="insufficient_data",
            label=CLASSIFICATION_LABELS["insufficient_data"],
            score=None,
            assessments=assessments,
            reason=(
                "Não foi possível analisar todos os períodos "
                "principais. Dados ausentes ou insuficientes: "
                + ", ".join(missing_timeframes)
                + "."
            ),
            available=False,
        )

    # Calcula a pontuação geral usando apenas os períodos
    # principais disponíveis.
    available_weight = sum(
        (
            weight
            for interval, weight in TIMEFRAME_WEIGHTS.items()
            if interval in assessments
        ),
        Decimal("0"),
    )

    weighted_score = sum(
        (
            assessments[interval].score * weight
            for interval, weight in TIMEFRAME_WEIGHTS.items()
            if interval in assessments
        ),
        Decimal("0"),
    )

    market_score = clamp(
        weighted_score / available_weight
    )

    daily_score = assessments["1d"].score
    four_hour_score = assessments["4h"].score
    hourly_score = assessments["1h"].score

    code, reason = determine_classification(
        market_score=market_score,
        daily_score=daily_score,
        four_hour_score=four_hour_score,
        hourly_score=hourly_score,
    )

    return MarketClassification(
        code=code,
        label=CLASSIFICATION_LABELS[code],
        score=market_score,
        assessments=assessments,
        reason=reason,
        available=True,
    )
