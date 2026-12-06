from decimal import Decimal

def calculate_rsi(
    closes: list[Decimal],
    period: int = 14,
) -> Decimal | None:
    """Calcula o RSI utilizando suavização de Wilder."""

    if period < 2 or len(closes) < period + 1:
        return None

    changes = [
        closes[index] - closes[index - 1]
        for index in range(1, len(closes))
    ]

    gains = [
        max(change, Decimal("0"))
        for change in changes
    ]

    losses = [
        max(-change, Decimal("0"))
        for change in changes
    ]

    average_gain = (
        sum(gains[:period], Decimal("0"))
        / Decimal(period)
    )

    average_loss = (
        sum(losses[:period], Decimal("0"))
        / Decimal(period)
    )

    for index in range(period, len(changes)):
        average_gain = (
            average_gain * Decimal(period - 1)
            + gains[index]
        ) / Decimal(period)

        average_loss = (
            average_loss * Decimal(period - 1)
            + losses[index]
        ) / Decimal(period)

    if average_gain == 0 and average_loss == 0:
        return Decimal("50")

    if average_loss == 0:
        return Decimal("100")

    relative_strength = average_gain / average_loss

    return (
        Decimal("100")
        - Decimal("100")
        / (Decimal("1") + relative_strength)
    )
