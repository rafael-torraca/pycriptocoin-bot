from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import Any


def to_decimal(value: Any) -> Decimal | None:
    """Converte um valor em Decimal de maneira segura."""

    if value is None:
        return None

    try:
        result = (
            value
            if isinstance(value, Decimal)
            else Decimal(str(value))
        )

    except (
        InvalidOperation,
        TypeError,
        ValueError,
    ):
        return None

    if not result.is_finite():
        return None

    return result


def clamp(
    value: Decimal,
    minimum: Decimal = Decimal("-1"),
    maximum: Decimal = Decimal("1"),
) -> Decimal:
    """Limita um valor a um intervalo."""

    return max(
        minimum,
        min(maximum, value),
    )


def direction_to_score(
    direction: Any,
) -> Decimal | None:
    """Converte uma direção textual em pontuação."""

    directions = {
        "bullish": Decimal("1"),
        "bearish": Decimal("-1"),
        "neutral": Decimal("0"),
    }

    if not isinstance(direction, str):
        return None

    return directions.get(direction.lower())


def compare_values(
    first: Decimal | None,
    second: Decimal | None,
) -> Decimal | None:
    """Compara dois valores e retorna sua direção."""

    if first is None or second is None:
        return None

    if first > second:
        return Decimal("1")

    if first < second:
        return Decimal("-1")

    return Decimal("0")


def get_payload(
    analysis: Any,
) -> Mapping[str, Any] | None:
    """Extrai o payload de uma análise disponível."""

    if not isinstance(analysis, Mapping):
        return None

    payload = analysis.get("payload")

    if not isinstance(payload, Mapping):
        return None

    return payload


# ============================================================
# AVALIAÇÃO DAS EMAS
# ============================================================
