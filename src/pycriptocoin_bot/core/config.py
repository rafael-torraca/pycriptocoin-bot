
import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[3]


def read_decimal(name: str, default: str) -> Decimal:
    try:
        value = Decimal(os.getenv(name, default))
    except InvalidOperation as error:
        raise RuntimeError(
            f"A configuração {name} possui um valor inválido."
        ) from error

    if not value.is_finite():
        raise RuntimeError(
            f"A configuração {name} precisa ser finita."
        )

    return value


def read_integer(name: str, default: str) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError as error:
        raise RuntimeError(
            f"A configuração {name} precisa ser um inteiro."
        ) from error


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    binance_base_url: str
    monitor_interval_seconds: int
    movement_threshold_percent: Decimal
    database_path: Path

    smart_rsi_period: int
    smart_rsi_overbought: Decimal
    smart_rsi_oversold: Decimal
    smart_volume_multiplier: Decimal
    smart_movement_threshold_percent: Decimal
    smart_signal_cooldown_seconds: int
    candle_history_days: int

    technical_ema_short_period: int
    technical_ema_medium_period: int
    technical_ema_long_period: int

    technical_macd_fast_period: int
    technical_macd_slow_period: int
    technical_macd_signal_period: int

    technical_candle_limit: int


def load_settings() -> Settings:
    load_dotenv(
    PROJECT_ROOT / ".env",
    override=True,
    )

    telegram_token = os.getenv(
        "TELEGRAM_BOT_TOKEN",
        "",
    ).strip()

    if not telegram_token:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN não encontrado no arquivo .env"
        )

    monitor_interval = read_integer(
        "MONITOR_INTERVAL_SECONDS",
        "60",
    )

    movement_threshold = read_decimal(
        "MOVEMENT_THRESHOLD_PERCENT",
        "2.0",
    )

    smart_rsi_period = read_integer(
        "SMART_RSI_PERIOD",
        "14",
    )

    smart_rsi_overbought = read_decimal(
        "SMART_RSI_OVERBOUGHT",
        "70",
    )

    smart_rsi_oversold = read_decimal(
        "SMART_RSI_OVERSOLD",
        "30",
    )

    smart_volume_multiplier = read_decimal(
        "SMART_VOLUME_MULTIPLIER",
        "2.0",
    )

    smart_movement_threshold = read_decimal(
        "SMART_MOVEMENT_THRESHOLD_PERCENT",
        "1.0",
    )

    smart_cooldown = read_integer(
        "SMART_SIGNAL_COOLDOWN_SECONDS",
        "1800",
    )

    candle_history_days = read_integer(
        "CANDLE_HISTORY_DAYS",
        "7",
    )

    # Configurações das médias exponenciais.
    ema_short = read_integer(
        "TECHNICAL_EMA_SHORT_PERIOD",
        "9",
    )

    ema_medium = read_integer(
        "TECHNICAL_EMA_MEDIUM_PERIOD",
        "21",
    )

    ema_long = read_integer(
        "TECHNICAL_EMA_LONG_PERIOD",
        "200",
    )

    # Configurações do MACD.
    macd_fast = read_integer(
        "TECHNICAL_MACD_FAST_PERIOD",
        "12",
    )

    macd_slow = read_integer(
        "TECHNICAL_MACD_SLOW_PERIOD",
        "26",
    )

    macd_signal = read_integer(
        "TECHNICAL_MACD_SIGNAL_PERIOD",
        "9",
    )

    candle_limit = read_integer(
        "TECHNICAL_CANDLE_LIMIT",
        "500",
    )

    # Validação das configurações gerais.
    if monitor_interval < 1:
        raise RuntimeError(
            "MONITOR_INTERVAL_SECONDS precisa ser maior que zero."
        )

    if movement_threshold <= 0:
        raise RuntimeError(
            "MOVEMENT_THRESHOLD_PERCENT precisa ser positivo."
        )

    if smart_rsi_period < 2:
        raise RuntimeError(
            "SMART_RSI_PERIOD precisa ser pelo menos 2."
        )

    if not (
        Decimal("0") <= smart_rsi_oversold
        < smart_rsi_overbought <= Decimal("100")
    ):
        raise RuntimeError(
            "Os limites do RSI são inválidos."
        )

    if smart_volume_multiplier <= 1:
        raise RuntimeError(
            "SMART_VOLUME_MULTIPLIER precisa ser maior que 1."
        )

    if smart_movement_threshold <= 0:
        raise RuntimeError(
            "SMART_MOVEMENT_THRESHOLD_PERCENT precisa ser positivo."
        )

    if smart_cooldown < 1:
        raise RuntimeError(
            "SMART_SIGNAL_COOLDOWN_SECONDS precisa ser positivo."
        )

    if candle_history_days < 1:
        raise RuntimeError(
            "CANDLE_HISTORY_DAYS precisa ser pelo menos 1."
        )

    # Validação das EMAs.
    if not (1 <= ema_short < ema_medium < ema_long):
        raise RuntimeError(
            "Os períodos das EMAs precisam estar em ordem crescente."
        )

    # Validação do MACD.
    if not (1 <= macd_fast < macd_slow):
        raise RuntimeError(
            "O MACD rápido precisa ser menor que o MACD lento."
        )

    if macd_signal < 1:
        raise RuntimeError(
            "O período do sinal MACD precisa ser positivo."
        )

    # Histórico adicional para reduzir a influência
    # do período inicial de formação da EMA longa.
    minimum_history = max(
        ema_long + 100,
        macd_slow + macd_signal - 1,
        smart_rsi_period + 1,
    )

    if not minimum_history <= candle_limit <= 1000:
        raise RuntimeError(
            "TECHNICAL_CANDLE_LIMIT deve ser pelo menos "
            f"{minimum_history} e no máximo 1000."
        )

    database_path = Path(
        os.getenv(
            "DATABASE_PATH",
            "data/crypto_alert.db",
        )
    )

    if not database_path.is_absolute():
        database_path = PROJECT_ROOT / database_path

    return Settings(
        telegram_bot_token=telegram_token,
        binance_base_url=os.getenv(
            "BINANCE_BASE_URL",
            "https://data-api.binance.vision",
        ),
        monitor_interval_seconds=monitor_interval,
        movement_threshold_percent=movement_threshold,
        database_path=database_path,

        smart_rsi_period=smart_rsi_period,
        smart_rsi_overbought=smart_rsi_overbought,
        smart_rsi_oversold=smart_rsi_oversold,
        smart_volume_multiplier=smart_volume_multiplier,
        smart_movement_threshold_percent=smart_movement_threshold,
        smart_signal_cooldown_seconds=smart_cooldown,
        candle_history_days=candle_history_days,

        technical_ema_short_period=ema_short,
        technical_ema_medium_period=ema_medium,
        technical_ema_long_period=ema_long,

        technical_macd_fast_period=macd_fast,
        technical_macd_slow_period=macd_slow,
        technical_macd_signal_period=macd_signal,

        technical_candle_limit=candle_limit,
    )
