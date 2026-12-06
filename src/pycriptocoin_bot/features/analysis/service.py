"""Serviço de aplicação para executar a análise técnica de um ativo."""

from typing import Any

from pycriptocoin_bot.core.config import Settings
from pycriptocoin_bot.features.analysis.classification import (
    MarketClassification,
    classify_market,
)
from pycriptocoin_bot.features.analysis.multi_timeframe import (
    get_multi_timeframe_analysis,
)


async def analyze_asset(
    symbol: str,
    settings: Settings,
) -> tuple[dict[str, Any], MarketClassification]:
    """Obtém as análises dos seis períodos e classifica o mercado."""

    analyses = await get_multi_timeframe_analysis(
        symbol=symbol,
        settings=settings,
    )
    classification = classify_market(analyses)
    return analyses, classification
