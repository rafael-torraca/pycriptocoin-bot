import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from pycriptocoin_bot.bot import analysis_handlers
from pycriptocoin_bot.bot.ux import (
    BOT_COMMANDS,
    HELP_TEXT,
    main_menu_keyboard,
)


def test_primary_telegram_commands_use_user_friendly_names():
    commands = {item.command for item in BOT_COMMANDS}

    assert {
        "start",
        "menu",
        "ajuda",
        "adicionar",
        "ativos",
        "remover",
        "analisar",
        "mercado",
        "cotacao",
        "buscar",
        "alerta",
        "alertas",
        "configuracoes",
    }.issubset(commands)

    assert not {"cadastrar", "listar", "preco"}.intersection(commands)


def test_main_menu_exposes_the_main_user_actions():
    keyboard = main_menu_keyboard()
    callback_data = {
        button.callback_data
        for row in keyboard.inline_keyboard
        for button in row
    }

    assert {
        "menu:add",
        "menu:analyze",
        "menu:assets",
        "menu:market",
        "menu:quote",
        "menu:search",
        "menu:alerts",
        "menu:settings",
        "menu:help",
    }.issubset(callback_data)


def test_help_text_explains_the_new_command_vocabulary():
    assert "/adicionar bitcoin" in HELP_TEXT
    assert "/ativos" in HELP_TEXT
    assert "/analisar ethereum" in HELP_TEXT
    assert "/cotacao bitcoin" in HELP_TEXT
    assert "/cadastrar" in HELP_TEXT


def test_analisar_generates_a_report_without_registering_the_asset(monkeypatch):
    market_symbol = SimpleNamespace(
        symbol="BTCUSDT",
        asset_name="Bitcoin",
    )
    classification = SimpleNamespace(
        available=True,
        code="bullish",
        label="Tendência de alta",
    )

    async def fake_resolve_market_symbol(context, query):
        assert query == "bitcoin"
        return market_symbol

    async def fake_analyze_asset(symbol, settings):
        assert symbol == "BTCUSDT"
        return {"1d": {}}, classification

    monkeypatch.setattr(
        analysis_handlers,
        "resolve_market_symbol",
        fake_resolve_market_symbol,
    )
    monkeypatch.setattr(
        analysis_handlers,
        "analyze_asset",
        fake_analyze_asset,
    )
    monkeypatch.setattr(
        analysis_handlers,
        "build_technical_report",
        lambda analyses, settings: "Indicadores técnicos",
    )
    monkeypatch.setattr(
        analysis_handlers,
        "build_asset_interpretation",
        lambda analyses: "Interpretação geral",
    )

    status_message = SimpleNamespace(edit_text=AsyncMock())
    message = SimpleNamespace(
        reply_text=AsyncMock(return_value=status_message)
    )
    context = SimpleNamespace(
        args=["bitcoin"],
        application=SimpleNamespace(
            bot_data={"settings": object()}
        ),
    )
    update = SimpleNamespace(effective_message=message)

    asyncio.run(analysis_handlers.analisar(update, context))

    message.reply_text.assert_awaited_once()
    status_message.edit_text.assert_awaited_once()
    report = status_message.edit_text.await_args.args[0]

    assert "ANÁLISE PONTUAL" in report
    assert "Este ativo não foi adicionado à sua lista." in report
    assert "Tendência de alta" in report
