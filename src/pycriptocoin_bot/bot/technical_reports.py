"""Serviços compartilhados para análise e formatação dos relatórios técnicos."""

from decimal import Decimal, InvalidOperation
from typing import Any

from pycriptocoin_bot.core.config import Settings
from pycriptocoin_bot.market.classification import (
    MarketClassification,
    classify_market,
)
from pycriptocoin_bot.market.multi_timeframe import get_multi_timeframe_analysis


def format_technical_value(
    value,
    decimal_places: int = 2,
) -> str:
    """Formata valores técnicos com casas decimais fixas."""

    if value is None:
        return "Indisponível"

    try:
        number = Decimal(str(value))

        if not number.is_finite():
            return "Indisponível"

        if decimal_places < 0:
            return "Indisponível"

    except (InvalidOperation, ValueError, TypeError):
        return "Indisponível"

    formatted = f"{number:,.{decimal_places}f}"

    return (
        formatted
        .replace(",", "X")
        .replace(".", ",")
        .replace("X", ".")
    )


def format_trend_direction(
    direction: str | None,
) -> str:
    """Traduz a direção de uma tendência."""

    labels = {
        "bullish": "Alta",
        "bearish": "Baixa",
        "neutral": "Neutra",
    }

    return labels.get(
        direction,
        "Indisponível",
    )


def format_macd_position(
    position: str | None,
) -> str:
    """Traduz a posição do MACD em relação à linha zero."""

    labels = {
        "above_zero": "Acima de zero",
        "below_zero": "Abaixo de zero",
        "at_zero": "Na linha zero",
    }

    return labels.get(
        position,
        "Indisponível",
    )


def format_ema_cross(
    cross: str | None,
) -> str:
    """Traduz o último cruzamento das EMAs."""

    labels = {
        "bullish": "Cruzamento de alta recente",
        "bearish": "Cruzamento de baixa recente",
    }

    return labels.get(
        cross,
        "Nenhum cruzamento recente",
    )


# ============================================================
# RELATÓRIO TÉCNICO POR TIMEFRAME
# ============================================================

TIMEFRAME_REPORT_ORDER = (
    "1d",
    "4h",
    "1h",
    "15m",
    "5m",
    "1m",
)


TIMEFRAME_REPORT_LABELS = {
    "1d": "📊 <b>DIÁRIO — 1d (40% da pontuação)</b>",
    "4h": "📊 <b>4 HORAS — 4h (35% da pontuação)</b>",
    "1h": "📊 <b>1 HORA — 1h (20% da pontuação)</b>",
    "15m": "📊 <b>15 MINUTOS — 15m (5% da pontuação)</b>",
    "5m": "📊 <b>5 MINUTOS — 5m (auxiliar)</b>",
    "1m": "📊 <b>1 MINUTO — 1m (auxiliar)</b>",
}


def format_timeframe_report(
    interval: str,
    result,
    settings,
) -> str:
    """
    Monta os indicadores de um timeframe.

    Cada indicador é apresentado em sua própria linha.
    A interpretação individual foi removida: haverá somente
    uma interpretação geral ao final do relatório.
    """

    heading = TIMEFRAME_REPORT_LABELS.get(
        interval,
        interval,
    )

    if isinstance(result, Exception):
        return (
            f"{heading}\n\n"
            "⚠️ Dados indisponíveis para este período."
        )

    if not isinstance(result, dict):
        return (
            f"{heading}\n\n"
            "⚠️ Dados indisponíveis para este período."
        )

    payload = result.get("payload")

    if not isinstance(payload, dict):
        return (
            f"{heading}\n\n"
            "⚠️ Dados indisponíveis para este período."
        )

    # --------------------------------------------------------
    # EMAs
    # --------------------------------------------------------

    ema_short = format_technical_value(
        payload.get("ema_short"),
        decimal_places=2,
    )

    ema_medium = format_technical_value(
        payload.get("ema_medium"),
        decimal_places=2,
    )

    ema_long = format_technical_value(
        payload.get("ema_long"),
        decimal_places=2,
    )

    short_trend = format_trend_direction(
        payload.get("short_trend")
    )

    long_trend = format_trend_direction(
        payload.get("long_trend")
    )

    # --------------------------------------------------------
    # MACD
    # --------------------------------------------------------

    macd_line = format_technical_value(
        payload.get("macd_line"),
        decimal_places=4,
    )

    macd_signal = format_technical_value(
        payload.get("macd_signal"),
        decimal_places=4,
    )

    macd_histogram = format_technical_value(
        payload.get("macd_histogram"),
        decimal_places=4,
    )

    macd_momentum = format_trend_direction(
        payload.get(
            "macd_momentum",
            payload.get("macd_trend"),
        )
    )

    macd_position = format_macd_position(
        payload.get("macd_position")
    )

    # --------------------------------------------------------
    # RSI, VOLUME E VARIAÇÃO
    # --------------------------------------------------------

    rsi = format_technical_value(
        payload.get("rsi"),
        decimal_places=2,
    )

    volume_ratio = format_technical_value(
        payload.get("volume_ratio"),
        decimal_places=2,
    )

    change = format_technical_value(
        payload.get("change_5_candles"),
        decimal_places=2,
    )

    if change != "Indisponível" and not change.startswith("-"):
        change = f"+{change}"

    # --------------------------------------------------------
    # CRUZAMENTO DAS EMAs
    # --------------------------------------------------------

    ema_cross = format_ema_cross(
        payload.get("ema_cross")
    )

    # --------------------------------------------------------
    # RELATÓRIO FORMATADO
    # --------------------------------------------------------

    return (
        f"{heading}\n\n"

        f"📈 EMA {settings.technical_ema_short_period}: "
        f"{ema_short}\n"

        f"📈 EMA {settings.technical_ema_medium_period}: "
        f"{ema_medium}\n"

        f"📉 EMA {settings.technical_ema_long_period}: "
        f"{ema_long}\n"

        f"🔎 EMA {settings.technical_ema_short_period} x "
        f"EMA {settings.technical_ema_medium_period}: "
        f"{short_trend}\n"

        f"📍 Preço x EMA {settings.technical_ema_long_period}: "
        f"{long_trend}\n\n"

        f"📉 MACD: {macd_line}\n"
        f"📊 Sinal MACD: {macd_signal}\n"
        f"📊 Histograma MACD: {macd_histogram}\n"
        f"↗️ Momentum: {macd_momentum}\n"
        f"📍 Posição do MACD: {macd_position}\n\n"

        f"💠 RSI: {rsi}\n"
        f"📦 Volume relativo: {volume_ratio}x\n"

        f"📉 Variação dos últimos 5 candles de "
        f"{interval}: {change}%\n"

        f"🔀 Cruzamento das EMAs: {ema_cross}"
    )


def build_technical_report(
    analyses: dict,
    settings,
) -> str:
    """Monta os dados técnicos dos seis timeframes."""

    sections = []

    for interval in TIMEFRAME_REPORT_ORDER:

        result = analyses.get(interval)

        sections.append(
            format_timeframe_report(
                interval=interval,
                result=result,
                settings=settings,
            )
        )

    return "\n\n".join(sections)


# ============================================================
# CONSULTA DE PREÇOS
# ============================================================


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
