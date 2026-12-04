
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any


# ============================================================
# CONFIGURAÇÕES DO CLASSIFICADOR
# ============================================================

# Os quatro períodos que participam da pontuação principal.
TIMEFRAME_WEIGHTS = {
    "1d": Decimal("40"),
    "4h": Decimal("35"),
    "1h": Decimal("20"),
    "15m": Decimal("5"),
}

# Os seis períodos que podem ser avaliados.
ALL_TIMEFRAMES = (
    "1m",
    "5m",
    "15m",
    "1h",
    "4h",
    "1d",
)

# Peso de cada grupo de indicadores dentro de um timeframe.
COMPONENT_WEIGHTS = {
    "structure": Decimal("0.40"),
    "momentum": Decimal("0.30"),
    "rsi": Decimal("0.20"),
    "change": Decimal("0.10"),
}

# Variação de referência para normalização dos últimos
# cinco candles de cada período.
#
# São limites experimentais, ainda não calibrados
# por backtesting.
CHANGE_REFERENCE_PERCENT = {
    "1m": Decimal("0.08"),
    "5m": Decimal("0.15"),
    "15m": Decimal("0.25"),
    "1h": Decimal("0.50"),
    "4h": Decimal("1.00"),
    "1d": Decimal("2.00"),
}

# Confirmação de volume. Mantém o valor definido no .env.
VOLUME_CONFIRMATION_MULTIPLIER = Decimal("2.0")


# ============================================================
# CLASSIFICAÇÕES
# ============================================================

CLASSIFICATION_LABELS = {
    "strong_bullish": "Forte tendência de alta",
    "bullish": "Tendência de alta",
    "early_recovery": "Recuperação inicial",
    "sideways": "Mercado lateralizado",
    "correction": "Correção",
    "bearish": "Tendência de baixa",
    "strong_bearish": "Forte tendência de baixa",
    "insufficient_data": "Dados insuficientes",
}


# ============================================================
# ESTRUTURAS DE RESULTADO
# ============================================================

@dataclass(frozen=True)
class TimeframeAssessment:
    """Resultado da avaliação de um timeframe."""

    interval: str
    score: Decimal
    components: dict[str, Decimal]
    volume_confirmed: bool


@dataclass(frozen=True)
class MarketClassification:
    """Resultado consolidado da classificação de mercado."""

    code: str
    label: str
    score: Decimal | None
    assessments: dict[str, TimeframeAssessment]
    reason: str
    available: bool


# ============================================================
# FUNÇÕES AUXILIARES
# ============================================================

def to_decimal(value: Any) -> Decimal | None:
    """Converte um valor em Decimal de maneira segura."""

    if value is None:
        return None

    try:
        result = (
            value
            if isinstance(value, Decimal)
            else Decimal(str(value))
        )

    except (
        InvalidOperation,
        TypeError,
        ValueError,
    ):
        return None

    if not result.is_finite():
        return None

    return result


def clamp(
    value: Decimal,
    minimum: Decimal = Decimal("-1"),
    maximum: Decimal = Decimal("1"),
) -> Decimal:
    """Limita um valor a um intervalo."""

    return max(
        minimum,
        min(maximum, value),
    )


def direction_to_score(
    direction: Any,
) -> Decimal | None:
    """Converte uma direção textual em pontuação."""

    directions = {
        "bullish": Decimal("1"),
        "bearish": Decimal("-1"),
        "neutral": Decimal("0"),
    }

    if not isinstance(direction, str):
        return None

    return directions.get(direction.lower())


def compare_values(
    first: Decimal | None,
    second: Decimal | None,
) -> Decimal | None:
    """Compara dois valores e retorna sua direção."""

    if first is None or second is None:
        return None

    if first > second:
        return Decimal("1")

    if first < second:
        return Decimal("-1")

    return Decimal("0")


def get_payload(
    analysis: Any,
) -> Mapping[str, Any] | None:
    """Extrai o payload de uma análise disponível."""

    if not isinstance(analysis, Mapping):
        return None

    payload = analysis.get("payload")

    if not isinstance(payload, Mapping):
        return None

    return payload


# ============================================================
# AVALIAÇÃO DAS EMAS
# ============================================================

def calculate_structure_score(
    payload: Mapping[str, Any],
) -> Decimal | None:
    """
    Avalia a estrutura da tendência.

    Considera:
        - EMA curta em relação à EMA intermediária.
        - Preço em relação à EMA longa.
    """

    short_score = direction_to_score(
        payload.get("short_trend")
    )

    # Recupera a direção caso o campo não esteja disponível.
    if short_score is None:
        short_score = compare_values(
            to_decimal(payload.get("ema_short")),
            to_decimal(payload.get("ema_medium")),
        )

    long_score = direction_to_score(
        payload.get("long_trend")
    )

    # Recupera a direção pelo preço e EMA longa.
    if long_score is None:
        long_score = compare_values(
            to_decimal(payload.get("close_price")),
            to_decimal(payload.get("ema_long")),
        )

    available_scores = [
        score
        for score in (
            short_score,
            long_score,
        )
        if score is not None
    ]

    if not available_scores:
        return None

    return sum(
        available_scores,
        Decimal("0"),
    ) / Decimal(len(available_scores))


# ============================================================
# AVALIAÇÃO DO MACD
# ============================================================

def calculate_momentum_score(
    payload: Mapping[str, Any],
) -> Decimal | None:
    """
    Avalia o momentum do MACD.

    O momentum tem maior peso que a posição em relação
    à linha zero.
    """

    momentum = direction_to_score(
        payload.get(
            "macd_momentum",
            payload.get("macd_trend"),
        )
    )

    macd_line = to_decimal(
        payload.get("macd_line")
    )

    macd_signal = to_decimal(
        payload.get("macd_signal")
    )

    # Calcula o momentum caso falte o campo textual.
    if momentum is None:
        momentum = compare_values(
            macd_line,
            macd_signal,
        )

    position = None

    position_value = payload.get("macd_position")

    if isinstance(position_value, str):
        positions = {
            "above_zero": Decimal("1"),
            "below_zero": Decimal("-1"),
            "at_zero": Decimal("0"),
        }

        position = positions.get(
            position_value.lower()
        )

    # Recupera a posição diretamente pelo MACD.
    if position is None and macd_line is not None:

        if macd_line > 0:
            position = Decimal("1")

        elif macd_line < 0:
            position = Decimal("-1")

        else:
            position = Decimal("0")

    if momentum is None and position is None:
        return None

    if momentum is None:
        return position

    if position is None:
        return momentum

    return (
        momentum * Decimal("2")
        + position
    ) / Decimal("3")


# ============================================================
# AVALIAÇÃO DO RSI
# ============================================================

def calculate_rsi_score(
    payload: Mapping[str, Any],
) -> Decimal | None:
    """
    Transforma o RSI em uma pontuação entre -1 e +1.

    RSI 50 = neutro.
    RSI 70 ou superior = pontuação positiva máxima.
    RSI 30 ou inferior = pontuação negativa máxima.

    RSI elevado não significa automaticamente reversão.
    Ele também pode acompanhar tendências fortes.
    """

    rsi = to_decimal(
        payload.get("rsi")
    )

    if rsi is None or not Decimal("0") <= rsi <= Decimal("100"):
        return None

    return clamp(
        (rsi - Decimal("50")) / Decimal("20")
    )


# ============================================================
# AVALIAÇÃO DA VARIAÇÃO DO PREÇO
# ============================================================

def calculate_change_score(
    payload: Mapping[str, Any],
    interval: str,
) -> Decimal | None:
    """
    Normaliza a variação percentual dos últimos cinco candles.

    O limite de referência depende do timeframe.
    """

    change = to_decimal(
        payload.get("change_5_candles")
    )

    reference = CHANGE_REFERENCE_PERCENT.get(
        interval
    )

    if change is None or reference is None:
        return None

    return clamp(
        change / reference
    )


# ============================================================
# PONTUAÇÃO DE UM TIMEFRAME
# ============================================================

def calculate_timeframe_assessment(
    interval: str,
    payload: Mapping[str, Any],
) -> TimeframeAssessment | None:
    """Calcula a pontuação de um único timeframe."""

    components = {
        "structure": calculate_structure_score(payload),
        "momentum": calculate_momentum_score(payload),
        "rsi": calculate_rsi_score(payload),
        "change": calculate_change_score(
            payload,
            interval,
        ),
    }

    available_components = {
        name: score
        for name, score in components.items()
        if score is not None
    }

    # Exige ao menos dois grupos de indicadores.
    if len(available_components) < 2:
        return None

    total_weight = sum(
        (
            COMPONENT_WEIGHTS[name]
            for name in available_components
        ),
        Decimal("0"),
    )

    weighted_score = sum(
        (
            score * COMPONENT_WEIGHTS[name]
            for name, score in available_components.items()
        ),
        Decimal("0"),
    )

    score = clamp(
        weighted_score / total_weight
    )

    volume_ratio = to_decimal(
        payload.get("volume_ratio")
    )

    change = to_decimal(
        payload.get("change_5_candles")
    )

    # O volume apenas confirma uma direção já identificada.
    volume_confirmed = (
        volume_ratio is not None
        and volume_ratio >= VOLUME_CONFIRMATION_MULTIPLIER
        and change is not None
        and (
            (score > 0 and change > 0)
            or
            (score < 0 and change < 0)
        )
    )

    return TimeframeAssessment(
        interval=interval,
        score=score,
        components=available_components,
        volume_confirmed=volume_confirmed,
    )


# ============================================================
# CLASSIFICAÇÃO CONSOLIDADA
# ============================================================

def determine_classification(
    market_score: Decimal,
    daily_score: Decimal,
    four_hour_score: Decimal,
    hourly_score: Decimal,
) -> tuple[str, str]:
    """
    Determina uma das sete classificações.

    A decisão considera tanto a pontuação geral quanto
    a relação entre os períodos principais.
    """

    # Recuperação:
    # O diário ainda não confirmou alta, mas 4h e 1h
    # já apresentam sinais consistentes de melhora.
    if (
        daily_score <= Decimal("0.15")
        and four_hour_score >= Decimal("0.20")
        and hourly_score >= Decimal("0.20")
        and market_score >= Decimal("-0.35")
    ):
        return (
            "early_recovery",
            "Os períodos de 4h e 1h mostram recuperação, "
            "mas o diário ainda não confirmou uma tendência de alta.",
        )

    # Correção:
    # O diário continua positivo, mas 4h e 1h apontam queda.
    if (
        daily_score >= Decimal("0.20")
        and four_hour_score <= Decimal("-0.20")
        and hourly_score <= Decimal("-0.10")
    ):
        return (
            "correction",
            "O período diário continua positivo, "
            "mas os períodos de 4h e 1h apresentam enfraquecimento.",
        )

    # Forte tendência de alta.
    if (
        market_score >= Decimal("0.65")
        and daily_score >= Decimal("0.35")
        and four_hour_score >= Decimal("0.30")
        and hourly_score >= Decimal("0.10")
    ):
        return (
            "strong_bullish",
            "Os períodos diário, 4h e 1h apresentam "
            "alinhamento comprador consistente.",
        )

    # Forte tendência de baixa.
    if (
        market_score <= Decimal("-0.65")
        and daily_score <= Decimal("-0.35")
        and four_hour_score <= Decimal("-0.30")
        and hourly_score <= Decimal("-0.10")
    ):
        return (
            "strong_bearish",
            "Os períodos diário, 4h e 1h apresentam "
            "alinhamento vendedor consistente.",
        )

    # Tendência de alta.
    if (
        market_score >= Decimal("0.25")
        and daily_score >= Decimal("0.10")
        and four_hour_score >= Decimal("0.10")
        and hourly_score >= Decimal("-0.10")
    ):
        return (
            "bullish",
            "Os períodos principais apresentam predominância compradora.",
        )

    # Tendência de baixa.
    if (
        market_score <= Decimal("-0.25")
        and daily_score <= Decimal("-0.10")
        and four_hour_score <= Decimal("-0.10")
        and hourly_score <= Decimal("0.10")
    ):
        return (
            "bearish",
            "Os períodos principais apresentam predominância vendedora.",
        )

    # Quando nenhuma condição direcional é satisfeita,
    # classificamos como mercado lateralizado.
    return (
        "sideways",
        "Não existe predominância direcional suficientemente "
        "consistente entre os períodos analisados.",
    )


# ============================================================
# FUNÇÃO PRINCIPAL
# ============================================================

def classify_market(
    analyses: Mapping[str, Any],
) -> MarketClassification:
    """
    Recebe as análises dos seis timeframes e determina
    a classificação geral do mercado.

    1d, 4h e 1h são obrigatórios para a classificação.
    15m é complementar.
    5m e 1m são apenas auxiliares.
    """

    assessments: dict[str, TimeframeAssessment] = {}

    # Avalia cada período disponível.
    for interval in ALL_TIMEFRAMES:

        payload = get_payload(
            analyses.get(interval)
        )

        if payload is None:
            continue

        assessment = calculate_timeframe_assessment(
            interval=interval,
            payload=payload,
        )

        if assessment is not None:
            assessments[interval] = assessment

    # Os períodos principais são necessários para evitar
    # uma classificação baseada em informações incompletas.
    required_timeframes = (
        "1d",
        "4h",
        "1h",
    )

    missing_timeframes = [
        interval
        for interval in required_timeframes
        if interval not in assessments
    ]

    if missing_timeframes:
        return MarketClassification(
            code="insufficient_data",
            label=CLASSIFICATION_LABELS["insufficient_data"],
            score=None,
            assessments=assessments,
            reason=(
                "Não foi possível analisar todos os períodos "
                "principais. Dados ausentes ou insuficientes: "
                + ", ".join(missing_timeframes)
                + "."
            ),
            available=False,
        )

    # Calcula a pontuação geral usando apenas os períodos
    # principais disponíveis.
    available_weight = sum(
        (
            weight
            for interval, weight in TIMEFRAME_WEIGHTS.items()
            if interval in assessments
        ),
        Decimal("0"),
    )

    weighted_score = sum(
        (
            assessments[interval].score * weight
            for interval, weight in TIMEFRAME_WEIGHTS.items()
            if interval in assessments
        ),
        Decimal("0"),
    )

    market_score = clamp(
        weighted_score / available_weight
    )

    daily_score = assessments["1d"].score
    four_hour_score = assessments["4h"].score
    hourly_score = assessments["1h"].score

    code, reason = determine_classification(
        market_score=market_score,
        daily_score=daily_score,
        four_hour_score=four_hour_score,
        hourly_score=hourly_score,
    )

    return MarketClassification(
        code=code,
        label=CLASSIFICATION_LABELS[code],
        score=market_score,
        assessments=assessments,
        reason=reason,
        available=True,
    )
