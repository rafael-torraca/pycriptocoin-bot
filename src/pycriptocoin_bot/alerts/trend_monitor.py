
import asyncio
import logging
import time

from decimal import Decimal

from telegram.error import TelegramError
from telegram.ext import Application

from pycriptocoin_bot.alerts.trend_signals import (
    TrendSignal,
    detect_trend_signals,
)

from pycriptocoin_bot.database.connection import (
    get_trend_signal_last_sent,
    get_trend_signal_state,
    save_trend_signal_notification,
    save_trend_signal_state,
)

from pycriptocoin_bot.database.models import (
    TrendAlert,
    TrendSignalState,
)

from pycriptocoin_bot.market.multi_timeframe import (
    TIMEFRAMES,
    get_timeframe_analysis,
)

from pycriptocoin_bot.market.prices import (
    ASSET_NAMES,
    format_number,
)


logger = logging.getLogger(__name__)


# Duração de cada timeframe em milissegundos.
TIMEFRAME_MILLISECONDS = {
    "1m": 60_000,
    "5m": 5 * 60_000,
    "15m": 15 * 60_000,
    "1h": 60 * 60_000,
    "4h": 4 * 60 * 60_000,
    "1d": 24 * 60 * 60_000,
}


SIGNAL_LABELS = {
    "ema_cross": "Cruzamento das médias EMA",
    "macd_cross": "Cruzamento do MACD",
    "rsi_exit": "Saída do RSI de região extrema",
    "volume_confirmation": "Movimento confirmado por volume",
    "confluence": "Confluência de indicadores",
}


def is_timeframe_due(
    previous_state: TrendSignalState | None,
    interval: str,
    current_time_ms: int,
) -> bool:
    """
    Verifica se existe possibilidade de um novo candle fechado.

    O primeiro processamento estabelece a referência.
    Nos seguintes, consulta somente quando o próximo
    fechamento esperado já passou.
    """

    if interval not in TIMEFRAME_MILLISECONDS:
        return False

    if previous_state is None:
        return True

    candle_duration = TIMEFRAME_MILLISECONDS[interval]

    next_close_time = (
        previous_state.close_time + candle_duration
    )

    return current_time_ms > next_close_time


def decimal_from_payload(
    payload: dict,
    key: str,
) -> Decimal | None:
    """Converte um valor do payload para Decimal."""

    value = payload.get(key)

    if value is None:
        return None

    return Decimal(value)


def build_trend_signal_state(
    symbol: str,
    interval: str,
    payload: dict,
) -> TrendSignalState:
    """Converte os indicadores atuais em estado persistente."""

    return TrendSignalState(
        symbol=symbol,
        interval=interval,
        close_time=int(payload["close_time"]),

        rsi=decimal_from_payload(
            payload,
            "rsi",
        ),

        ema_short=decimal_from_payload(
            payload,
            "ema_short",
        ),

        ema_medium=decimal_from_payload(
            payload,
            "ema_medium",
        ),

        macd_line=decimal_from_payload(
            payload,
            "macd_line",
        ),

        macd_signal=decimal_from_payload(
            payload,
            "macd_signal",
        ),
    )


def build_trend_signal_message(
    alert: TrendAlert,
    interval: str,
    payload: dict,
    signals: list[TrendSignal],
    settings,
) -> str:
    """Monta a mensagem de alerta técnico."""

    direction_labels = {
        "bullish": "ALTA",
        "bearish": "BAIXA",
    }

    direction_emojis = {
        "bullish": "🟢",
        "bearish": "🔴",
    }

    direction = alert.direction

    direction_label = direction_labels[direction]
    direction_emoji = direction_emojis[direction]

    timeframe_label = TIMEFRAMES[interval]["label"]

    close_price = decimal_from_payload(
        payload,
        "close_price",
    )

    rsi = decimal_from_payload(
        payload,
        "rsi",
    )

    volume_ratio = decimal_from_payload(
        payload,
        "volume_ratio",
    )

    change = decimal_from_payload(
        payload,
        "change_5_candles",
    )

    asset_name = ASSET_NAMES.get(
        alert.symbol,
        alert.asset_name,
    )

    lines = [
        f"🚨 ALERTA DE TENDÊNCIA: {direction_label}",
        "",
        f"🪙 Ativo: {asset_name} ({alert.symbol})",
        f"⏱ Período: {timeframe_label} ({interval})",
        (
            f"💵 Fechamento: "
            f"{format_number(close_price)} USDT"
            if close_price is not None
            else "💵 Fechamento: Indisponível"
        ),
        "",
        "SINAIS DETECTADOS:",
    ]

    for signal in signals:

        label = SIGNAL_LABELS.get(
            signal.signal_type,
            signal.signal_type,
        )

        lines.append(
            f"{direction_emoji} {label}"
        )

    lines.extend([
        "",
        "INDICADORES:",
        (
            f"RSI: {format_number(rsi)}"
            if rsi is not None
            else "RSI: Indisponível"
        ),
        (
            f"Volume relativo: "
            f"{format_number(volume_ratio)}x"
            if volume_ratio is not None
            else "Volume relativo: Indisponível"
        ),
        (
            f"Variação nos últimos 5 candles: "
            f"{format_number(change)}%"
            if change is not None
            else "Variação: Indisponível"
        ),
        "",
        (
            f"Cooldown: "
            f"{settings.smart_signal_cooldown_seconds} segundos"
        ),
        "",
        "Sinal calculado com candles fechados.",
        "Análise informativa, não é recomendação de investimento.",
    ])

    return "\n".join(lines)


async def notify_trend_signal(
    application: Application,
    alert: TrendAlert,
    interval: str,
    payload: dict,
    signals: list[TrendSignal],
    current_time: float,
) -> bool:
    """
    Envia os sinais respeitando o cooldown individual.

    Retorna False quando ocorre falha no envio.
    """

    settings = application.bot_data["settings"]

    if not alert.active:
        return True

    if interval not in alert.intervals:
        return True

    # Considera somente os sinais da direção assinada.
    matching_signals = [
        signal
        for signal in signals
        if signal.direction == alert.direction
    ]

    if not matching_signals:
        return True

    # Verifica o cooldown individual de cada tipo de sinal.
    ready_signals = []

    for signal in matching_signals:

        last_sent = get_trend_signal_last_sent(
            db_path=settings.database_path,
            user_id=alert.user_id,
            chat_id=alert.chat_id,
            symbol=alert.symbol,
            interval=interval,
            signal_type=signal.signal_type,
            direction=signal.direction,
        )

        if (
            last_sent is not None
            and current_time - last_sent
            < settings.smart_signal_cooldown_seconds
        ):
            continue

        ready_signals.append(signal)

    if not ready_signals:
        return True

    message = build_trend_signal_message(
        alert=alert,
        interval=interval,
        payload=payload,
        signals=ready_signals,
        settings=settings,
    )

    try:
        await application.bot.send_message(
            chat_id=alert.chat_id,
            text=message,
        )

    except TelegramError:

        logger.exception(
            "Falha ao enviar alerta de tendência "
            "para o chat %s.",
            alert.chat_id,
        )

        return False

    # Registra os sinais enviados somente após
    # a confirmação de envio pelo Telegram.
    for signal in ready_signals:

        save_trend_signal_notification(
            db_path=settings.database_path,
            user_id=alert.user_id,
            chat_id=alert.chat_id,
            symbol=alert.symbol,
            interval=interval,
            signal_type=signal.signal_type,
            direction=signal.direction,
            sent_at=current_time,
        )

    logger.info(
        "Alerta de tendência %s enviado para %s em %s.",
        alert.direction,
        alert.symbol,
        interval,
    )

    return True


async def process_timeframe(
    application: Application,
    symbol: str,
    interval: str,
    alerts: list[TrendAlert],
    current_time: float,
) -> None:
    """Processa os sinais de um ativo em um timeframe."""

    settings = application.bot_data["settings"]

    matching_alerts = [
        alert
        for alert in alerts
        if (
            alert.active
            and alert.symbol == symbol
            and interval in alert.intervals
        )
    ]

    if not matching_alerts:
        return

    # Recupera o último estado processado.
    previous_state = get_trend_signal_state(
        db_path=settings.database_path,
        symbol=symbol,
        interval=interval,
    )

    current_time_ms = int(current_time * 1000)

    # Evita consultar a Binance antes de existir
    # possibilidade de um novo candle fechado.
    if not is_timeframe_due(
        previous_state=previous_state,
        interval=interval,
        current_time_ms=current_time_ms,
    ):
        return

    try:
        # Ignora o cache para obter dados atualizados.
        result = await get_timeframe_analysis(
            symbol=symbol,
            interval=interval,
            settings=settings,
            force_refresh=True,
        )

        payload = result["payload"]

        current_state = build_trend_signal_state(
            symbol=symbol,
            interval=interval,
            payload=payload,
        )

    except Exception:

        logger.exception(
            "Não foi possível analisar %s em %s.",
            symbol,
            interval,
        )

        return

    # A primeira análise estabelece a referência.
    # Não emitimos sinais retroativos.
    if previous_state is None:

        save_trend_signal_state(
            db_path=settings.database_path,
            state=current_state,
        )

        logger.info(
            "Referência inicial de tendência registrada "
            "para %s em %s.",
            symbol,
            interval,
        )

        return

    # Não processa novamente um candle já analisado.
    if current_state.close_time <= previous_state.close_time:
        return

    volume_ratio = decimal_from_payload(
        payload,
        "volume_ratio",
    )

    change_5_candles = decimal_from_payload(
        payload,
        "change_5_candles",
    )

    # Detecta os eventos técnicos.
    signals = detect_trend_signals(
        previous=previous_state,
        current=current_state,
        volume_ratio=volume_ratio,
        change_5_candles=change_5_candles,
        rsi_oversold=settings.smart_rsi_oversold,
        rsi_overbought=settings.smart_rsi_overbought,
        volume_multiplier=settings.smart_volume_multiplier,
        movement_threshold=(
            settings.smart_movement_threshold_percent
        ),
    )

    delivery_succeeded = True

    if signals:

        logger.info(
            "%s sinais encontrados para %s em %s.",
            len(signals),
            symbol,
            interval,
        )

        for alert in matching_alerts:

            try:
                delivered = await notify_trend_signal(
                    application=application,
                    alert=alert,
                    interval=interval,
                    payload=payload,
                    signals=signals,
                    current_time=current_time,
                )

                if not delivered:
                    delivery_succeeded = False

            except Exception:

                logger.exception(
                    "Erro ao processar alerta #%s de tendência.",
                    alert.id,
                )

                delivery_succeeded = False

    # Se pelo menos uma entrega falhou, mantém o estado
    # anterior para tentar novamente no próximo ciclo.
    if not delivery_succeeded:

        logger.warning(
            "Estado de %s em %s não foi atualizado "
            "porque houve falha de notificação.",
            symbol,
            interval,
        )

        return

    # Atualiza o estado após processar os eventos.
    updated = save_trend_signal_state(
        db_path=settings.database_path,
        state=current_state,
    )

    if updated:
        logger.info(
            "Estado de tendência atualizado para %s em %s.",
            symbol,
            interval,
        )


async def process_trend_alerts(
    application: Application,
    symbol: str,
    alerts: list[TrendAlert],
    current_time: float | None = None,
) -> None:
    """
    Processa os alertas de tendência de um ativo.

    Cada timeframe é consultado uma única vez,
    independentemente da quantidade de assinantes.
    """

    if not alerts:
        return

    now = (
        time.time()
        if current_time is None
        else current_time
    )

    # Identifica os períodos solicitados para este ativo.
    intervals = {
        interval
        for alert in alerts
        if alert.active and alert.symbol == symbol
        for interval in alert.intervals
        if interval in TIMEFRAMES
    }

    if not intervals:
        return

    # Limita consultas simultâneas para evitar
    # excesso de requisições à Binance.
    semaphore = asyncio.Semaphore(3)

    async def process_one(
        interval: str,
    ) -> None:

        async with semaphore:

            await process_timeframe(
                application=application,
                symbol=symbol,
                interval=interval,
                alerts=alerts,
                current_time=now,
            )

    await asyncio.gather(
        *(
            process_one(interval)
            for interval in sorted(intervals)
        )
    )
