from decimal import Decimal

def calculate_ema_series(
    values: list[Decimal],
    period: int,
) -> list[Decimal | None]:
    """
    Calcula uma série de EMA utilizando a média simples
    dos primeiros períodos como valor inicial.

    Os valores iniciais sem histórico suficiente são None.
    """

    if period < 1:
        raise ValueError(
            "O período da EMA precisa ser positivo."
        )

    result: list[Decimal | None] = [
        None for _ in values
    ]

    if len(values) < period:
        return result

    # Inicialização com SMA.
    ema = (
        sum(values[:period], Decimal("0"))
        / Decimal(period)
    )

    result[period - 1] = ema

    # Fator de suavização.
    multiplier = (
        Decimal("2")
        / Decimal(period + 1)
    )

    for index in range(period, len(values)):
        ema = (
            (values[index] - ema) * multiplier
            + ema
        )

        result[index] = ema

    return result

def calculate_ema(
    values: list[Decimal],
    period: int,
) -> Decimal | None:
    """Retorna o último valor da EMA."""

    series = calculate_ema_series(
        values,
        period,
    )

    return series[-1] if series else None

def detect_ema_cross(
    closes: list[Decimal],
    short_period: int = 9,
    medium_period: int = 21,
) -> str | None:
    """Detecta cruzamentos recentes entre duas EMAs."""

    if not 1 <= short_period < medium_period:
        raise ValueError(
            "Os períodos das EMAs são inválidos."
        )

    short_series = calculate_ema_series(
        closes,
        short_period,
    )

    medium_series = calculate_ema_series(
        closes,
        medium_period,
    )

    if len(closes) < medium_period + 1:
        return None

    previous_short = short_series[-2]
    previous_medium = medium_series[-2]

    current_short = short_series[-1]
    current_medium = medium_series[-1]

    if any(
        value is None
        for value in (
            previous_short,
            previous_medium,
            current_short,
            current_medium,
        )
    ):
        return None

    if (
        previous_short <= previous_medium
        and current_short > current_medium
    ):
        return "bullish"

    if (
        previous_short >= previous_medium
        and current_short < current_medium
    ):
        return "bearish"

    return None
