import importlib


def test_bot_handlers_module_imports_successfully():
    handlers = importlib.import_module(
        "pycriptocoin_bot.bot.handlers"
    )

    assert callable(handlers.preco)
    assert callable(handlers.cadastrar)
    assert callable(handlers.buscar)


def test_application_entrypoint_imports_successfully():
    entrypoint = importlib.import_module(
        "pycriptocoin_bot.__main__"
    )

    assert callable(entrypoint.main)
