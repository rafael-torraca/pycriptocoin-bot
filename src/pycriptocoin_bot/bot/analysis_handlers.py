
from datetime import datetime, timezone
from decimal import Decimal

from telegram import Update
from telegram.ext import ContextTypes

from pycriptocoin_bot.market.multi_timeframe import (
    TIMEFRAMES,
    determine_market_confluence,
    get_multi_timeframe_analysis,
)

from pycriptocoin_bot.market.prices import (
    ASSET_NAMES,
    format_number,
    resolve_symbol,
)


def format_technical_value(
    value: str | None,
    decimal_places: int = 8,
) -> str:
    """Formata números decimais no padrão brasileiro."""

    if value is None:
        return "Indisponível"

    number = Decimal(value)

    if decimal_places == 2:
        return format_number(number)

    formatted = f"{number:,.{decimal_places}f}".rstrip("0").rstrip(".")

    return (
        formatted
        .replace(",", "X")
        .replace(".", ",")
        .replace("X", ".")
    )


def trend_label(
    trend: str | None,
) -> str:
    """Traduz a direção da tendência."""

    labels = {
        "bullish": "🟢 Alta",
        "bearish": "🔴 Baixa",
        "neutral": "⚪ Lateral",
    }

    return labels.get(
        trend,
        "⚪ Histórico insuficiente",
    )


def macd_position_label(
    position: str | None,
) -> str:
    """Traduz a posição da linha MACD em relação a zero."""

    labels = {
        "above_zero": "🟢 Acima de zero",
        "below_zero": "🔴 Abaixo de zero",
        "at_zero": "⚪ Na linha zero",
    }

    return labels.get(
        position,
        "⚪ Histórico insuficiente",
    )


def get_macd_position(
    payload: dict,
) -> str | None:
    """
    Obtém a posição do MACD.

    Para caches antigos, calcula a posição utilizando
    o valor da linha MACD já armazenado.
    """

    position = payload.get("macd_position")

    if position is not None:
        return position

    macd_line = payload.get("macd_line")

    if macd_line is None:
        return None

    value = Decimal(macd_line)

    if value > 0:
        return "above_zero"

    if value < 0:
        return "below_zero"

    return "at_zero"


def cross_label(
    cross: str | None,
) -> str:
    """Traduz cruzamentos de EMA."""

    labels = {
        "bullish": "🟢 Cruzamento de alta",
        "bearish": "🔴 Cruzamento de baixa",
    }

    return labels.get(
        cross,
        "⚪ Nenhum cruzamento recente",
    )


def get_rsi_description(
    value: str | None,
    oversold: Decimal,
    overbought: Decimal,
) -> str:
    """Interpreta o valor do RSI."""

    if value is None:
        return "Histórico insuficiente"

    rsi = Decimal(value)
    formatted = format_technical_value(value, 2)

    if rsi >= overbought:
        return f"{formatted} (sobrecompra)"

    if rsi <= oversold:
        return f"{formatted} (sobrevenda)"

    return f"{formatted} (região intermediária)"


def get_confluence_description(
    confluence: dict,
) -> str:
    """Monta a interpretação geral dos timeframes."""

    bullish = confluence["bullish"]
    bearish = confluence["bearish"]

    if confluence["summary"] == "bullish":

        return (
            f"🟢 Confluência de alta em "
            f"{len(bullish)}/{confluence['total']} períodos: "
            f"{', '.join(bullish)}"
        )

    if confluence["summary"] == "bearish":

        return (
            f"🔴 Confluência de baixa em "
            f"{len(bearish)}/{confluence['total']} períodos: "
            f"{', '.join(bearish)}"
        )

    if confluence["summary"] == "mixed_bullish":

        return (
            "🟢 Predomínio de alinhamentos de alta: "
            f"{len(bullish)} períodos."
        )

    if confluence["summary"] == "mixed_bearish":

        return (
            "🔴 Predomínio de alinhamentos de baixa: "
            f"{len(bearish)} períodos."
        )

    return (
        "⚪ Mercado sem confluência predominante "
        "entre os períodos."
    )


def format_close_time(
    timestamp: int,
) -> str:
    """Converte o horário do último candle para UTC."""

    date = datetime.fromtimestamp(
        timestamp / 1000,
        tz=timezone.utc,
    )

    return date.strftime("%d/%m/%Y %H:%M:%S UTC")


def build_timeframe_section(
    result: dict,
    settings,
) -> list[str]:
    """Monta a seção de um timeframe."""

    payload = result["payload"]

    interval = result["interval"]
    label = result["label"]

    if result["cached"]:
        cache_status = (
            f"Cache reutilizado: "
            f"{result['cache_age_seconds']:.0f}s"
        )
    else:
        cache_status = "Dados atualizados da Binance"

    close_price = format_technical_value(
        payload["close_price"],
        decimal_places=2,
    )

    # Compatibilidade com os dois formatos de cache.
    macd_momentum = (
        payload.get("macd_momentum")
        or payload.get("macd_trend")
    )

    # Recupera a posição do MACD.
    # Se for um cache antigo, calcula usando macd_line.
    macd_position = get_macd_position(payload)

    lines = [
        "",
        "──────────────────",
        f"⏱ {label.upper()} ({interval})",
        f"📦 {cache_status}",
        f"🕒 Último candle: "
        f"{format_close_time(payload['close_time'])}",
        f"💵 Fechamento: {close_price} USDT",
        "",
        "INDICADORES:",
        (
            f"RSI({settings.smart_rsi_period}): "
            f"{get_rsi_description(payload['rsi'], settings.smart_rsi_oversold, settings.smart_rsi_overbought)}"
        ),
        (
            f"Volume relativo: "
            f"{format_technical_value(payload['volume_ratio'], 2)}x"
            if payload["volume_ratio"] is not None
            else "Volume relativo: Indisponível"
        ),
    ]

    if payload["change_5_candles"] is not None:

        change = Decimal(payload["change_5_candles"])

        change_sign = "+" if change > 0 else ""

        lines.append(
            f"Variação em 5 candles: "
            f"{change_sign}"
            f"{format_technical_value(payload['change_5_candles'], 4)}%"
        )

    else:
        lines.append(
            "Variação em 5 candles: Indisponível"
        )

    lines.extend([
        "",
        "MÉDIAS EXPONENCIAIS:",
    ])

    ema_values = [
        (
            settings.technical_ema_short_period,
            payload["ema_short"],
        ),
        (
            settings.technical_ema_medium_period,
            payload["ema_medium"],
        ),
        (
            settings.technical_ema_long_period,
            payload["ema_long"],
        ),
    ]

    for period, value in ema_values:

        formatted = format_technical_value(
            value,
            decimal_places=2,
        )

        lines.append(
            f"EMA {period}: {formatted} USDT"
        )

    lines.extend([
        f"Tendência curta: "
        f"{trend_label(payload['short_trend'])}",

        f"Preço x EMA {settings.technical_ema_long_period}: "
        f"{trend_label(payload['long_trend'])}",

        f"Cruzamento EMA "
        f"{settings.technical_ema_short_period}/"
        f"{settings.technical_ema_medium_period}: "
        f"{cross_label(payload['ema_cross'])}",

        "",
        (
            "MACD "
            f"({settings.technical_macd_fast_period},"
            f"{settings.technical_macd_slow_period},"
            f"{settings.technical_macd_signal_period}):"
        ),

        (
            f"Linha MACD: "
            f"{format_technical_value(payload['macd_line'])}"
        ),

        (
            f"Linha de sinal: "
            f"{format_technical_value(payload['macd_signal'])}"
        ),

        (
            f"Histograma: "
            f"{format_technical_value(payload['macd_histogram'])}"
        ),

        (
            f"Momentum MACD: "
            f"{trend_label(macd_momentum)}"
        ),

        (
            f"Posição MACD: "
            f"{macd_position_label(macd_position)}"
        ),

        "",
    ])

    return lines


async def send_report(
    update: Update,
    lines: list[str],
) -> None:
    """Envia o relatório respeitando o limite de mensagens."""

    if update.effective_message is None:
        return

    chunk = ""

    for line in lines:

        candidate = (
            f"{chunk}\n{line}"
            if chunk
            else line
        )

        if len(candidate) > 3800:

            await update.effective_message.reply_text(
                chunk
            )

            chunk = line

        else:
            chunk = candidate

    if chunk:

        await update.effective_message.reply_text(
            chunk
        )


async def analise(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Realiza uma análise técnica em múltiplos timeframes."""

    if update.effective_message is None:
        return

    if len(context.args) != 1:

        await update.effective_message.reply_text(
            "Informe uma criptomoeda.\n\n"
            "Exemplos:\n"
            "/analise bitcoin\n"
            "/analise ethereum\n"
            "/analise solana"
        )

        return

    asset_name = context.args[0]

    symbol = resolve_symbol(asset_name)

    if symbol is None:

        await update.effective_message.reply_text(
            "Criptomoeda não encontrada.\n\n"
            "Disponíveis: Bitcoin, Ethereum, Solana, "
            "BNB, Cardano, XRP e Dogecoin."
        )

        return

    settings = context.application.bot_data["settings"]

    # Consulta os seis períodos.
    results = await get_multi_timeframe_analysis(
        symbol=symbol,
        settings=settings,
    )

    # Identifica a confluência entre períodos.
    confluence = determine_market_confluence(
        results
    )

    lines = [
        "📊 ANÁLISE MULTI-TIMEFRAME",
        "",
        f"🪙 Ativo: {ASSET_NAMES[symbol]} ({symbol})",
        "Fonte: Binance Spot",
        "Valores em USDT",
        "",
        "──── CONFLUÊNCIA DE MERCADO ────",
        get_confluence_description(confluence),
        "",
        (
            f"Períodos alinhados para alta: "
            f"{len(confluence['bullish'])}"
        ),
        (
            f"Períodos alinhados para baixa: "
            f"{len(confluence['bearish'])}"
        ),
    ]

    if confluence["unavailable"]:
        lines.append(
            "Períodos sem dados suficientes: "
            f"{', '.join(confluence['unavailable'])}"
        )

    for interval in TIMEFRAMES:

        result = results[interval]

        if isinstance(result, Exception):

            lines.extend([
                "",
                "──────────────────",
                f"⏱ {TIMEFRAMES[interval]['label'].upper()} "
                f"({interval})",
                f"⚠️ Falha na consulta: {result}",
            ])

            continue

        lines.extend(
            build_timeframe_section(
                result,
                settings,
            )
        )

    lines.extend([
        "──────────────────",
        "",
        "Dados calculados com candles fechados.",
        "Os indicadores de cada período são independentes.",
        "",
        "Análise técnica informativa, "
        "não é recomendação de investimento.",
    ])

    await send_report(
        update,
        lines,
    )
