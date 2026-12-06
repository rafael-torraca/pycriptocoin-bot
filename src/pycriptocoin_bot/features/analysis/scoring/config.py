from decimal import Decimal


# Pesos dos períodos utilizados na pontuação consolidada.
TIMEFRAME_WEIGHTS = {
    "1d": Decimal("40"),
    "4h": Decimal("35"),
    "1h": Decimal("20"),
    "15m": Decimal("5"),
}

# Peso de cada grupo de indicadores dentro de um timeframe.
COMPONENT_WEIGHTS = {
    "structure": Decimal("0.40"),
    "momentum": Decimal("0.30"),
    "rsi": Decimal("0.20"),
    "change": Decimal("0.10"),
}

# Referência de variação dos últimos cinco candles por timeframe.
# Limites experimentais, ainda não calibrados por backtesting.
CHANGE_REFERENCE_PERCENT = {
    "1m": Decimal("0.08"),
    "5m": Decimal("0.15"),
    "15m": Decimal("0.25"),
    "1h": Decimal("0.50"),
    "4h": Decimal("1.00"),
    "1d": Decimal("2.00"),
}

# Volume confirma uma direção já identificada; não adiciona pontos.
VOLUME_CONFIRMATION_MULTIPLIER = Decimal("2.0")
