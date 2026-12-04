
import pytest

from pycriptocoin_bot.market.interpretation import (
    build_asset_interpretation,
    build_multi_timeframe_interpretation,
    interpret_change,
    interpret_ema_structure,
    interpret_macd,
    interpret_rsi,
    interpret_timeframe,
    interpret_volume,
    to_decimal,
)


# ============================================================
# CONVERSÃO NUMÉRICA
# ============================================================

def test_to_decimal_converts_valid_value():
    assert str(to_decimal("25.50")) == "25.50"


@pytest.mark.parametrize(
    "value",
    [None, "invalid", "NaN", "Infinity"],
)
def test_to_decimal_returns_none_for_invalid_values(value):
    assert to_decimal(value) is None


# ============================================================
# INTERPRETAÇÃO DAS EMAs
# ============================================================

def test_interprets_bullish_ema_alignment():
    payload = {
        "short_trend": "bullish",
        "long_trend": "bullish",
    }

    result = interpret_ema_structure(payload)

    assert "alinhamento de alta" in result


def test_interprets_bearish_ema_alignment():
    payload = {
        "short_trend": "bearish",
        "long_trend": "bearish",
    }

    result = interpret_ema_structure(payload)

    assert "alinhamento de baixa" in result


def test_identifies_bullish_short_term_divergence():
    payload = {
        "short_trend": "bullish",
        "long_trend": "bearish",
    }

    result = interpret_ema_structure(payload)

    assert "Divergência" in result
    assert "recuperação de curto prazo" in result


def test_identifies_bearish_short_term_divergence():
    payload = {
        "short_trend": "bearish",
        "long_trend": "bullish",
    }

    result = interpret_ema_structure(payload)

    assert "Divergência" in result
    assert "correção de curto prazo" in result


def test_ema_interpretation_handles_missing_data():
    result = interpret_ema_structure({})

    assert "dados suficientes" in result


# ============================================================
# INTERPRETAÇÃO DO MACD
# ============================================================

def test_interprets_bullish_macd_above_zero():
    payload = {
        "macd_momentum": "bullish",
        "macd_position": "above_zero",
    }

    result = interpret_macd(payload)

    assert "acima de zero" in result
    assert "momentum" in result


def test_interprets_bullish_macd_below_zero():
    payload = {
        "macd_momentum": "bullish",
        "macd_position": "below_zero",
    }

    result = interpret_macd(payload)

    assert "melhorando" in result
    assert "abaixo de zero" in result


def test_interprets_bearish_macd_below_zero():
    payload = {
        "macd_momentum": "bearish",
        "macd_position": "below_zero",
    }

    result = interpret_macd(payload)

    assert "características negativas" in result


def test_macd_interpretation_handles_missing_data():
    result = interpret_macd({})

    assert "dados suficientes" in result


# ============================================================
# INTERPRETAÇÃO DO RSI
# ============================================================

@pytest.mark.parametrize(
    ("rsi", "expected"),
    [
        (25, "sobrevendida"),
        (30, "sobrevendida"),
        (50, "faixa intermediária"),
        (70, "sobrecomprada"),
        (80, "sobrecomprada"),
    ],
)
def test_interprets_rsi(rsi, expected):
    result = interpret_rsi({
        "rsi": rsi,
    })

    assert expected in result


def test_rsi_interpretation_handles_missing_data():
    result = interpret_rsi({})

    assert "indisponível" in result


# ============================================================
# INTERPRETAÇÃO DO VOLUME
# ============================================================

@pytest.mark.parametrize(
    ("ratio", "expected"),
    [
        (2.5, "atividade elevada"),
        (1.5, "acima"),
        (0.7, "abaixo"),
        (1.0, "próximo"),
    ],
)
def test_interprets_relative_volume(ratio, expected):
    result = interpret_volume({
        "volume_ratio": ratio,
    })

    assert expected in result


def test_volume_interpretation_handles_missing_data():
    result = interpret_volume({})

    assert "indisponível" in result


def test_volume_interpretation_uses_brazilian_decimal_separator():
    result = interpret_volume({
        "volume_ratio": 2.5,
    })

    assert "2,50x" in result


# ============================================================
# INTERPRETAÇÃO DA VARIAÇÃO
# ============================================================

def test_interprets_positive_change():
    result = interpret_change({
        "change_5_candles": 2.5,
    })

    assert "positiva" in result


def test_interprets_negative_change():
    result = interpret_change({
        "change_5_candles": -2.5,
    })

    assert "negativa" in result


def test_interprets_zero_change():
    result = interpret_change({
        "change_5_candles": 0,
    })

    assert "Não houve variação" in result


def test_change_interpretation_handles_missing_data():
    result = interpret_change({})

    assert "indisponível" in result


# ============================================================
# INTERPRETAÇÃO COMPLETA DE UM TIMEFRAME
# ============================================================

def test_interprets_complete_timeframe():
    payload = {
        "short_trend": "bearish",
        "long_trend": "bearish",
        "macd_momentum": "bullish",
        "macd_position": "below_zero",
        "rsi": 26.34,
        "volume_ratio": 2.77,
        "change_5_candles": -2.0,
    }

    result = interpret_timeframe(payload)

    assert "EMAs:" in result
    assert "MACD:" in result
    assert "RSI:" in result
    assert "Volume:" in result
    assert "Variação:" in result


def test_interprets_missing_timeframe():
    result = interpret_timeframe(None)

    assert "Dados indisponíveis" in result


# ============================================================
# INTERPRETAÇÃO MULTITEMPORAL ANTERIOR
# ============================================================

def make_analysis(
    short_trend: str,
    long_trend: str = "bearish",
) -> dict:
    """Cria uma análise simplificada para os testes."""

    return {
        "payload": {
            "short_trend": short_trend,
            "long_trend": long_trend,
        }
    }


def test_identifies_alignment_between_main_timeframes():
    analyses = {
        "1d": make_analysis("bearish"),
        "4h": make_analysis("bearish"),
        "1h": make_analysis("bearish"),
    }

    result = build_multi_timeframe_interpretation(
        analyses
    )

    assert "Alinhamento principal" in result
    assert "baixa" in result


def test_identifies_divergence_between_main_timeframes():
    analyses = {
        "1d": make_analysis("bearish"),
        "4h": make_analysis("bearish"),
        "1h": make_analysis("bullish"),
    }

    result = build_multi_timeframe_interpretation(
        analyses
    )

    assert "Divergência entre os períodos principais" in result


def test_identifies_fifteen_minute_divergence():
    analyses = {
        "1d": make_analysis("bearish"),
        "4h": make_analysis("bearish"),
        "1h": make_analysis("bearish"),
        "15m": make_analysis("bullish"),
    }

    result = build_multi_timeframe_interpretation(
        analyses
    )

    assert "Divergência de curto prazo" in result
    assert "15m" in result


def test_identifies_auxiliary_timeframe_divergence():
    analyses = {
        "1d": make_analysis("bearish"),
        "4h": make_analysis("bearish"),
        "1h": make_analysis("bearish"),
        "5m": make_analysis("bullish"),
        "1m": make_analysis("bullish"),
    }

    result = build_multi_timeframe_interpretation(
        analyses
    )

    assert "Movimento auxiliar divergente" in result
    assert "5m: Alta" in result
    assert "1m: Alta" in result


def test_auxiliary_timeframes_do_not_change_main_alignment():
    analyses = {
        "1d": make_analysis("bearish"),
        "4h": make_analysis("bearish"),
        "1h": make_analysis("bearish"),
        "5m": make_analysis("bullish"),
        "1m": make_analysis("bullish"),
    }

    result = build_multi_timeframe_interpretation(
        analyses
    )

    assert "Alinhamento principal" in result
    assert "Movimento auxiliar divergente" in result


def test_multi_timeframe_interpretation_handles_insufficient_data():
    result = build_multi_timeframe_interpretation({})

    assert "Não há dados suficientes" in result


# ============================================================
# INTERPRETAÇÃO GERAL DA CRIPTOMOEDA
# ============================================================

def make_complete_analysis(
    short_trend: str = "bearish",
    long_trend: str = "bearish",
    macd_momentum: str = "bearish",
    macd_position: str = "below_zero",
    rsi: float = 45,
    volume_ratio: float = 1.2,
    change_5_candles: float = -1.0,
    ema_cross: str | None = None,
) -> dict:
    """Cria um payload completo para testar a interpretação geral."""

    return {
        "payload": {
            "short_trend": short_trend,
            "long_trend": long_trend,
            "macd_momentum": macd_momentum,
            "macd_position": macd_position,
            "rsi": rsi,
            "volume_ratio": volume_ratio,
            "change_5_candles": change_5_candles,
            "ema_cross": ema_cross,
        }
    }


def test_builds_general_interpretation_from_all_timeframes():
    analyses = {
        "1d": make_complete_analysis(),
        "4h": make_complete_analysis(),
        "1h": make_complete_analysis(),
        "15m": make_complete_analysis(),
        "5m": make_complete_analysis(
            short_trend="bullish",
            macd_momentum="bullish",
            change_5_candles=0.50,
        ),
        "1m": make_complete_analysis(),
    }

    result = build_asset_interpretation(
        analyses
    )

    assert "predominância de baixa" in result
    assert "MACD mostra momentum" in result
    assert "RSI" in result
    assert "volume relativo" in result.lower()
    assert "Variação acumulada" in result
    assert "períodos auxiliares divergem" in result


def test_general_interpretation_identifies_oversold_rsi():
    analyses = {
        "1d": make_complete_analysis(rsi=45),
        "4h": make_complete_analysis(rsi=40),
        "1h": make_complete_analysis(rsi=25),
    }

    result = build_asset_interpretation(
        analyses
    )

    assert "sobrevendida" in result
    assert "1h" in result


def test_general_interpretation_identifies_overbought_rsi():
    analyses = {
        "1d": make_complete_analysis(rsi=75),
        "4h": make_complete_analysis(rsi=60),
        "1h": make_complete_analysis(rsi=55),
    }

    result = build_asset_interpretation(
        analyses
    )

    assert "sobrecomprada" in result
    assert "diário" in result


def test_general_interpretation_formats_volume_in_brazilian_style():
    analyses = {
        "1d": make_complete_analysis(volume_ratio=2.5),
        "4h": make_complete_analysis(volume_ratio=1.5),
        "1h": make_complete_analysis(volume_ratio=0.5),
    }

    result = build_asset_interpretation(
        analyses
    )

    assert "2,50x" in result
    assert "1,50x" in result
    assert "0,50x" in result


def test_general_interpretation_formats_change_in_brazilian_style():
    analyses = {
        "1d": make_complete_analysis(change_5_candles=-2.5),
        "4h": make_complete_analysis(change_5_candles=1.25),
        "1h": make_complete_analysis(change_5_candles=-0.5),
    }

    result = build_asset_interpretation(
        analyses
    )

    assert "1d: -2,50%" in result
    assert "4h: +1,25%" in result
    assert "1h: -0,50%" in result
    assert "Há divergência nas variações recentes" in result


def test_general_interpretation_identifies_ema_crosses():
    analyses = {
        "1d": make_complete_analysis(
            ema_cross="bullish",
        ),
        "4h": make_complete_analysis(
            ema_cross="bearish",
        ),
        "1h": make_complete_analysis(),
    }

    result = build_asset_interpretation(
        analyses
    )

    assert "cruzamentos recentes das EMAs" in result
    assert "diário: cruzamento de alta" in result
    assert "4h: cruzamento de baixa" in result


def test_general_interpretation_identifies_auxiliary_divergence():
    analyses = {
        "1d": make_complete_analysis(
            short_trend="bearish",
        ),
        "4h": make_complete_analysis(
            short_trend="bearish",
        ),
        "1h": make_complete_analysis(
            short_trend="bearish",
        ),
        "5m": make_complete_analysis(
            short_trend="bullish",
        ),
        "1m": make_complete_analysis(
            short_trend="bullish",
        ),
    }

    result = build_asset_interpretation(
        analyses
    )

    assert "períodos auxiliares divergem" in result
    assert "5m: alta" in result
    assert "1m: alta" in result


def test_general_interpretation_handles_missing_data():
    result = build_asset_interpretation({})

    assert "Não há dados técnicos suficientes" in result


def test_general_interpretation_handles_partial_data():
    analyses = {
        "1h": make_complete_analysis(
            rsi=25,
            volume_ratio=2.5,
        ),
    }

    result = build_asset_interpretation(
        analyses
    )

    assert "RSI" in result
    assert "sobrevendida" in result
    assert "2,50x" in result
