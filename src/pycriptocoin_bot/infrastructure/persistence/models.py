from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class WatchedAsset:
    user_id: int
    chat_id: int
    symbol: str
    asset_name: str


@dataclass(frozen=True)
class PriceAlert:
    id: int
    user_id: int
    chat_id: int
    symbol: str
    asset_name: str
    target_price: Decimal
    direction: str
    active: bool
    triggered_at: float | None


@dataclass(frozen=True)
class MarketClassificationState:
    """
    Armazena o estado da classificação de mercado de um ativo.

    confirmed_code:
        Última classificação confirmada.

    candidate_code:
        Nova classificação que ainda precisa de confirmação.

    candidate_count:
        Quantidade de candles diferentes que apresentaram
        a classificação candidata.

    last_evaluated_close_time:
        Horário de fechamento do último candle de 1h avaliado,
        em milissegundos.

    updated_at:
        Horário da última atualização do registro.
    """

    symbol: str
    confirmed_code: str | None
    candidate_code: str | None
    candidate_count: int
    last_evaluated_close_time: int
    updated_at: float

