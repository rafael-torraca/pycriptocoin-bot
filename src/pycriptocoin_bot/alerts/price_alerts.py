
import logging
import time
from decimal import Decimal

from telegram.error import TelegramError
from telegram.ext import Application

from pycriptocoin_bot.database.connection import (
    get_all_active_price_alerts,
    mark_price_alert_triggered,
)
from pycriptocoin_bot.market.prices import format_number


logger = logging.getLogger(__name__)


def is_price_alert_triggered(
    direction: str,
    current_price: Decimal,
    target_price: Decimal,
) -> bool:
    """Verifica se a condição do alerta foi atingida."""

    if direction == "above":
        return current_price >= target_price

    if direction == "below":
        return current_price <= target_price

    return False


async def check_price_alerts(
    application: Application,
    symbol: str,
    current_price: Decimal,
) -> None:
    """Verifica e dispara os alertas de um ativo."""

    settings = application.bot_data["settings"]

    alerts = get_all_active_price_alerts(
        settings.database_path
    )

    for alert in alerts:

        if alert.symbol != symbol:
            continue

        triggered = is_price_alert_triggered(
            direction=alert.direction,
            current_price=current_price,
            target_price=alert.target_price,
        )

        if not triggered:
            continue

        if alert.direction == "above":
            condition = "igual ou superior a"
        else:
            condition = "igual ou inferior a"

        # O catálogo fornece a moeda de cotação do par (USDT, BTC, USDC etc.).
        # O fallback USDT preserva a compatibilidade de testes e integrações
        # antigas que ainda não inicializam o catálogo dinâmico.
        catalog = application.bot_data.get("symbol_catalog")
        quote_asset = "USDT" if catalog is None else "cotação não identificada"

        if catalog is not None:
            try:
                market_symbol = await catalog.get_symbol(alert.symbol)
                if market_symbol is not None:
                    quote_asset = market_symbol.quote_asset
            except Exception:
                logger.warning(
                    "Não foi possível obter a moeda de cotação de %s.",
                    alert.symbol,
                    exc_info=True,
                )

        message = (
            "🚨 ALERTA DE PREÇO ATINGIDO!\n\n"
            f"🪙 {alert.asset_name} ({alert.symbol})\n\n"
            f"🎯 Meta configurada: "
            f"{format_number(alert.target_price)} {quote_asset}\n\n"
            f"📋 Condição: preço {condition} "
            f"{format_number(alert.target_price)} {quote_asset}\n\n"
            f"💵 Preço atual: "
            f"{format_number(current_price)} {quote_asset}\n\n"
            f"🆔 Alerta: #{alert.id}\n\n"
            "O alerta foi desativado automaticamente."
        )

        try:
            await application.bot.send_message(
                chat_id=alert.chat_id,
                text=message,
            )

        except TelegramError:
            logger.exception(
                "Falha ao enviar o alerta #%s.",
                alert.id,
            )
            continue

        # Desativa depois que o Telegram aceitar o envio.
        mark_price_alert_triggered(
            db_path=settings.database_path,
            alert_id=alert.id,
            triggered_at=time.time(),
        )

        logger.info(
            "Alerta #%s disparado para %s.",
            alert.id,
            symbol,
        )
