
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

from pycriptocoin_bot.market.classification import (
    classify_market,
)

from pycriptocoin_bot.market.interpretation import (
    build_asset_interpretation,
)

from pycriptocoin_bot.market.multi_timeframe import (
    get_multi_timeframe_analysis,
)

from pycriptocoin_bot.market.prices import (
    ASSET_NAMES,
    BinanceAPIError,
    format_number,
    get_ticker_24h,
    resolve_symbol,
)


logger = logging.getLogger(__name__)


# ============================================================
# APRESENTAÇÃO E AJUDA
# ============================================================

async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Apresenta o bot ao usuário."""

    if update.effective_message is None:
        return

    await update.effective_message.reply_text(
        "Olá! Seja bem-vindo ao PyCryptoCoin Alert!\n\n"
        "Sou seu assistente de monitoramento inteligente "
        "de criptomoedas.\n\n"
        "Posso acompanhar o mercado, apresentar a tendência "
        "dos ativos e enviar alertas personalizados de preço.\n\n"
        "Utilize /ajuda para conhecer os comandos."
    )



async def ajuda(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Apresenta os comandos disponíveis."""

    if update.effective_message is None:
        return

    
    await update.effective_message.reply_text(
        "<b>PyCriptoCoinBot by r.ToRRaCa</b>\n\n"

        "<b>AJUDA E INFORMAÇÕES</b>\n"
        "/start - Apresenta o bot e suas funcionalidades\n"
        "/ajuda - Exibe a lista de comandos disponíveis\n\n"

        "<b>CONSULTA DE PREÇOS</b>\n"
        "/preco bitcoin - Consulta o preço e as estatísticas do Bitcoin\n"
        "/preco ethereum - Consulta o preço e as estatísticas do Ethereum\n"
        "/preco solana - Consulta o preço e as estatísticas da Solana\n\n"

        "<b>ALERTAS DE PREÇO</b>\n"
        "/alertas - Lista todos os alertas de preço cadastrados\n"
        "/alerta bitcoin abaixo 50000 - Avisa quando o Bitcoin cair abaixo de 50.000 USDT\n"
        "/alerta bitcoin acima 60000 - Avisa quando o Bitcoin superar 60.000 USDT\n"
        "/remover_alerta 1 - Exclui o alerta de preço identificado pelo número 1\n"
        "/reativar_alerta 1 - Reativa o alerta de preço identificado pelo número 1\n\n"

        "<b>MONITORAMENTO DE CRIPTOMOEDAS</b>\n"
        "/cadastrar bitcoin - Adiciona o Bitcoin à lista de monitoramento e gera uma análise técnica\n"
        "/listar - Exibe todas as criptomoedas cadastradas para monitoramento\n"
        "/remover bitcoin - Remove o Bitcoin da lista de monitoramento\n"
        "/mercado - Apresenta um resumo das condições de mercado dos ativos acompanhados\n\n"

        "<b>OBSERVAÇÕES</b>\n"
        "Os preços e as metas dos alertas são expressos em USDT.\n"
        "Utilize ponto ou vírgula para informar casas decimais.\n"
        "Os alertas são verificados automaticamente pelo monitor.",

        parse_mode=ParseMode.HTML,
    )




# ============================================================
# FORMATAÇÃO DOS INDICADORES
# ============================================================

def format_technical_value(
    value,
    decimal_places: int = 2,
) -> str:
    """Formata valores técnicos com casas decimais fixas."""

    if value is None:
        return "Indisponível"

    try:
        number = Decimal(str(value))

        if not number.is_finite():
            return "Indisponível"

        if decimal_places < 0:
            return "Indisponível"

    except (InvalidOperation, ValueError, TypeError):
        return "Indisponível"

    formatted = f"{number:,.{decimal_places}f}"

    return (
        formatted
        .replace(",", "X")
        .replace(".", ",")
        .replace("X", ".")
    )


def format_trend_direction(
    direction: str | None,
) -> str:
    """Traduz a direção de uma tendência."""

    labels = {
        "bullish": "Alta",
        "bearish": "Baixa",
        "neutral": "Neutra",
    }

    return labels.get(
        direction,
        "Indisponível",
    )


def format_macd_position(
    position: str | None,
) -> str:
    """Traduz a posição do MACD em relação à linha zero."""

    labels = {
        "above_zero": "Acima de zero",
        "below_zero": "Abaixo de zero",
        "at_zero": "Na linha zero",
    }

    return labels.get(
        position,
        "Indisponível",
    )


def format_ema_cross(
    cross: str | None,
) -> str:
    """Traduz o último cruzamento das EMAs."""

    labels = {
        "bullish": "Cruzamento de alta recente",
        "bearish": "Cruzamento de baixa recente",
    }

    return labels.get(
        cross,
        "Nenhum cruzamento recente",
    )


def classification_emoji(
    code: str,
) -> str:
    """Retorna o emoji correspondente à classificação."""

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


# ============================================================
# DIVISÃO DE MENSAGENS DO TELEGRAM
# ============================================================

def split_telegram_message(
    message: str,
    max_length: int = 4000,
) -> list[str]:
    """
    Divide uma mensagem respeitando o limite definido.

    Preserva a ordem das linhas e evita dividir palavras
    sempre que possível.
    """

    chunks = []
    current_chunk = ""

    for line in message.splitlines():

        pieces = [line]

        # Trata linhas excepcionalmente longas.
        if len(line) > max_length:

            pieces = []
            current_piece = ""

            for word in line.split():

                if len(word) > max_length:

                    if current_piece:
                        pieces.append(current_piece)
                        current_piece = ""

                    for position in range(
                        0,
                        len(word),
                        max_length,
                    ):
                        pieces.append(
                            word[position:position + max_length]
                        )

                else:

                    candidate = (
                        f"{current_piece} {word}"
                        if current_piece
                        else word
                    )

                    if len(candidate) > max_length:
                        if current_piece:
                            pieces.append(current_piece)

                        current_piece = word

                    else:
                        current_piece = candidate

            if current_piece:
                pieces.append(current_piece)

        for piece in pieces:

            candidate = (
                f"{current_chunk}\n{piece}"
                if current_chunk
                else piece
            )

            if len(candidate) > max_length:

                if current_chunk:
                    chunks.append(current_chunk)

                current_chunk = piece

            else:
                current_chunk = candidate

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


# ============================================================
# RELATÓRIO TÉCNICO POR TIMEFRAME
# ============================================================

TIMEFRAME_REPORT_ORDER = (
    "1d",
    "4h",
    "1h",
    "15m",
    "5m",
    "1m",
)


TIMEFRAME_REPORT_LABELS = {
    "1d": "📊 <b>DIÁRIO — 1d (40% da pontuação)</b>",
    "4h": "📊 <b>4 HORAS — 4h (35% da pontuação)</b>",
    "1h": "📊 <b>1 HORA — 1h (20% da pontuação)</b>",
    "15m": "📊 <b>15 MINUTOS — 15m (5% da pontuação)</b>",
    "5m": "📊 <b>5 MINUTOS — 5m (auxiliar)</b>",
    "1m": "📊 <b>1 MINUTO — 1m (auxiliar)</b>",
}


def format_timeframe_report(
    interval: str,
    result,
    settings,
) -> str:
    """
    Monta os indicadores de um timeframe.

    Cada indicador é apresentado em sua própria linha.
    A interpretação individual foi removida: haverá somente
    uma interpretação geral ao final do relatório.
    """

    heading = TIMEFRAME_REPORT_LABELS.get(
        interval,
        interval,
    )

    if isinstance(result, Exception):
        return (
            f"{heading}\n\n"
            "⚠️ Dados indisponíveis para este período."
        )

    if not isinstance(result, dict):
        return (
            f"{heading}\n\n"
            "⚠️ Dados indisponíveis para este período."
        )

    payload = result.get("payload")

    if not isinstance(payload, dict):
        return (
            f"{heading}\n\n"
            "⚠️ Dados indisponíveis para este período."
        )

    # --------------------------------------------------------
    # EMAs
    # --------------------------------------------------------

    ema_short = format_technical_value(
        payload.get("ema_short"),
        decimal_places=2,
    )

    ema_medium = format_technical_value(
        payload.get("ema_medium"),
        decimal_places=2,
    )

    ema_long = format_technical_value(
        payload.get("ema_long"),
        decimal_places=2,
    )

    short_trend = format_trend_direction(
        payload.get("short_trend")
    )

    long_trend = format_trend_direction(
        payload.get("long_trend")
    )

    # --------------------------------------------------------
    # MACD
    # --------------------------------------------------------

    macd_line = format_technical_value(
        payload.get("macd_line"),
        decimal_places=4,
    )

    macd_signal = format_technical_value(
        payload.get("macd_signal"),
        decimal_places=4,
    )

    macd_histogram = format_technical_value(
        payload.get("macd_histogram"),
        decimal_places=4,
    )

    macd_momentum = format_trend_direction(
        payload.get(
            "macd_momentum",
            payload.get("macd_trend"),
        )
    )

    macd_position = format_macd_position(
        payload.get("macd_position")
    )

    # --------------------------------------------------------
    # RSI, VOLUME E VARIAÇÃO
    # --------------------------------------------------------

    rsi = format_technical_value(
        payload.get("rsi"),
        decimal_places=2,
    )

    volume_ratio = format_technical_value(
        payload.get("volume_ratio"),
        decimal_places=2,
    )

    change = format_technical_value(
        payload.get("change_5_candles"),
        decimal_places=2,
    )

    if change != "Indisponível" and not change.startswith("-"):
        change = f"+{change}"

    # --------------------------------------------------------
    # CRUZAMENTO DAS EMAs
    # --------------------------------------------------------

    ema_cross = format_ema_cross(
        payload.get("ema_cross")
    )

    # --------------------------------------------------------
    # RELATÓRIO FORMATADO
    # --------------------------------------------------------

    return (
        f"{heading}\n\n"

        f"📈 EMA {settings.technical_ema_short_period}: "
        f"{ema_short}\n"

        f"📈 EMA {settings.technical_ema_medium_period}: "
        f"{ema_medium}\n"

        f"📉 EMA {settings.technical_ema_long_period}: "
        f"{ema_long}\n"

        f"🔎 EMA {settings.technical_ema_short_period} x "
        f"EMA {settings.technical_ema_medium_period}: "
        f"{short_trend}\n"

        f"📍 Preço x EMA {settings.technical_ema_long_period}: "
        f"{long_trend}\n\n"

        f"📉 MACD: {macd_line}\n"
        f"📊 Sinal MACD: {macd_signal}\n"
        f"📊 Histograma MACD: {macd_histogram}\n"
        f"↗️ Momentum: {macd_momentum}\n"
        f"📍 Posição do MACD: {macd_position}\n\n"

        f"💠 RSI: {rsi}\n"
        f"📦 Volume relativo: {volume_ratio}x\n"

        f"📉 Variação dos últimos 5 candles de "
        f"{interval}: {change}%\n"

        f"🔀 Cruzamento das EMAs: {ema_cross}"
    )


def build_technical_report(
    analyses: dict,
    settings,
) -> str:
    """Monta os dados técnicos dos seis timeframes."""

    sections = []

    for interval in TIMEFRAME_REPORT_ORDER:

        result = analyses.get(interval)

        sections.append(
            format_timeframe_report(
                interval=interval,
                result=result,
                settings=settings,
            )
        )

    return "\n\n".join(sections)


# ============================================================
# CONSULTA DE PREÇOS
# ============================================================

async def preco(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Consulta o preço e as estatísticas de uma criptomoeda."""

    if update.effective_message is None:
        return

    if len(context.args) != 1:
        await update.effective_message.reply_text(
            "Informe uma criptomoeda.\n\n"
            "Exemplo: /preco bitcoin"
        )
        return

    symbol = resolve_symbol(context.args[0])

    if symbol is None:
        await update.effective_message.reply_text(
            "Criptomoeda não encontrada no catálogo.\n\n"
            "Disponíveis: Bitcoin, Ethereum, Solana, "
            "BNB, Cardano, XRP e Dogecoin."
        )
        return

    settings = context.application.bot_data["settings"]

    try:
        ticker = await get_ticker_24h(
            symbol=symbol,
            base_url=settings.binance_base_url,
        )

    except BinanceAPIError as error:
        await update.effective_message.reply_text(
            f"Erro ao consultar a Binance:\n{error}"
        )
        return

    asset_display_name = ASSET_NAMES[symbol]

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
        f"{format_number(ticker.last_price)} USDT\n\n"

        f"{emoji} Variação em 24h:\n"
        f"{percent_sign}"
        f"{format_number(ticker.price_change_percent)}%\n\n"

        f"💹 Variação de preço:\n"
        f"{change_sign}"
        f"{format_number(ticker.price_change)} USDT\n\n"

        f"📈 Máxima em 24h:\n"
        f"{format_number(ticker.high_price)} USDT\n\n"

        f"📉 Mínima em 24h:\n"
        f"{format_number(ticker.low_price)} USDT\n\n"

        f"📦 Volume negociado:\n"
        f"{format_number(ticker.quote_volume)} USDT\n\n"

        "Fonte: Binance Spot"
    )

    await update.effective_message.reply_text(message)


# ============================================================
# ANÁLISE INTELIGENTE
# ============================================================

async def analyze_asset(
    symbol: str,
    settings,
):
    """Obtém as análises dos seis períodos e classifica o mercado."""

    analyses = await get_multi_timeframe_analysis(
        symbol=symbol,
        settings=settings,
    )

    classification = classify_market(
        analyses
    )

    return analyses, classification


# ============================================================
# CADASTRO E MONITORAMENTO
# ============================================================

async def cadastrar(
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
            "/cadastrar bitcoin\n"
            "/cadastrar ethereum\n"
            "/cadastrar solana"
        )
        return

    symbol = resolve_symbol(context.args[0])

    if symbol is None:
        await update.effective_message.reply_text(
            "Criptomoeda não encontrada no catálogo."
        )
        return

    settings = context.application.bot_data["settings"]

    asset_name = ASSET_NAMES[symbol]

    created = add_watched_asset(
        db_path=settings.database_path,
        user_id=update.effective_user.id,
        chat_id=update.effective_chat.id,
        symbol=symbol,
        asset_name=asset_name,
    )

    if created:
        status_text = (
            f"✅ {asset_name} cadastrada com sucesso!"
        )

    else:
        status_text = (
            f"ℹ️ {asset_name} já estava cadastrada."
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


async def listar(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Lista as criptomoedas monitoradas pelo usuário."""

    if update.effective_message is None:
        return

    if (
        update.effective_user is None
        or update.effective_chat is None
    ):
        return

    settings = context.application.bot_data["settings"]

    assets = list_watched_assets(
        settings.database_path,
        update.effective_user.id,
        update.effective_chat.id,
    )

    if not assets:
        await update.effective_message.reply_text(
            "Você ainda não cadastrou criptomoedas.\n\n"
            "Experimente: /cadastrar bitcoin"
        )
        return

    lines = [
        "📋 CRIPTOMOEDAS MONITORADAS",
        "",
    ]

    for asset in assets:
        lines.append(
            f"🪙 {asset.asset_name} ({asset.symbol})"
        )

    await update.effective_message.reply_text(
        "\n".join(lines)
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

    symbol = resolve_symbol(context.args[0])

    if symbol is None:
        await update.effective_message.reply_text(
            "Criptomoeda não encontrada no catálogo."
        )
        return

    settings = context.application.bot_data["settings"]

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
        f"✅ {ASSET_NAMES[symbol]} removida do monitoramento."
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

    symbol = resolve_symbol(asset_name)

    if symbol is None:
        await update.effective_message.reply_text(
            "Criptomoeda não encontrada no catálogo."
        )
        return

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
        asset_name=ASSET_NAMES[symbol],
        target_price=target_price,
        direction=direction,
    )

    await update.effective_message.reply_text(
        "✅ ALERTA CADASTRADO!\n\n"
        f"🆔 Identificação: #{alert_id}\n"
        f"🪙 Ativo: {ASSET_NAMES[symbol]}\n"
        f"🎯 Meta: {format_number(target_price)} USDT\n"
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
    """Lista todos os alertas de preço do usuário."""

    if update.effective_message is None:
        return

    if (
        update.effective_user is None
        or update.effective_chat is None
    ):
        return

    settings = context.application.bot_data["settings"]

    alerts = list_price_alerts(
        settings.database_path,
        update.effective_user.id,
        update.effective_chat.id,
    )

    if not alerts:
        await update.effective_message.reply_text(
            "Você ainda não possui alertas cadastrados.\n\n"
            "Exemplo: /alerta bitcoin abaixo 50000"
        )
        return

    lines = [
        "🔔 SEUS ALERTAS DE PREÇO",
        "",
    ]

    for price_alert in alerts:

        condition = (
            "acima de" if price_alert.direction == "above"
            else "abaixo de"
        )

        status = (
            "🟢 ATIVO" if price_alert.active
            else "⚪ DISPARADO / INATIVO"
        )

        lines.extend([
            f"🆔 Alerta #{price_alert.id}",
            f"🪙 {price_alert.asset_name} ({price_alert.symbol})",
            f"🎯 {condition} "
            f"{format_number(price_alert.target_price)} USDT",
            f"📌 Status: {status}",
            "",
        ])

    await update.effective_message.reply_text(
        "\n".join(lines)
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
