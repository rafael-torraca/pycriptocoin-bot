import importlib


def test_bot_handlers_module_imports_successfully():
    handlers = importlib.import_module(
        "pycriptocoin_bot.bot.handlers"
    )

    assert callable(handlers.cotacao)
    assert callable(handlers.adicionar)
    assert callable(handlers.ativos)
    assert callable(handlers.buscar)

    market_access = importlib.import_module(
        "pycriptocoin_bot.bot.market_access"
    )
    technical_reports = importlib.import_module(
        "pycriptocoin_bot.bot.technical_reports"
    )
    presentation = importlib.import_module(
        "pycriptocoin_bot.bot.presentation"
    )

    assert callable(market_access.get_symbol_catalog)
    assert callable(market_access.resolve_market_symbol)
    assert callable(technical_reports.analyze_asset)
    assert callable(technical_reports.build_technical_report)
    assert callable(presentation.classification_emoji)
    assert callable(presentation.split_telegram_message)

    analysis_handlers = importlib.import_module(
        "pycriptocoin_bot.bot.analysis_handlers"
    )
    ux = importlib.import_module("pycriptocoin_bot.bot.ux")

    assert callable(analysis_handlers.analisar)
    assert callable(ux.menu)
    assert callable(ux.menu_callback)
    assert callable(ux.configuracoes)
    assert callable(ux.cancelar)
    assert callable(ux.handle_menu_text)


def test_application_entrypoint_imports_successfully():
    entrypoint = importlib.import_module(
        "pycriptocoin_bot.__main__"
    )

    assert callable(entrypoint.main)
