from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class MarketCandle:
    """Representa um candle fechado recebido da fonte de mercado."""

    open_time: int
    close_time: int
    open_price: Decimal
    high_price: Decimal
    low_price: Decimal
    close_price: Decimal
    quote_volume: Decimal


@dataclass(frozen=True)
class MarketIndicators:
    rsi: Decimal | None
    volume_ratio: Decimal | None
    change_5m_percent: Decimal | None


@dataclass(frozen=True)
class TrendIndicators:
    ema_short: Decimal | None
    ema_medium: Decimal | None
    ema_long: Decimal | None
    macd_line: Decimal | None
    macd_signal: Decimal | None
    macd_histogram: Decimal | None
    short_trend: str | None
    long_trend: str | None
    macd_momentum: str | None
    macd_position: str | None
    ema_cross: str | None


@dataclass(frozen=True)
class TimeframeAssessment:
    """Resultado da avaliação de um timeframe."""

    interval: str
    score: Decimal
    components: dict[str, Decimal]
    volume_confirmed: bool


@dataclass(frozen=True)
class MarketClassification:
    """Resultado consolidado da classificação de mercado."""

    code: str
    label: str
    score: Decimal | None
    assessments: dict[str, TimeframeAssessment]
    reason: str
    available: bool
