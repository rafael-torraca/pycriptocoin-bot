
import logging

from decimal import Decimal, InvalidOperation
from html import escape

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from pycriptocoin_bot.database.connection import (
    add_price_alert,
    add_watched_asset,
    list_price_alerts,
    list_watched_assets,
    reactivate_price_alert,
    remove_price_alert,
    remove_watched_asset,
)

from pycriptocoin_bot.market.interpretation import (
    build_asset_interpretation,
)

from pycriptocoin_bot.market.catalog import (
    ASSET_ALIASES,
    QUOTE_ASSET_PRIORITY,
    normalize_symbol_query,
)
from pycriptocoin_bot.bot.market_access import (
    get_symbol_catalog,
    resolve_market_symbol,
)
from pycriptocoin_bot.bot.technical_reports import (
    analyze_asset,
    build_technical_report,
)
from pycriptocoin_bot.bot.presentation import (
    classification_emoji,
    split_telegram_message,
)
from pycriptocoin_bot.bot.ux import (
    HELP_TEXT,
    pop_pending_menu_action,
    build_alerts_screen,
    build_assets_screen,
    send_main_menu,
)

from pycriptocoin_bot.market.prices import (
    BinanceAPIError,
    format_number,
    get_ticker_24h,
)


logger = logging.getLogger(__name__)


async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Inicia o bot e apresenta o menu principal."""

    if update.effective_user is not None:
        pop_pending_menu_action(context, update.effective_user.id)

    if update.effective_message is None:
        return

    await send_main_menu(update.effective_message)


async def ajuda(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Apresenta o guia de uso organizado por finalidade."""

    del context

    if update.effective_message is None:
        return

    await update.effective_message.reply_text(
        HELP_TEXT,
        parse_mode=ParseMode.HTML,
    )


async def buscar(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Pesquisa pares Spot disponíveis na Binance."""

    if update.effective_message is None:
        return

    if not context.args:
        await update.effective_message.reply_text(
            "Informe o nome, ticker ou par que deseja pesquisar.\n\n"
            "Exemplos:\n"
            "/buscar link\n"
            "/buscar LTC\n"
            "/buscar ETHBTC"
        )
        return

    query = " ".join(context.args)

    try:
        matches = await get_symbol_catalog(context).search(
            query,
            limit=10,
        )
    except BinanceAPIError as error:
        await update.effective_message.reply_text(
            f"Não foi possível consultar o catálogo da Binance: {error}"
        )
        return

    if not matches:
        await update.effective_message.reply_text(
            "Nenhum par Spot ativo encontrado para essa pesquisa."
        )
        return

    lines = [
        "🔎 PARES SPOT ENCONTRADOS",
        "",
    ]

    for item in matches:
        lines.append(
            f"🪙 {item.asset_name} — {item.symbol} "
            f"({item.base_asset}/{item.quote_asset})"
        )

    lines.extend([
        "",
        "Use o par completo para escolher a cotação:",
        f"/cotacao {matches[0].symbol}",
        f"/adicionar {matches[0].symbol}",
    ])

    await update.effective_message.reply_text("\n".join(lines))


async def cotacao(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Consulta o preço e as estatísticas de uma criptomoeda."""

    if update.effective_message is None:
        return

    if len(context.args) != 1:
        await update.effective_message.reply_text(
            "Informe uma criptomoeda.\n\n"
            "Exemplo: /cotacao bitcoin"
        )
        return

    try:
        market_symbol = await resolve_market_symbol(
            context,
            context.args[0],
        )
    except BinanceAPIError as error:
        await update.effective_message.reply_text(
            f"Não foi possível consultar o catálogo da Binance: {error}"
        )
        return

    if market_symbol is None:
        await update.effective_message.reply_text(
            "Par ou ativo não encontrado entre os pares Spot ativos.\n\n"
            "Use /buscar seguido do ticker ou nome para pesquisar."
        )
        return

    symbol = market_symbol.symbol
    quote_asset = market_symbol.quote_asset
    settings = context.application.bot_data["settings"]

    try:
        ticker = await get_ticker_24h(
            symbol=symbol,
            base_url=settings.binance_base_url,
            client=getattr(settings, "http_client", None),
        )

    except BinanceAPIError as error:
        await update.effective_message.reply_text(
            f"Erro ao consultar a Binance:\n{error}"
        )
        return

    asset_display_name = market_symbol.asset_name

    if ticker.price_change_percent > 0:
        emoji = "🟢"
        percent_sign = "+"

    elif ticker.price_change_percent < 0:
        emoji = "🔴"
        percent_sign = ""

    else:
        emoji = "⚪"
        percent_sign = ""

    change_sign = "+" if ticker.price_change > 0 else ""

    message = (
        f"📊 {asset_display_name} ({ticker.symbol})\n\n"

        f"💵 Último preço:\n"
        f"{format_number(ticker.last_price)} {quote_asset}\n\n"

        f"{emoji} Variação em 24h:\n"
        f"{percent_sign}"
        f"{format_number(ticker.price_change_percent)}%\n\n"

        f"💹 Variação de preço:\n"
        f"{change_sign}"
        f"{format_number(ticker.price_change)} {quote_asset}\n\n"

        f"📈 Máxima em 24h:\n"
        f"{format_number(ticker.high_price)} {quote_asset}\n\n"

        f"📉 Mínima em 24h:\n"
        f"{format_number(ticker.low_price)} {quote_asset}\n\n"

        f"📦 Volume negociado:\n"
        f"{format_number(ticker.quote_volume)} {quote_asset}\n\n"

        "Fonte: Binance Spot"
    )

    await update.effective_message.reply_text(message)


# ============================================================
# ANÁLISE INTELIGENTE
# ============================================================

async def adicionar(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Cadastra uma criptomoeda e apresenta seu relatório técnico."""

    if update.effective_message is None:
        return

    if (
        update.effective_user is None
        or update.effective_chat is None
    ):
        return

    if len(context.args) != 1:
        await update.effective_message.reply_text(
            "Informe uma criptomoeda.\n\n"
            "Exemplos:\n"
            "/adicionar bitcoin\n"
            "/adicionar ethereum\n"
            "/adicionar solana"
        )
        return

    try:
        market_symbol = await resolve_market_symbol(
            context,
            context.args[0],
        )
    except BinanceAPIError as error:
        await update.effective_message.reply_text(
            f"Não foi possível consultar o catálogo da Binance: {error}"
        )
        return

    if market_symbol is None:
        await update.effective_message.reply_text(
            "Par ou ativo não encontrado entre os pares Spot ativos.\n\n"
            "Use /buscar seguido do ticker ou nome para pesquisar."
        )
        return

    symbol = market_symbol.symbol
    settings = context.application.bot_data["settings"]
    asset_name = market_symbol.asset_name

    created = add_watched_asset(
        db_path=settings.database_path,
        user_id=update.effective_user.id,
        chat_id=update.effective_chat.id,
        symbol=symbol,
        asset_name=asset_name,
    )

    if created:
        status_text = (
            f"✅ {asset_name} ({symbol}) cadastrada com sucesso!"
        )

    else:
        status_text = (
            f"ℹ️ {asset_name} ({symbol}) já estava cadastrada."
        )

    status_message = await update.effective_message.reply_text(
        f"{status_text}\n\n"
        "🔎 Consultando a Binance e analisando o mercado..."
    )

    try:
        analyses, classification = await analyze_asset(
            symbol=symbol,
            settings=settings,
        )

    except Exception:
        logger.exception(
            "Erro ao realizar análise inicial de %s.",
            symbol,
        )

        await status_message.edit_text(
            f"{status_text}\n\n"
            "⚠️ Não foi possível concluir a análise agora.\n"
            "O ativo continua cadastrado e será "
            "considerado pelo monitoramento."
        )

        return

    technical_report = build_technical_report(
        analyses=analyses,
        settings=settings,
    )

    # Uma única interpretação geral, considerando os seis períodos.
    general_interpretation = build_asset_interpretation(
        analyses
    )

    # Nome e símbolo vêm do catálogo interno de ativos.
    introduction = (
        f"{status_text}\n\n"
        f"🪙 <b>{asset_name} ({symbol})</b>"
    )

    # --------------------------------------------------------
    # CLASSIFICAÇÃO INDISPONÍVEL
    # --------------------------------------------------------

    if not classification.available:

        classification_reason = escape(
            str(classification.reason or "")
        )

        report = (
            "<b>ANÁLISE TÉCNICA</b>\n\n"
            f"{technical_report}\n\n"

            f"{classification_reason}\n\n"

            "O ativo continua cadastrado e será "
            "considerado pelo monitoramento.\n\n"

            "<b>INTERPRETAÇÃO GERAL DA CRIPTOMOEDA</b>\n"
            f"{general_interpretation}\n\n"

            "<b>CLASSIFICAÇÃO DO MERCADO</b> — "
            "⚪ Classificação indisponível"
        )

        complete_message = (
            f"{introduction}\n\n{report}"
        )

        if len(complete_message) <= 4000:

            await status_message.edit_text(
                complete_message,
                parse_mode=ParseMode.HTML,
            )

        else:

            await status_message.edit_text(
                f"{introduction}\n\n"
                "O relatório técnico será enviado em mensagens abaixo.",
                parse_mode=ParseMode.HTML,
            )

            report_chunks = split_telegram_message(
                report
            )

            for chunk in report_chunks:
                await update.effective_message.reply_text(
                    chunk,
                    parse_mode=ParseMode.HTML,
                )

        return

    # --------------------------------------------------------
    # CLASSIFICAÇÃO DISPONÍVEL
    # --------------------------------------------------------

    emoji = classification_emoji(
        classification.code
    )

    # A classificação fica depois da interpretação geral.
    # O título e o resultado permanecem juntos na mesma linha,
    # inclusive quando o relatório é dividido em mensagens.
    report = (
        "<b>ANÁLISE TÉCNICA</b>\n\n"
        f"{technical_report}\n\n"

        "<b>INTERPRETAÇÃO GERAL DA CRIPTOMOEDA</b>\n"
        f"{general_interpretation}\n\n"

        "<b>CLASSIFICAÇÃO DO MERCADO</b> — "
        f"{emoji} {classification.label}"
    )

    complete_message = (
        f"{introduction}\n\n{report}"
    )

    if len(complete_message) <= 4000:

        await status_message.edit_text(
            complete_message,
            parse_mode=ParseMode.HTML,
        )

    else:

        # A confirmação aparece somente nesta primeira mensagem.
        await status_message.edit_text(
            f"{introduction}\n\n"
            "O relatório técnico foi dividido "
            "em mensagens abaixo.",
            parse_mode=ParseMode.HTML,
        )

        report_chunks = split_telegram_message(
            report
        )

        for chunk in report_chunks:
            await update.effective_message.reply_text(
                chunk,
                parse_mode=ParseMode.HTML,
            )


async def ativos(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Lista as criptomoedas e apresenta ações para removê-las."""

    if update.effective_message is None:
        return

    if (
        update.effective_user is None
        or update.effective_chat is None
    ):
        return

    text, keyboard = build_assets_screen(
        context,
        update.effective_user.id,
        update.effective_chat.id,
    )

    await update.effective_message.reply_text(
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=keyboard,
    )


async def remover(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Remove uma criptomoeda do monitoramento."""

    if update.effective_message is None:
        return

    if (
        update.effective_user is None
        or update.effective_chat is None
    ):
        return

    if len(context.args) != 1:
        await update.effective_message.reply_text(
            "Informe uma criptomoeda.\n\n"
            "Exemplo: /remover bitcoin"
        )
        return

    try:
        market_symbol = await resolve_market_symbol(
            context,
            context.args[0],
        )
    except BinanceAPIError as error:
        await update.effective_message.reply_text(
            f"Não foi possível consultar o catálogo da Binance: {error}"
        )
        return

    settings = context.application.bot_data["settings"]

    if market_symbol is None:
        # Um par pode deixar de negociar na Binance depois de ter sido
        # cadastrado. Ainda assim, o usuário precisa conseguir removê-lo.
        # Para isso, procuramos apenas na própria lista do usuário e só
        # aceitamos um resultado inequívoco.
        normalized_query = normalize_symbol_query(context.args[0])

        if not normalized_query:
            await update.effective_message.reply_text(
                "Informe um ticker ou par válido para remover."
            )
            return

        base_asset = ASSET_ALIASES.get(
            normalized_query,
            normalized_query,
        )
        existing_assets = list_watched_assets(
            settings.database_path,
            update.effective_user.id,
            update.effective_chat.id,
        )
        matches = [
            asset
            for asset in existing_assets
            if (
                normalize_symbol_query(asset.symbol) == normalized_query
                or normalize_symbol_query(asset.asset_name) == normalized_query
                or any(
                    normalize_symbol_query(asset.symbol)
                    == f"{base_asset}{quote_asset}"
                    for quote_asset in QUOTE_ASSET_PRIORITY
                )
            )
        ]

        if len(matches) != 1:
            await update.effective_message.reply_text(
                "Par não encontrado entre os pares Spot ativos ou não está "
                "cadastrado.\n\n"
                "Se o ativo já estiver na sua lista, informe o par completo "
                "(por exemplo, /remover BTCUSDT)."
            )
            return

        symbol = matches[0].symbol
        asset_name = matches[0].asset_name
    else:
        symbol = market_symbol.symbol
        asset_name = market_symbol.asset_name

    removed = remove_watched_asset(
        settings.database_path,
        update.effective_user.id,
        update.effective_chat.id,
        symbol,
    )

    if not removed:
        await update.effective_message.reply_text(
            "Essa criptomoeda não está na sua lista."
        )
        return

    await update.effective_message.reply_text(
        f"✅ {asset_name} ({symbol}) removida do monitoramento."
    )


# ============================================================
# ALERTAS DE PREÇO
# ============================================================

async def alerta(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Cria um alerta personalizado de preço."""

    if update.effective_message is None:
        return

    if (
        update.effective_user is None
        or update.effective_chat is None
    ):
        return

    if len(context.args) != 3:
        await update.effective_message.reply_text(
            "Formato incorreto.\n\n"
            "Exemplos:\n"
            "/alerta bitcoin abaixo 50000\n"
            "/alerta ethereum acima 3000"
        )
        return

    asset_name = context.args[0]
    condition = context.args[1].lower()
    raw_price = context.args[2].replace(",", ".")

    try:
        market_symbol = await resolve_market_symbol(
            context,
            asset_name,
        )
    except BinanceAPIError as error:
        await update.effective_message.reply_text(
            f"Não foi possível consultar o catálogo da Binance: {error}"
        )
        return

    if market_symbol is None:
        await update.effective_message.reply_text(
            "Par ou ativo não encontrado entre os pares Spot ativos.\n\n"
            "Use /buscar para pesquisar ou informe o par completo."
        )
        return

    symbol = market_symbol.symbol
    asset_name = market_symbol.asset_name
    quote_asset = market_symbol.quote_asset

    if condition not in ("acima", "abaixo"):
        await update.effective_message.reply_text(
            "Condição inválida.\n\n"
            "Utilize 'acima' ou 'abaixo'."
        )
        return

    try:
        target_price = Decimal(raw_price)

        if (
            not target_price.is_finite()
            or target_price <= 0
        ):
            raise InvalidOperation

    except (InvalidOperation, ValueError):
        await update.effective_message.reply_text(
            "Preço inválido. Informe um número positivo.\n\n"
            "Exemplo: /alerta bitcoin abaixo 50000"
        )
        return

    direction = (
        "above" if condition == "acima"
        else "below"
    )

    settings = context.application.bot_data["settings"]

    alert_id = add_price_alert(
        db_path=settings.database_path,
        user_id=update.effective_user.id,
        chat_id=update.effective_chat.id,
        symbol=symbol,
        asset_name=asset_name,
        target_price=target_price,
        direction=direction,
    )

    await update.effective_message.reply_text(
        "✅ ALERTA CADASTRADO!\n\n"
        f"🆔 Identificação: #{alert_id}\n"
        f"🪙 Ativo: {asset_name} ({symbol})\n"
        f"🎯 Meta: {format_number(target_price)} {quote_asset}\n"
        f"📋 Condição: preço {condition}\n\n"
        f"⏱ Verificação: a cada "
        f"{settings.monitor_interval_seconds} segundos.\n\n"
        "Você receberá uma notificação quando "
        "a condição for atingida."
    )


async def alertas(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Lista os alertas e apresenta botões para gerenciá-los."""

    if update.effective_message is None:
        return

    if (
        update.effective_user is None
        or update.effective_chat is None
    ):
        return

    text, keyboard = await build_alerts_screen(
        context,
        update.effective_user.id,
        update.effective_chat.id,
    )

    await update.effective_message.reply_text(
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=keyboard,
    )


async def remover_alerta(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Exclui um alerta de preço do usuário."""

    if update.effective_message is None:
        return

    if (
        update.effective_user is None
        or update.effective_chat is None
    ):
        return

    if len(context.args) != 1:
        await update.effective_message.reply_text(
            "Informe o ID do alerta.\n\n"
            "Exemplo: /remover_alerta 1"
        )
        return

    try:
        alert_id = int(context.args[0])

        if alert_id <= 0:
            raise ValueError

    except ValueError:
        await update.effective_message.reply_text(
            "ID inválido. Informe um número inteiro positivo."
        )
        return

    settings = context.application.bot_data["settings"]

    removed = remove_price_alert(
        settings.database_path,
        update.effective_user.id,
        update.effective_chat.id,
        alert_id,
    )

    if not removed:
        await update.effective_message.reply_text(
            "Alerta não encontrado."
        )
        return

    await update.effective_message.reply_text(
        f"✅ Alerta #{alert_id} removido."
    )


async def reativar_alerta(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Reativa um alerta de preço que já foi disparado."""

    if update.effective_message is None:
        return

    if (
        update.effective_user is None
        or update.effective_chat is None
    ):
        return

    if len(context.args) != 1:
        await update.effective_message.reply_text(
            "Informe o ID do alerta.\n\n"
            "Exemplo: /reativar_alerta 1"
        )
        return

    try:
        alert_id = int(context.args[0])

        if alert_id <= 0:
            raise ValueError

    except ValueError:
        await update.effective_message.reply_text(
            "ID inválido."
        )
        return

    settings = context.application.bot_data["settings"]

    reactivated = reactivate_price_alert(
        settings.database_path,
        update.effective_user.id,
        update.effective_chat.id,
        alert_id,
    )

    if not reactivated:
        await update.effective_message.reply_text(
            "Não foi possível reativar o alerta.\n"
            "Verifique se ele existe e já foi disparado."
        )
        return

    await update.effective_message.reply_text(
        f"✅ Alerta #{alert_id} reativado!\n\n"
        "Ele será novamente verificado pelo monitor."
    )
