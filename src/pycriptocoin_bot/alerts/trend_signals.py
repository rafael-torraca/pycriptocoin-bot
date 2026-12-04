
from dataclasses import dataclass
from decimal import Decimal

from pycriptocoin_bot.database.models import TrendSignalState


@dataclass(frozen=True)
class TrendSignal:
    """
    Representa um sinal técnico identificado.

    signal_type:
        ema_cross
        macd_cross
        rsi_exit
        volume_confirmation
        confluence

    direction:
        bullish
        bearish
    """

    signal_type: str
    direction: str


def detect_cross(
    previous_left: Decimal | None,
    previous_right: Decimal | None,
    current_left: Decimal | None,
    current_right: Decimal | None,
) -> str | None:
    """
    Detecta o cruzamento entre duas séries de indicadores.

    Retorna:
        bullish: cruzamento de baixo para cima.
        bearish: cruzamento de cima para baixo.
        None: nenhum cruzamento.
    """

    if any(
        value is None
        for value in (
            previous_left,
            previous_right,
            current_left,
            current_right,
        )
    ):
        return None

    if (
        previous_left <= previous_right
        and current_left > current_right
    ):
        return "bullish"

    if (
        previous_left >= previous_right
        and current_left < current_right
    ):
        return "bearish"

    return None


def detect_ema_cross(
    previous: TrendSignalState,
    current: TrendSignalState,
) -> str | None:
    """Detecta cruzamento entre EMA curta e EMA intermediária."""

    return detect_cross(
        previous_left=previous.ema_short,
        previous_right=previous.ema_medium,
        current_left=current.ema_short,
        current_right=current.ema_medium,
    )


def detect_macd_cross(
    previous: TrendSignalState,
    current: TrendSignalState,
) -> str | None:
    """Detecta cruzamento entre MACD e linha de sinal."""

    return detect_cross(
        previous_left=previous.macd_line,
        previous_right=previous.macd_signal,
        current_left=current.macd_line,
        current_right=current.macd_signal,
    )


def detect_rsi_exit(
    previous_rsi: Decimal | None,
    current_rsi: Decimal | None,
    oversold: Decimal,
    overbought: Decimal,
) -> str | None:
    """
    Detecta a saída do RSI das regiões extremas.

    Bullish:
        RSI estava em sobrevenda e voltou acima do limite.

    Bearish:
        RSI estava em sobrecompra e voltou abaixo do limite.
    """

    if previous_rsi is None or current_rsi is None:
        return None

    if previous_rsi <= oversold and current_rsi > oversold:
        return "bullish"

    if previous_rsi >= overbought and current_rsi < overbought:
        return "bearish"

    return None


def detect_volume_confirmation(
    volume_ratio: Decimal | None,
    change_5_candles: Decimal | None,
    volume_multiplier: Decimal,
    movement_threshold: Decimal,
) -> str | None:
    """
    Detecta movimento direcional acompanhado de volume elevado.

    Bullish:
        Volume acima do limite e variação positiva.

    Bearish:
        Volume acima do limite e variação negativa.
    """

    if volume_ratio is None or change_5_candles is None:
        return None

    if volume_ratio < volume_multiplier:
        return None

    if change_5_candles >= movement_threshold:
        return "bullish"

    if change_5_candles <= -movement_threshold:
        return "bearish"

    return None


def detect_confluence(
    signals: list[TrendSignal],
) -> list[TrendSignal]:
    """
    Identifica quando pelo menos dois sinais técnicos
    independentes apontam para a mesma direção.

    A confirmação de volume não entra nessa contagem.
    """

    independent_types = {
        "ema_cross",
        "macd_cross",
        "rsi_exit",
    }

    bullish_count = sum(
        1
        for signal in signals
        if (
            signal.signal_type in independent_types
            and signal.direction == "bullish"
        )
    )

    bearish_count = sum(
        1
        for signal in signals
        if (
            signal.signal_type in independent_types
            and signal.direction == "bearish"
        )
    )

    confluence = []

    if bullish_count >= 2:
        confluence.append(
            TrendSignal(
                signal_type="confluence",
                direction="bullish",
            )
        )

    if bearish_count >= 2:
        confluence.append(
            TrendSignal(
                signal_type="confluence",
                direction="bearish",
            )
        )

    return confluence


def detect_trend_signals(
    previous: TrendSignalState,
    current: TrendSignalState,
    volume_ratio: Decimal | None,
    change_5_candles: Decimal | None,
    rsi_oversold: Decimal,
    rsi_overbought: Decimal,
    volume_multiplier: Decimal,
    movement_threshold: Decimal,
) -> list[TrendSignal]:
    """
    Analisa dois candles fechados consecutivos.

    Identifica:
        - Cruzamento EMA.
        - Cruzamento MACD.
        - Saída do RSI de zonas extremas.
        - Movimento confirmado por volume.
        - Confluência de indicadores.

    Não gera sinais quando:
        - Os candles pertencem a ativos diferentes.
        - Os candles pertencem a timeframes diferentes.
        - O candle atual não é mais recente.
    """

    if previous.symbol != current.symbol:
        raise ValueError(
            "Os estados precisam pertencer ao mesmo ativo."
        )

    if previous.interval != current.interval:
        raise ValueError(
            "Os estados precisam pertencer ao mesmo timeframe."
        )

    if current.close_time <= previous.close_time:
        return []

    if not Decimal("0") <= rsi_oversold < rsi_overbought <= Decimal("100"):
        raise ValueError(
            "Os limites do RSI são inválidos."
        )

    signals = []

    # --------------------------------------------------
    # CRUZAMENTO DAS EMAs
    # --------------------------------------------------

    ema_direction = detect_ema_cross(
        previous,
        current,
    )

    if ema_direction is not None:
        signals.append(
            TrendSignal(
                signal_type="ema_cross",
                direction=ema_direction,
            )
        )

    # --------------------------------------------------
    # CRUZAMENTO DO MACD
    # --------------------------------------------------

    macd_direction = detect_macd_cross(
        previous,
        current,
    )

    if macd_direction is not None:
        signals.append(
            TrendSignal(
                signal_type="macd_cross",
                direction=macd_direction,
            )
        )

    # --------------------------------------------------
    # SAÍDA DO RSI DE REGIÕES EXTREMAS
    # --------------------------------------------------

    rsi_direction = detect_rsi_exit(
        previous_rsi=previous.rsi,
        current_rsi=current.rsi,
        oversold=rsi_oversold,
        overbought=rsi_overbought,
    )

    if rsi_direction is not None:
        signals.append(
            TrendSignal(
                signal_type="rsi_exit",
                direction=rsi_direction,
            )
        )

    # --------------------------------------------------
    # CONFIRMAÇÃO DE VOLUME
    # --------------------------------------------------

    volume_direction = detect_volume_confirmation(
        volume_ratio=volume_ratio,
        change_5_candles=change_5_candles,
        volume_multiplier=volume_multiplier,
        movement_threshold=movement_threshold,
    )

    if volume_direction is not None:
        signals.append(
            TrendSignal(
                signal_type="volume_confirmation",
                direction=volume_direction,
            )
        )

    # --------------------------------------------------
    # CONFLUÊNCIA
    # --------------------------------------------------

    signals.extend(
        detect_confluence(signals)
    )

    return signals
