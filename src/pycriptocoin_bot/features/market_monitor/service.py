
import asyncio
import logging
import time

from telegram.ext import Application

from pycriptocoin_bot.features.alerts.classification_monitor import (
    process_classification_for_symbol,
)

from pycriptocoin_bot.features.alerts.price_alerts import (
    check_price_alerts,
)

from pycriptocoin_bot.infrastructure.persistence.analysis_cache import clear_expired_analysis_cache
from pycriptocoin_bot.infrastructure.persistence.connection import (
    get_all_active_price_alerts,
    get_all_watched_assets,
)

from pycriptocoin_bot.infrastructure.binance.prices import (
    BinanceAPIError,
    get_current_price,
)


logger = logging.getLogger(__name__)


CACHE_RETENTION_SECONDS = 24 * 60 * 60
CACHE_CLEANUP_INTERVAL_SECONDS = 24 * 60 * 60


def cleanup_stale_analysis_cache(
    database_path,
    now: float | None = None,
) -> int:
    """Remove cache antigo; 24 horas excedem o maior TTL de análise."""

    current_time = time.time() if now is None else now
    return clear_expired_analysis_cache(
        database_path,
        older_than=current_time - CACHE_RETENTION_SECONDS,
    )


async def monitor_cycle(
    application: Application,
) -> None:
    """Executa um ciclo de monitoramento do mercado."""

    settings = application.bot_data["settings"]

    # Recupera os ativos cadastrados pelos usuários.
    watched_assets = get_all_watched_assets(
        settings.database_path
    )

    # Recupera os alertas de preço ainda ativos.
    active_alerts = get_all_active_price_alerts(
        settings.database_path
    )

    # Agrupa os usuários que acompanham cada ativo.
    assets_by_symbol = {}

    for asset in watched_assets:
        assets_by_symbol.setdefault(
            asset.symbol,
            [],
        ).append(asset)

    # Identifica os ativos que possuem alertas de preço.
    price_alert_symbols = {
        alert.symbol
        for alert in active_alerts
    }

    # Reúne os ativos monitorados e os ativos com alertas.
    symbols = (
        set(assets_by_symbol)
        | price_alert_symbols
    )

    if not symbols:
        logger.info(
            "Nenhuma criptomoeda para monitorar."
        )
        return

    # --------------------------------------------------
    # MONITORAMENTO DOS ATIVOS
    # --------------------------------------------------

    for symbol in sorted(symbols):

        # ------------------------------------------------
        # ALERTAS PERSONALIZADOS DE PREÇO
        # ------------------------------------------------

        if symbol in price_alert_symbols:

            try:
                price_kwargs = {
                    "symbol": symbol,
                    "base_url": settings.binance_base_url,
                }

                http_client = getattr(settings, "http_client", None)

                if http_client is not None:
                    price_kwargs["client"] = http_client

                current_price = await get_current_price(**price_kwargs)

                await check_price_alerts(
                    application=application,
                    symbol=symbol,
                    current_price=current_price,
                    active_alerts=active_alerts,
                )

            except BinanceAPIError as error:

                logger.warning(
                    "Erro ao consultar preço de %s: %s",
                    symbol,
                    error,
                )

            except Exception:

                logger.exception(
                    "Falha ao processar alertas de preço de %s.",
                    symbol,
                )

        # ------------------------------------------------
        # CLASSIFICAÇÃO INTELIGENTE DO MERCADO
        # ------------------------------------------------

        users = assets_by_symbol.get(
            symbol,
            [],
        )

        if not users:
            continue

        try:

            await process_classification_for_symbol(
                application=application,
                symbol=symbol,
                users=users,
            )

        except Exception:

            logger.exception(
                "Falha na classificação inteligente de %s.",
                symbol,
            )


async def monitor_loop(
    application: Application,
) -> None:
    """Executa o monitoramento e remove periodicamente cache obsoleto."""

    settings = application.bot_data["settings"]
    next_cache_cleanup = 0.0

    logger.info("Monitoramento inteligente iniciado.")
    logger.info(
        "Intervalo de monitoramento: %s segundos.",
        settings.monitor_interval_seconds,
    )

    while True:
        monotonic_now = time.monotonic()

        if monotonic_now >= next_cache_cleanup:
            try:
                removed = cleanup_stale_analysis_cache(
                    settings.database_path
                )
                if removed:
                    logger.info(
                        "Entradas antigas removidas do cache de análises: %s.",
                        removed,
                    )
            except Exception:
                # A manutenção do cache nunca deve interromper o monitor.
                logger.exception(
                    "Falha ao limpar o cache antigo de análises."
                )
            finally:
                next_cache_cleanup = (
                    time.monotonic() + CACHE_CLEANUP_INTERVAL_SECONDS
                )

        try:
            await monitor_cycle(application)

        except asyncio.CancelledError:
            raise

        except Exception:
            logger.exception(
                "Erro inesperado durante o monitoramento."
            )

        await asyncio.sleep(settings.monitor_interval_seconds)
