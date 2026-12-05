import logging

from pycriptocoin_bot.core.config import load_settings
from pycriptocoin_bot.core.logging_config import configure_logging


def test_configure_logging_creates_rotating_log_file(tmp_path, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setenv("LOG_FILE_PATH", str(tmp_path / "logs" / "bot.log"))
    monkeypatch.setattr(
        "pycriptocoin_bot.core.config.load_dotenv",
        lambda *args, **kwargs: None,
    )

    settings = load_settings()
    configure_logging(settings)

    logger = logging.getLogger("production-test")
    logger.info("registro de teste")

    for handler in logging.getLogger().handlers:
        handler.flush()

    assert settings.log_file_path.is_file()
    assert "registro de teste" in settings.log_file_path.read_text(
        encoding="utf-8"
    )
