from decimal import Decimal

def calculate_change_percent(
    closes: list[Decimal],
    periods: int = 5,
) -> Decimal | None:
    """Calcula a variação de N candles."""

    if periods < 1 or len(closes) < periods + 1:
        return None

    previous_price = closes[-periods - 1]
    current_price = closes[-1]

    if previous_price <= 0:
        return None

    return (
        (current_price - previous_price)
        / previous_price
    ) * Decimal("100")
