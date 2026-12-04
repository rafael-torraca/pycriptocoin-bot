
import logging

from telegram.error import NetworkError
from telegram.ext import ContextTypes


logger = logging.getLogger(__name__)


async def handle_error(
    update: object,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Trata erros não previstos durante a execução do bot."""

    error = context.error

    if error is None:
        return

    if isinstance(error, NetworkError):
        logger.warning(
            "Falha de conexão com a API do Telegram. "
            "Verifique a conexão com a internet. "
            "Detalhes: %s",
            error,
        )
        return

    logger.error(
        "Erro não tratado durante o processamento do Telegram.",
        exc_info=(
            type(error),
            error,
            error.__traceback__,
        ),
    )
