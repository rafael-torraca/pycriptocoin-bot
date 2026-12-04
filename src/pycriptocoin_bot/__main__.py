
import asyncio
import logging
from contextlib import suppress

from telegram.ext import (
    Application,
    CommandHandler,
)

from pycriptocoin_bot.bot.error_handlers import handle_error

from pycriptocoin_bot.bot.handlers import (
    ajuda,
    alerta,
    alertas,
    cadastrar,
    listar,
    preco,
    reativar_alerta,
    remover,
    remover_alerta,
    start,
)

from pycriptocoin_bot.bot.market_handlers import mercado

from pycriptocoin_bot.core.config import load_settings

from pycriptocoin_bot.database.analysis_cache import (
    initialize_analysis_cache,
)

from pycriptocoin_bot.database.classification_states import (
    initialize_classification_state_table,
)

from pycriptocoin_bot.database.connection import (
    initialize_database,
)

from pycriptocoin_bot.market.monitor import monitor_loop


# ============================================================
# CONFIGURAÇÃO DOS REGISTROS
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s "
        "%(levelname)s "
        "%(name)s: %(message)s"
    ),
)

# Oculta requisições HTTP bem-sucedidas do terminal.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


# ============================================================
# INICIALIZAÇÃO DO MONITORAMENTO
# ============================================================

async def start_monitoring(
    application: Application,
) -> None:
    """Inicia a tarefa de monitoramento."""

    application.bot_data["monitor_task"] = asyncio.create_task(
        monitor_loop(application),
        name="market-monitor",
    )

    logger.info(
        "Tarefa de monitoramento iniciada."
    )


async def stop_monitoring(
    application: Application,
) -> None:
    """Encerra a tarefa de monitoramento."""

    task = application.bot_data.get("monitor_task")

    if task is None:
        return

    task.cancel()

    with suppress(asyncio.CancelledError):
        await task

    logger.info(
        "Tarefa de monitoramento encerrada."
    )


# ============================================================
# APLICAÇÃO PRINCIPAL
# ============================================================

def main() -> None:

    # Carrega as configurações.
    settings = load_settings()

    # Inicializa o banco de dados existente.
    initialize_database(
        settings.database_path
    )

    # Inicializa o cache das análises multi-timeframe.
    initialize_analysis_cache(
        settings.database_path
    )

    # Inicializa o histórico das classificações inteligentes.
    initialize_classification_state_table(
        settings.database_path
    )

    # Cria a aplicação do Telegram.
    application = (
        Application.builder()
        .token(settings.telegram_bot_token)
        .post_init(start_monitoring)
        .post_stop(stop_monitoring)
        .build()
    )

    application.bot_data["settings"] = settings

    # --------------------------------------------------------
    # AJUDA
    # --------------------------------------------------------

    application.add_handler(
        CommandHandler("start", start)
    )

    application.add_handler(
        CommandHandler("ajuda", ajuda)
    )

    # --------------------------------------------------------
    # CONSULTA DE PREÇOS
    # --------------------------------------------------------

    application.add_handler(
        CommandHandler("preco", preco)
    )

    # --------------------------------------------------------
    # MONITORAMENTO INTELIGENTE
    # --------------------------------------------------------

    application.add_handler(
        CommandHandler("cadastrar", cadastrar)
    )

    application.add_handler(
        CommandHandler("listar", listar)
    )

    application.add_handler(
        CommandHandler("remover", remover)
    )

    application.add_handler(
        CommandHandler("mercado", mercado)
    )

    # --------------------------------------------------------
    # ALERTAS DE PREÇO
    # --------------------------------------------------------

    application.add_handler(
        CommandHandler("alerta", alerta)
    )

    application.add_handler(
        CommandHandler("alertas", alertas)
    )

    application.add_handler(
        CommandHandler("remover_alerta", remover_alerta)
    )

    application.add_handler(
        CommandHandler("reativar_alerta", reativar_alerta)
    )

    # --------------------------------------------------------
    # TRATAMENTO GLOBAL DE ERROS
    # --------------------------------------------------------

    application.add_error_handler(handle_error)

    # --------------------------------------------------------
    # REGISTROS DE INICIALIZAÇÃO
    # --------------------------------------------------------

    logger.info(
        "PyCryptoCoin Bot iniciado!"
    )

    logger.info(
        "Binance: %s",
        settings.binance_base_url,
    )

    logger.info(
        "Intervalo de monitoramento: %s segundos.",
        settings.monitor_interval_seconds,
    )

    logger.info(
        "RSI: período %s.",
        settings.smart_rsi_period,
    )

    logger.info(
        "EMA: %s / %s / %s.",
        settings.technical_ema_short_period,
        settings.technical_ema_medium_period,
        settings.technical_ema_long_period,
    )

    logger.info(
        "MACD: %s / %s / %s.",
        settings.technical_macd_fast_period,
        settings.technical_macd_slow_period,
        settings.technical_macd_signal_period,
    )

    logger.info(
        "Timeframes de análise: 1m, 5m, 15m, 1h, 4h e 1d."
    )

    logger.info(
        "Classificador inteligente de mercado disponível."
    )

    logger.info(
        "Histórico de classificações inicializado."
    )

    logger.info(
        "Alertas personalizados de preço habilitados."
    )

    application.run_polling()


if __name__ == "__main__":
    main()
