from decimal import Decimal

from pycriptocoin_bot.features.analysis.models import MarketCandle


def calculate_volume_ratio(
    candles: list[MarketCandle],
    lookback: int = 20,
) -> Decimal | None:
    """Compara o último volume com a média dos candles anteriores."""

    if lookback < 1 or len(candles) < lookback + 1:
        return None

    previous_candles = candles[-lookback - 1:-1]

    average_volume = (
        sum(
            (
                candle.quote_volume
                for candle in previous_candles
            ),
            Decimal("0"),
        )
        / Decimal(lookback)
    )

    if average_volume <= 0:
        return None

    current_volume = candles[-1].quote_volume

    return current_volume / average_volume
