
import asyncio
import logging

from telegram.error import TelegramError
from telegram.ext import Application

from pycriptocoin_bot.infrastructure.persistence.classification_states import (
    get_classification_state,
    register_classification_evaluation,
)

from pycriptocoin_bot.features.analysis.classification import (
    CLASSIFICATION_LABELS,
    classify_market,
)

from pycriptocoin_bot.features.analysis.multi_timeframe import (
    get_timeframe_analysis,
)



logger = logging.getLogger(__name__)


# Quantidade de candles consecutivos necessários
# para confirmar uma mudança de classificação.
REQUIRED_CONFIRMATIONS = 2

# Períodos utilizados na classificação principal.
CLASSIFICATION_TIMEFRAMES = (
    "15m",
    "4h",
    "1d",
)


def build_classification_message(
    symbol: str,
    asset_name: str,
    previous_code: str,
    current_code: str,
) -> str:
    """Monta a mensagem de mudança usando o nome do catálogo Spot."""

    previous_label = CLASSIFICATION_LABELS.get(
        previous_code,
        previous_code,
    )

    current_label = CLASSIFICATION_LABELS.get(
        current_code,
        current_code,
    )

    return (
        "📊 MUDANÇA NA CLASSIFICAÇÃO DO MERCADO\n\n"
        f"🪙 {asset_name} ({symbol})\n\n"
        f"Classificação anterior:\n"
        f"{previous_label}\n\n"
        f"Nova classificação:\n"
        f"{current_label}\n\n"
        "A mudança foi confirmada em dois candles "
        "consecutivos de 1 hora.\n\n"
        "Análise baseada em candles fechados.\n"
        "Informação técnica, não é recomendação "
        "de investimento."
    )


async def send_classification_notification(
    application: Application,
    symbol: str,
    previous_code: str,
    current_code: str,
    users,
) -> None:
    """Notifica os usuários sobre uma mudança confirmada."""

    asset_name = next(
        (
            asset.asset_name
            for asset in users
            if getattr(asset, "asset_name", None)
        ),
        symbol,
    )

    message = build_classification_message(
        symbol=symbol,
        asset_name=asset_name,
        previous_code=previous_code,
        current_code=current_code,
    )

    # Evita enviar mensagens repetidas para o mesmo chat.
    notified_chats = set()

    for asset in users:

        if asset.chat_id in notified_chats:
            continue

        notified_chats.add(asset.chat_id)

        try:
            await application.bot.send_message(
                chat_id=asset.chat_id,
                text=message,
            )

        except TelegramError:
            logger.exception(
                "Falha ao notificar mudança de classificação "
                "de %s para o chat %s.",
                symbol,
                asset.chat_id,
            )


async def process_classification_for_symbol(
    application: Application,
    symbol: str,
    users,
) -> None:
    """
    Analisa um ativo e acompanha mudanças na classificação.

    A primeira análise estabelece a referência inicial.

    Mudanças posteriores precisam ser confirmadas em
    candles diferentes de 1 hora.
    """

    settings = application.bot_data["settings"]

    # Recupera o último estado conhecido.
    previous_state = get_classification_state(
        settings.database_path,
        symbol,
    )

    # Consulta o timeframe de 1 hora.
    #
    # O cache evita consultar a Binance em todos os ciclos
    # do monitor, que normalmente ocorrem a cada 60 segundos.
    hourly_analysis = await get_timeframe_analysis(
        symbol=symbol,
        interval="1h",
        settings=settings,
    )

    hourly_payload = hourly_analysis.get("payload", {})

    close_time = hourly_payload.get("close_time")

    if close_time is None:
        logger.warning(
            "Horário do candle de 1h indisponível para %s.",
            symbol,
        )
        return

    close_time = int(close_time)

    # Se o candle já foi processado, não fazemos
    # novamente a classificação.
    if (
        previous_state is not None
        and close_time <= previous_state.last_evaluated_close_time
    ):
        return

    # Atualiza os demais períodos utilizados na pontuação.
    #
    # O timeframe de 1h já foi consultado acima.
    intervals = CLASSIFICATION_TIMEFRAMES

    results = await asyncio.gather(
        *[
            get_timeframe_analysis(
                symbol=symbol,
                interval=interval,
                settings=settings,
                force_refresh=True,
            )
            for interval in intervals
        ],
        return_exceptions=True,
    )

    analyses = {
        "1h": hourly_analysis,
        **dict(zip(intervals, results)),
    }

    # Executa o classificador.
    classification = classify_market(
        analyses
    )

    if not classification.available:

        logger.warning(
            "Dados insuficientes para classificar %s: %s",
            symbol,
            classification.reason,
        )

        return

    # Registra a avaliação no SQLite.
    state, changed = register_classification_evaluation(
        db_path=settings.database_path,
        symbol=symbol,
        classification_code=classification.code,
        close_time=close_time,
        required_confirmations=REQUIRED_CONFIRMATIONS,
    )

    # Primeira análise: estabelece a referência inicial.
    if previous_state is None:

        logger.info(
            "Classificação inicial de %s: %s.",
            symbol,
            state.confirmed_code,
        )

        return

    # A classificação ainda não mudou.
    if not changed:

        logger.debug(
            "Classificação de %s permanece em %s.",
            symbol,
            state.confirmed_code,
        )

        return

    # Houve uma mudança confirmada.
    logger.info(
        "Classificação de %s alterada: %s -> %s.",
        symbol,
        previous_state.confirmed_code,
        state.confirmed_code,
    )

    await send_classification_notification(
        application=application,
        symbol=symbol,
        previous_code=previous_state.confirmed_code,
        current_code=state.confirmed_code,
        users=users,
    )
