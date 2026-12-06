
from decimal import Decimal, InvalidOperation


# ============================================================
# CONFIGURAÇÕES
# ============================================================

RSI_OVERSOLD = Decimal("30")
RSI_OVERBOUGHT = Decimal("70")

TIMEFRAME_ORDER = (
    "1d",
    "4h",
    "1h",
    "15m",
    "5m",
    "1m",
)

TIMEFRAME_LABELS = {
    "1d": "diário",
    "4h": "4h",
    "1h": "1h",
    "15m": "15m",
    "5m": "5m",
    "1m": "1m",
}


# ============================================================
# FUNÇÕES AUXILIARES
# ============================================================

def to_decimal(value) -> Decimal | None:
    """Converte um valor para Decimal de forma segura."""

    if value is None:
        return None

    try:
        number = Decimal(str(value))

        if not number.is_finite():
            return None

        return number

    except (InvalidOperation, ValueError, TypeError):
        return None


def format_decimal_pt_br(
    value: Decimal,
    decimal_places: int = 2,
) -> str:
    """Formata um número no padrão brasileiro."""

    formatted = f"{value:,.{decimal_places}f}"

    return (
        formatted
        .replace(",", "X")
        .replace(".", ",")
        .replace("X", ".")
    )


def get_direction(value: str | None) -> str | None:
    """Aceita somente direções reconhecidas."""

    if value in ("bullish", "bearish", "neutral"):
        return value

    return None


def direction_label(direction: str | None) -> str:
    """Traduz a direção para português."""

    labels = {
        "bullish": "Alta",
        "bearish": "Baixa",
        "neutral": "Neutra",
    }

    return labels.get(
        direction,
        "Indisponível",
    )


def get_timeframe_payload(
    analyses: dict,
    interval: str,
) -> dict | None:
    """Obtém o payload de um período, ignorando dados inválidos."""

    result = analyses.get(interval)

    if not isinstance(result, dict):
        return None

    payload = result.get("payload")

    if not isinstance(payload, dict):
        return None

    return payload


def format_timeframe_list(
    intervals: list[str],
) -> str:
    """Transforma uma lista de períodos em texto."""

    return ", ".join(
        TIMEFRAME_LABELS.get(interval, interval)
        for interval in intervals
    )


# ============================================================
# INTERPRETAÇÃO DAS EMAs
# ============================================================


def build_asset_interpretation(
    analyses: dict,
) -> str:
    """
    Gera uma única interpretação geral da criptomoeda.

    Considera:
        - Estrutura das EMAs nos seis períodos.
        - Momentum e posição do MACD.
        - RSI.
        - Volume relativo.
        - Variação dos últimos cinco candles.
        - Cruzamentos recentes das EMAs.
        - Divergências entre períodos principais e auxiliares.

    Esta função apenas explica os indicadores. Ela não altera
    a classificação nem a pontuação do mercado.
    """

    payloads = {
        interval: get_timeframe_payload(
            analyses,
            interval,
        )
        for interval in TIMEFRAME_ORDER
    }

    available_payloads = {
        interval: payload
        for interval, payload in payloads.items()
        if payload is not None
    }

    if not available_payloads:
        return (
            "Não há dados técnicos suficientes para produzir "
            "uma interpretação geral da criptomoeda."
        )

    sections = []

    # --------------------------------------------------------
    # 1. ESTRUTURA DAS EMAs
    # --------------------------------------------------------

    main_timeframes = (
        "1d",
        "4h",
        "1h",
        "15m",
    )

    main_directions = {
        interval: get_direction(
            payloads[interval].get("short_trend")
        )
        for interval in main_timeframes
        if payloads.get(interval) is not None
        and get_direction(
            payloads[interval].get("short_trend")
        ) is not None
    }

    long_directions = {
        interval: get_direction(
            payloads[interval].get("long_trend")
        )
        for interval in main_timeframes
        if payloads.get(interval) is not None
        and get_direction(
            payloads[interval].get("long_trend")
        ) is not None
    }

    if main_directions:

        direction_details = [
            f"{TIMEFRAME_LABELS[interval]}: "
            f"{direction_label(direction).lower()}"
            for interval, direction in main_directions.items()
        ]

        direction_counts = {
            direction: list(main_directions.values()).count(direction)
            for direction in ("bullish", "bearish", "neutral")
        }

        dominant_direction = max(
            direction_counts,
            key=direction_counts.get,
        )

        dominant_count = direction_counts[dominant_direction]

        if (
            len(main_directions) >= 3
            and dominant_count >= 3
        ):

            structure_text = (
                "A estrutura das EMAs apresenta predominância de "
                f"{direction_label(dominant_direction).lower()} "
                "nos períodos principais. "
            )

        elif (
            len(main_directions) >= 2
            and len(set(main_directions.values())) > 1
        ):

            structure_text = (
                "A estrutura das EMAs está divergente entre "
                "os períodos principais. "
            )

        elif len(main_directions) >= 2:

            structure_text = (
                "Os períodos principais disponíveis apresentam "
                "uma estrutura consistente de "
                f"{direction_label(dominant_direction).lower()}. "
            )

        else:

            structure_text = (
                "Há dados de apenas um período principal. "
                "Ainda não é possível determinar uma predominância "
                "multitemporal das EMAs. "
            )

        structure_text += (
            "Leitura por período: "
            + "; ".join(direction_details)
            + "."
        )

        sections.append(structure_text)

        if long_directions:

            long_details = [
                f"{TIMEFRAME_LABELS[interval]}: "
                f"{direction_label(direction).lower()}"
                for interval, direction in long_directions.items()
            ]

            sections.append(
                "Em relação à EMA 200, a posição do preço é: "
                + "; ".join(long_details)
                + "."
            )

    else:

        sections.append(
            "Não há dados suficientes das EMAs nos períodos "
            "principais para identificar a estrutura predominante."
        )

    # --------------------------------------------------------
    # 2. MACD E MOMENTUM
    # --------------------------------------------------------

    macd_directions = {}

    for interval in TIMEFRAME_ORDER:

        payload = payloads.get(interval)

        if payload is None:
            continue

        momentum = get_direction(
            payload.get("macd_momentum")
        )

        if momentum is not None:
            macd_directions[interval] = momentum

    if macd_directions:

        main_macd = {
            interval: direction
            for interval, direction in macd_directions.items()
            if interval in ("1d", "4h", "1h", "15m")
        }

        if main_macd:

            macd_counts = {
                direction: list(main_macd.values()).count(direction)
                for direction in ("bullish", "bearish", "neutral")
            }

            dominant_macd = max(
                macd_counts,
                key=macd_counts.get,
            )

            momentum_details = [
                f"{TIMEFRAME_LABELS[interval]}: "
                f"{direction_label(direction).lower()}"
                for interval, direction in macd_directions.items()
            ]

            if macd_counts[dominant_macd] > len(main_macd) / 2:

                sections.append(
                    "O MACD mostra momentum predominantemente "
                    f"{direction_label(dominant_macd).lower()} "
                    "nos períodos principais. "
                    "Leitura por período: "
                    + "; ".join(momentum_details)
                    + "."
                )

            else:

                sections.append(
                    "O MACD apresenta sinais mistos de momentum "
                    "nos períodos principais. "
                    "Leitura por período: "
                    + "; ".join(momentum_details)
                    + "."
                )

        else:

            sections.append(
                "Há dados do MACD apenas nos períodos auxiliares."
            )

        macd_positions = {}

        for interval, payload in payloads.items():

            if payload is None:
                continue

            position = payload.get("macd_position")

            if position in (
                "above_zero",
                "below_zero",
                "at_zero",
            ):
                macd_positions[interval] = position

        if macd_positions:

            position_labels = {
                "above_zero": "acima de zero",
                "below_zero": "abaixo de zero",
                "at_zero": "na linha zero",
            }

            position_details = [
                f"{TIMEFRAME_LABELS[interval]}: "
                f"{position_labels[position]}"
                for interval, position in macd_positions.items()
            ]

            sections.append(
                "Posição do MACD em relação à linha zero: "
                + "; ".join(position_details)
                + "."
            )

    else:

        sections.append(
            "Não há dados suficientes do MACD para avaliar "
            "o momentum da criptomoeda."
        )

    # --------------------------------------------------------
    # 3. RSI
    # --------------------------------------------------------

    rsi_values = {}

    for interval, payload in payloads.items():

        if payload is None:
            continue

        rsi = to_decimal(
            payload.get("rsi")
        )

        if rsi is not None:
            rsi_values[interval] = rsi

    if rsi_values:

        oversold = [
            interval
            for interval, value in rsi_values.items()
            if value <= RSI_OVERSOLD
        ]

        overbought = [
            interval
            for interval, value in rsi_values.items()
            if value >= RSI_OVERBOUGHT
        ]

        if oversold:

            sections.append(
                "O RSI indica condição tradicionalmente "
                "sobrevendida em: "
                f"{format_timeframe_list(oversold)}. "
                "Isso sinaliza pressão vendedora, mas não "
                "confirma reversão."
            )

        if overbought:

            sections.append(
                "O RSI indica condição tradicionalmente "
                "sobrecomprada em: "
                f"{format_timeframe_list(overbought)}. "
                "Isso sinaliza pressão compradora, mas não "
                "confirma reversão."
            )

        if not oversold and not overbought:

            sections.append(
                "Os valores de RSI disponíveis permanecem "
                "na faixa intermediária entre 30 e 70, "
                "sem condição tradicional de sobrecompra "
                "ou sobrevenda."
            )

    else:

        sections.append(
            "Não há valores de RSI disponíveis para interpretação."
        )

    # --------------------------------------------------------
    # 4. VOLUME RELATIVO
    # --------------------------------------------------------

    volume_values = {}

    for interval, payload in payloads.items():

        if payload is None:
            continue

        ratio = to_decimal(
            payload.get("volume_ratio")
        )

        if ratio is not None:
            volume_values[interval] = ratio

    if volume_values:

        volume_details = [
            f"{interval}: {format_decimal_pt_br(value)}x"
            for interval, value in volume_values.items()
        ]

        sections.append(
            "Volume relativo por período: "
            + "; ".join(volume_details)
            + "."
        )

        elevated_volume = [
            interval
            for interval, value in volume_values.items()
            if value > Decimal("2")
        ]

        above_average = [
            interval
            for interval, value in volume_values.items()
            if Decimal("1") < value <= Decimal("2")
        ]

        below_average = [
            interval
            for interval, value in volume_values.items()
            if value < Decimal("1")
        ]

        volume_parts = []

        if elevated_volume:
            volume_parts.append(
                "atividade superior ao dobro da referência em "
                f"{format_timeframe_list(elevated_volume)}"
            )

        if above_average:
            volume_parts.append(
                "volume acima da referência em "
                f"{format_timeframe_list(above_average)}"
            )

        if below_average:
            volume_parts.append(
                "volume abaixo da referência em "
                f"{format_timeframe_list(below_average)}"
            )

        if volume_parts:

            sections.append(
                "Quanto à atividade, observa-se "
                + "; ".join(volume_parts)
                + ". Volume elevado indica maior atividade, "
                "mas não revela sozinho se a pressão é compradora "
                "ou vendedora."
            )

        else:

            sections.append(
                "O volume dos períodos disponíveis está próximo "
                "da referência utilizada."
            )

    else:

        sections.append(
            "Não há dados de volume relativo disponíveis."
        )

    # --------------------------------------------------------
    # 5. VARIAÇÃO DOS ÚLTIMOS CINCO CANDLES
    # --------------------------------------------------------

    changes = {}

    for interval, payload in payloads.items():

        if payload is None:
            continue

        change = to_decimal(
            payload.get("change_5_candles")
        )

        if change is not None:
            changes[interval] = change

    if changes:

        negative_changes = [
            interval
            for interval, value in changes.items()
            if value < 0
        ]

        positive_changes = [
            interval
            for interval, value in changes.items()
            if value > 0
        ]

        variation_details = []

        for interval, value in changes.items():

            formatted = format_decimal_pt_br(
                abs(value)
            )

            sign = "+" if value > 0 else ""

            if value < 0:
                sign = "-"

            variation_details.append(
                f"{interval}: {sign}{formatted}%"
            )

        sections.append(
            "Variação acumulada dos últimos cinco candles "
            "por período: "
            + "; ".join(variation_details)
            + "."
        )

        if positive_changes and negative_changes:

            sections.append(
                "Há divergência nas variações recentes: "
                "alguns períodos apresentam movimento positivo, "
                "enquanto outros permanecem negativos."
            )

    else:

        sections.append(
            "Não há dados de variação dos últimos cinco candles."
        )

    # --------------------------------------------------------
    # 6. CRUZAMENTOS RECENTES DAS EMAs
    # --------------------------------------------------------

    crosses = []

    for interval, payload in payloads.items():

        if payload is None:
            continue

        cross = payload.get("ema_cross")

        if cross in ("bullish", "bearish"):

            cross_label = (
                "alta" if cross == "bullish"
                else "baixa"
            )

            crosses.append(
                f"{TIMEFRAME_LABELS[interval]}: "
                f"cruzamento de {cross_label}"
            )

    if crosses:

        sections.append(
            "Foram identificados cruzamentos recentes das EMAs: "
            + "; ".join(crosses)
            + ". Eles complementam a leitura, mas não determinam "
            "sozinhos uma reversão."
        )

    else:

        sections.append(
            "Não foram identificados cruzamentos recentes "
            "das EMAs nos períodos disponíveis."
        )

    # --------------------------------------------------------
    # 7. CONTEXTO DOS PERÍODOS AUXILIARES
    # --------------------------------------------------------

    auxiliary_differences = []

    payload_1h = payloads.get("1h")

    reference_direction = get_direction(
        payload_1h.get("short_trend")
        if payload_1h is not None
        else None
    )

    if reference_direction is not None:

        for interval in ("5m", "1m"):

            payload = payloads.get(interval)

            if payload is None:
                continue

            direction = get_direction(
                payload.get("short_trend")
            )

            if (
                direction is not None
                and direction != reference_direction
            ):
                auxiliary_differences.append(
                    f"{interval}: "
                    f"{direction_label(direction).lower()}"
                )

    if auxiliary_differences:

        sections.append(
            "Os períodos auxiliares divergem da estrutura de 1h: "
            + "; ".join(auxiliary_differences)
            + ". Esses movimentos podem representar oscilações "
            "de curtíssimo prazo."
        )

    return "\n\n".join(sections)
