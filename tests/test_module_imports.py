import importlib


def test_telegram_handlers_are_split_by_feature():
    general = importlib.import_module(
        "pycriptocoin_bot.interfaces.telegram.handlers.general"
    )
    cryptocurrencies = importlib.import_module(
        "pycriptocoin_bot.interfaces.telegram.handlers.cryptocurrencies"
    )
    quotes = importlib.import_module(
        "pycriptocoin_bot.interfaces.telegram.handlers.quotes"
    )
    alerts = importlib.import_module(
        "pycriptocoin_bot.interfaces.telegram.handlers.alerts"
    )
    analysis = importlib.import_module(
        "pycriptocoin_bot.interfaces.telegram.handlers.analysis"
    )
    market = importlib.import_module(
        "pycriptocoin_bot.interfaces.telegram.handlers.market"
    )
    errors = importlib.import_module(
        "pycriptocoin_bot.interfaces.telegram.handlers.errors"
    )

    assert callable(general.start)
    assert callable(general.ajuda)
    assert callable(cryptocurrencies.buscar)
    assert callable(cryptocurrencies.adicionar)
    assert callable(cryptocurrencies.ativos)
    assert callable(cryptocurrencies.remover)
    assert callable(quotes.cotacao)
    assert callable(alerts.alerta)
    assert callable(alerts.alertas)
    assert callable(alerts.remover_alerta)
    assert callable(alerts.reativar_alerta)
    assert callable(analysis.analisar)
    assert callable(market.mercado)
    assert callable(errors.handle_error)


def test_analysis_indicators_are_separated_by_formula():
    rsi = importlib.import_module(
        "pycriptocoin_bot.features.analysis.indicators.rsi"
    )
    ema = importlib.import_module(
        "pycriptocoin_bot.features.analysis.indicators.ema"
    )
    macd = importlib.import_module(
        "pycriptocoin_bot.features.analysis.indicators.macd"
    )
    volume = importlib.import_module(
        "pycriptocoin_bot.features.analysis.indicators.volume"
    )
    price_change = importlib.import_module(
        "pycriptocoin_bot.features.analysis.indicators.price_change"
    )

    assert callable(rsi.calculate_rsi)
    assert callable(ema.calculate_ema)
    assert callable(ema.detect_ema_cross)
    assert callable(macd.calculate_macd)
    assert callable(volume.calculate_volume_ratio)
    assert callable(price_change.calculate_change_percent)


def test_application_entrypoint_imports_successfully():
    entrypoint = importlib.import_module(
        "pycriptocoin_bot.__main__"
    )

    assert callable(entrypoint.main)
