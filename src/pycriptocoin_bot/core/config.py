import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[3]


def read_integer(name: str, default: str) -> int:
    """Lê uma configuração inteira e informa claramente valores inválidos."""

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
    database_path: Path

    smart_rsi_period: int

    technical_ema_short_period: int
    technical_ema_medium_period: int
    technical_ema_long_period: int

    technical_macd_fast_period: int
    technical_macd_slow_period: int
    technical_macd_signal_period: int

    technical_candle_limit: int


def load_settings() -> Settings:
    """Carrega e valida somente as configurações utilizadas atualmente."""

    # Variáveis do ambiente do sistema têm prioridade sobre o arquivo .env.
    load_dotenv(
        PROJECT_ROOT / ".env",
        override=False,
    )

    telegram_token = os.getenv(
        "TELEGRAM_BOT_TOKEN",
        "",
    ).strip()

    if not telegram_token:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN não encontrado no arquivo .env"
        )

    binance_base_url = os.getenv(
        "BINANCE_BASE_URL",
        "https://data-api.binance.vision",
    ).strip().rstrip("/")

    parsed_url = urlsplit(binance_base_url)

    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
        raise RuntimeError(
            "BINANCE_BASE_URL precisa ser uma URL HTTP ou HTTPS válida."
        )

    monitor_interval = read_integer(
        "MONITOR_INTERVAL_SECONDS",
        "60",
    )

    smart_rsi_period = read_integer(
        "SMART_RSI_PERIOD",
        "14",
    )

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

    if monitor_interval < 1:
        raise RuntimeError(
            "MONITOR_INTERVAL_SECONDS precisa ser maior que zero."
        )

    if smart_rsi_period < 2:
        raise RuntimeError(
            "SMART_RSI_PERIOD precisa ser pelo menos 2."
        )

    if not (1 <= ema_short < ema_medium < ema_long):
        raise RuntimeError(
            "Os períodos das EMAs precisam estar em ordem crescente."
        )

    if not (1 <= macd_fast < macd_slow):
        raise RuntimeError(
            "O MACD rápido precisa ser menor que o MACD lento."
        )

    if macd_signal < 1:
        raise RuntimeError(
            "O período do sinal MACD precisa ser positivo."
        )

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
    ).expanduser()

    if not database_path.is_absolute():
        database_path = PROJECT_ROOT / database_path

    return Settings(
        telegram_bot_token=telegram_token,
        binance_base_url=binance_base_url,
        monitor_interval_seconds=monitor_interval,
        database_path=database_path,
        smart_rsi_period=smart_rsi_period,
        technical_ema_short_period=ema_short,
        technical_ema_medium_period=ema_medium,
        technical_ema_long_period=ema_long,
        technical_macd_fast_period=macd_fast,
        technical_macd_slow_period=macd_slow,
        technical_macd_signal_period=macd_signal,
        technical_candle_limit=candle_limit,
    )
