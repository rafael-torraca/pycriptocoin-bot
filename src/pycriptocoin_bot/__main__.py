import asyncio
import logging
from contextlib import suppress
from dataclasses import replace

import httpx
from telegram.error import TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from pycriptocoin_bot.interfaces.telegram.handlers.alerts import (
    alerta,
    alertas,
    reativar_alerta,
    remover_alerta,
)
from pycriptocoin_bot.interfaces.telegram.handlers.analysis import analisar
from pycriptocoin_bot.interfaces.telegram.handlers.cryptocurrencies import (
    adicionar,
    ativos,
    buscar,
    remover,
)
from pycriptocoin_bot.interfaces.telegram.handlers.errors import handle_error
from pycriptocoin_bot.interfaces.telegram.handlers.general import ajuda, start
from pycriptocoin_bot.interfaces.telegram.handlers.market import mercado
from pycriptocoin_bot.interfaces.telegram.handlers.quotes import cotacao
from pycriptocoin_bot.interfaces.telegram.menu import (
    BOT_COMMANDS,
    cancelar,
    configuracoes,
    handle_menu_text,
    menu,
    menu_callback,
)
from pycriptocoin_bot.core.config import load_settings
from pycriptocoin_bot.core.logging_config import configure_logging
from pycriptocoin_bot.infrastructure.persistence.analysis_cache import (
    initialize_analysis_cache,
)
from pycriptocoin_bot.infrastructure.persistence.classification_states import (
    initialize_classification_state_table,
)
from pycriptocoin_bot.infrastructure.persistence.connection import initialize_database
from pycriptocoin_bot.infrastructure.binance.catalog import BinanceSymbolCatalog
from pycriptocoin_bot.features.market_monitor.service import monitor_loop


logger = logging.getLogger(__name__)


async def start_monitoring(application: Application) -> None:
    """Cria o cliente HTTP compartilhado e inicia o monitor."""

    settings = application.bot_data["settings"]

    try:
        await application.bot.set_my_commands(BOT_COMMANDS)
        logger.info("Menu de comandos do Telegram atualizado.")
    except TelegramError:
        logger.exception(
            "Não foi possível atualizar a lista de comandos do Telegram."
        )
    client = httpx.AsyncClient(
        timeout=httpx.Timeout(10.0, connect=5.0),
        limits=httpx.Limits(
            max_connections=20,
            max_keepalive_connections=10,
            keepalive_expiry=30.0,
        ),
        headers={"User-Agent": "PyCriptoCoinBot/1.0"},
    )

    application.bot_data["http_client"] = client
    application.bot_data["settings"] = replace(
        settings,
        http_client=client,
    )
    application.bot_data["symbol_catalog"] = BinanceSymbolCatalog(
        base_url=settings.binance_base_url,
        client=client,
    )

    application.bot_data["monitor_task"] = asyncio.create_task(
        monitor_loop(application),
        name="market-monitor",
    )
    logger.info("Cliente HTTP compartilhado e monitor iniciados.")


async def stop_monitoring(application: Application) -> None:
    """Cancela o monitor e fecha o cliente HTTP compartilhado."""

    task = application.bot_data.get("monitor_task")

    if task is not None:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        logger.info("Tarefa de monitoramento encerrada.")

    client = application.bot_data.get("http_client")

    if client is not None and not client.is_closed:
        await client.aclose()
        logger.info("Cliente HTTP compartilhado encerrado.")


def main() -> None:
    """Carrega configurações, prepara recursos e inicia o polling."""

    settings = load_settings()
    configure_logging(settings)

    logger.info("Preparando o banco de dados.")
    initialize_database(settings.database_path)
    initialize_analysis_cache(settings.database_path)
    initialize_classification_state_table(settings.database_path)

    application = (
        Application.builder()
        .token(settings.telegram_bot_token)
        .post_init(start_monitoring)
        .post_stop(stop_monitoring)
        .build()
    )
    application.bot_data["settings"] = settings
    application.bot_data["menu_actions"] = {
        "add": adicionar,
        "analyze": analisar,
        "quote": cotacao,
        "search": buscar,
        "alert_create": alerta,
        "market": mercado,
    }

    handlers = (
        ("start", start),
        ("menu", menu),
        ("cancelar", cancelar),
        ("ajuda", ajuda),
        ("adicionar", adicionar),
        ("ativos", ativos),
        ("remover", remover),
        ("analisar", analisar),
        ("mercado", mercado),
        ("cotacao", cotacao),
        ("buscar", buscar),
        ("alerta", alerta),
        ("alertas", alertas),
        ("remover_alerta", remover_alerta),
        ("reativar_alerta", reativar_alerta),
        ("configuracoes", configuracoes),
    )

    for command, callback in handlers:
        application.add_handler(CommandHandler(command, callback))

    application.add_handler(
        CallbackQueryHandler(menu_callback, pattern=r"^menu:")
    )
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_menu_text)
    )

    application.add_error_handler(handle_error)

    logger.info("PyCriptoCoinBot iniciado.")
    logger.info("Binance: %s", settings.binance_base_url)
    logger.info(
        "Intervalo de monitoramento: %s segundos.",
        settings.monitor_interval_seconds,
    )
    logger.info("Nível de log: %s.", settings.log_level)
    logger.info("Arquivo de log: %s.", settings.log_file_path)

    application.run_polling()


if __name__ == "__main__":
    main()
