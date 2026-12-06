from collections.abc import Mapping
from decimal import Decimal

from pycriptocoin_bot.features.analysis.scoring.common import clamp, to_decimal


def calculate_rsi_score(
    payload: Mapping[str, Any],
) -> Decimal | None:
    """
    Transforma o RSI em uma pontuação entre -1 e +1.

    RSI 50 = neutro.
    RSI 70 ou superior = pontuação positiva máxima.
    RSI 30 ou inferior = pontuação negativa máxima.

    RSI elevado não significa automaticamente reversão.
    Ele também pode acompanhar tendências fortes.
    """

    rsi = to_decimal(
        payload.get("rsi")
    )

    if rsi is None or not Decimal("0") <= rsi <= Decimal("100"):
        return None

    return clamp(
        (rsi - Decimal("50")) / Decimal("20")
    )


# ============================================================
# AVALIAÇÃO DA VARIAÇÃO DO PREÇO
# ============================================================
