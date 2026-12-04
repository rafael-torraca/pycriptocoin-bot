
import logging

from telegram import Update
from telegram.ext import ContextTypes

from pycriptocoin_bot.database.connection import (
    list_watched_assets,
)

from pycriptocoin_bot.market.classification import (
    classify_market,
)

from pycriptocoin_bot.market.multi_timeframe import (
    get_multi_timeframe_analysis,
)


logger = logging.getLogger(__name__)


def classification_emoji(
    code: str,
) -> str:
    """Retorna um emoji de acordo com a classificação."""

    emojis = {
        "strong_bullish": "🟢",
        "bullish": "🟢",
        "early_recovery": "🔵",
        "sideways": "⚪",
        "correction": "🟠",
        "bearish": "🔴",
        "strong_bearish": "🔴",
        "insufficient_data": "⚪",
    }

    return emojis.get(code, "⚪")


async def mercado(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Apresenta o resumo das classificações dos ativos monitorados."""

    if update.effective_message is None:
        return

    if (
        update.effective_user is None
        or update.effective_chat is None
    ):
        return

    settings = context.application.bot_data["settings"]

    watched_assets = list_watched_assets(
        settings.database_path,
        update.effective_user.id,
        update.effective_chat.id,
    )

    if not watched_assets:

        await update.effective_message.reply_text(
            "📊 RESUMO DO MERCADO\n\n"
            "Você ainda não possui criptomoedas monitoradas.\n\n"
            "Para começar, utilize:\n"
            "/cadastrar bitcoin"
        )

        return

    lines = [
        "📊 RESUMO DO MERCADO",
        "",
        f"Ativos monitorados: {len(watched_assets)}",
        "",
    ]

    for asset in watched_assets:

        try:
            analyses = await get_multi_timeframe_analysis(
                symbol=asset.symbol,
                settings=settings,
            )

            classification = classify_market(
                analyses
            )

        except Exception:

            logger.exception(
                "Erro ao classificar %s.",
                asset.symbol,
            )

            lines.extend([
                f"⚪ {asset.asset_name} ({asset.symbol})",
                "Não foi possível realizar a análise.",
                "",
            ])

            continue

        emoji = classification_emoji(
            classification.code
        )

        lines.append(
            f"{emoji} {asset.asset_name} ({asset.symbol})"
        )

        lines.append(
            classification.label
        )

        if not classification.available:
            lines.append(
                classification.reason
            )

        lines.append("")

    lines.extend([
        "────────────────────",
        "Análise baseada em candles fechados.",
    ])

    await update.effective_message.reply_text(
        "\n".join(lines)
    )
