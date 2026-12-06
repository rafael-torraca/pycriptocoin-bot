import pytest

from pycriptocoin_bot.core import config


CONFIG_KEYS = (
    "TELEGRAM_BOT_TOKEN",
    "BINANCE_BASE_URL",
    "MONITOR_INTERVAL_SECONDS",
    "DATABASE_PATH",
    "DATABASE_BACKUP_DIR",
    "DATABASE_BACKUP_RETENTION_DAYS",
    "LOG_LEVEL",
    "LOG_FILE_PATH",
    "SMART_RSI_PERIOD",
    "TECHNICAL_EMA_SHORT_PERIOD",
    "TECHNICAL_EMA_MEDIUM_PERIOD",
    "TECHNICAL_EMA_LONG_PERIOD",
    "TECHNICAL_MACD_FAST_PERIOD",
    "TECHNICAL_MACD_SLOW_PERIOD",
    "TECHNICAL_MACD_SIGNAL_PERIOD",
    "TECHNICAL_CANDLE_LIMIT",
)


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    for key in CONFIG_KEYS:
        monkeypatch.delenv(key, raising=False)

    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setattr(
        config,
        "load_dotenv",
        lambda *args, **kwargs: None,
    )


def test_load_settings_uses_current_defaults():
    settings = config.load_settings()

    assert settings.telegram_bot_token == "test-token"
    assert settings.binance_base_url == "https://data-api.binance.vision"
    assert settings.monitor_interval_seconds == 60
    assert settings.database_path == (
        config.PROJECT_ROOT / "data" / "crypto_alert.db"
    )
    assert settings.database_backup_dir == (
        config.PROJECT_ROOT / "backups"
    )
    assert settings.database_backup_retention_days == 14
    assert settings.log_level == "INFO"
    assert settings.log_file_path == (
        config.PROJECT_ROOT / "logs" / "pycriptocoin-bot.log"
    )

    assert settings.smart_rsi_period == 14
    assert settings.technical_ema_short_period == 9
    assert settings.technical_ema_medium_period == 21
    assert settings.technical_ema_long_period == 200
    assert settings.technical_macd_fast_period == 12
    assert settings.technical_macd_slow_period == 26
    assert settings.technical_macd_signal_period == 9
    assert settings.technical_candle_limit == 500


def test_load_settings_requires_telegram_token(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN")

    with pytest.raises(RuntimeError, match="TELEGRAM_BOT_TOKEN"):
        config.load_settings()


@pytest.mark.parametrize(
    "url",
    [
        "not-a-url",
        "ftp://example.com",
        "https://user:password@example.com",
        "https://example.com?token=secret",
        "https://example.com#fragment",
    ],
)
def test_load_settings_rejects_invalid_binance_url(monkeypatch, url):
    monkeypatch.setenv("BINANCE_BASE_URL", url)

    with pytest.raises(RuntimeError, match="BINANCE_BASE_URL"):
        config.load_settings()


def test_load_settings_rejects_non_positive_monitor_interval(monkeypatch):
    monkeypatch.setenv("MONITOR_INTERVAL_SECONDS", "0")

    with pytest.raises(RuntimeError, match="MONITOR_INTERVAL_SECONDS"):
        config.load_settings()


def test_load_settings_rejects_invalid_backup_retention(monkeypatch):
    monkeypatch.setenv("DATABASE_BACKUP_RETENTION_DAYS", "0")

    with pytest.raises(
        RuntimeError,
        match="DATABASE_BACKUP_RETENTION_DAYS",
    ):
        config.load_settings()


def test_load_settings_rejects_invalid_rsi_period(monkeypatch):
    monkeypatch.setenv("SMART_RSI_PERIOD", "1")

    with pytest.raises(RuntimeError, match="SMART_RSI_PERIOD"):
        config.load_settings()


def test_load_settings_rejects_invalid_ema_order(monkeypatch):
    monkeypatch.setenv("TECHNICAL_EMA_SHORT_PERIOD", "21")
    monkeypatch.setenv("TECHNICAL_EMA_MEDIUM_PERIOD", "9")

    with pytest.raises(RuntimeError, match="EMAs"):
        config.load_settings()


def test_load_settings_rejects_insufficient_candle_history(monkeypatch):
    monkeypatch.setenv("TECHNICAL_CANDLE_LIMIT", "200")

    with pytest.raises(RuntimeError, match="TECHNICAL_CANDLE_LIMIT"):
        config.load_settings()


@pytest.mark.parametrize("level", ["VERBOSE", "NOTSET", "WARN", "FATAL"])
def test_load_settings_rejects_undocumented_log_levels(monkeypatch, level):
    monkeypatch.setenv("LOG_LEVEL", level)

    with pytest.raises(RuntimeError, match="LOG_LEVEL"):
        config.load_settings()


def test_load_settings_uses_system_environment_before_dotenv(monkeypatch):
    loaded = {}

    def fake_load_dotenv(path, override):
        loaded["override"] = override

    monkeypatch.setattr(config, "load_dotenv", fake_load_dotenv)
    monkeypatch.setenv("MONITOR_INTERVAL_SECONDS", "90")

    settings = config.load_settings()

    assert settings.monitor_interval_seconds == 90
    assert loaded["override"] is False

def test_load_settings_can_skip_telegram_token_for_standalone_tools(
    monkeypatch,
):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN")

    settings = config.load_settings(
        require_telegram_token=False,
    )

    assert settings.telegram_bot_token == ""
