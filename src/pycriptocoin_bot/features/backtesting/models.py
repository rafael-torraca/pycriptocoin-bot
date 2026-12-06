from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class BacktestObservation:
    """Classificação observada em um fechamento de candle de 1 hora."""

    evaluated_at_ms: int
    close_price: Decimal
    classification_code: str
    classification_score: Decimal
    forward_returns_percent: dict[str, Decimal | None]


@dataclass(frozen=True)
class BacktestResult:
    """Resultado bruto da simulação histórica de classificações."""

    symbol: str
    start_time_ms: int
    end_time_ms: int
    evaluation_count: int
    insufficient_data_count: int
    observations: tuple[BacktestObservation, ...]
