import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from pycriptocoin_bot.bot import analysis_handlers
from pycriptocoin_bot.bot import ux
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
        "cancelar",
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



def test_menu_add_button_requests_a_ticker_with_force_reply():
    query = SimpleNamespace(
        data="menu:add",
        answer=AsyncMock(),
        edit_message_text=AsyncMock(),
        message=SimpleNamespace(reply_text=AsyncMock()),
    )
    update = SimpleNamespace(callback_query=query)
    context = SimpleNamespace(user_data={})

    asyncio.run(ux.menu_callback(update, context))

    assert context.user_data["pending_menu_action"] == "add"
    query.answer.assert_awaited_once()
    query.edit_message_text.assert_awaited_once()
    query.message.reply_text.assert_awaited_once()
    force_reply = query.message.reply_text.await_args.kwargs["reply_markup"]
    assert force_reply.input_field_placeholder == "Nome, ticker ou par"


def test_menu_text_dispatches_the_selected_action(monkeypatch):
    from pycriptocoin_bot.bot import handlers

    add_command = AsyncMock()
    monkeypatch.setattr(handlers, "cadastrar", add_command)

    message = SimpleNamespace(
        text="BTCUSDT",
        reply_text=AsyncMock(),
    )
    update = SimpleNamespace(effective_message=message)
    context = SimpleNamespace(
        user_data={"pending_menu_action": "add"},
        application=object(),
    )

    asyncio.run(ux.handle_menu_text(update, context))

    add_command.assert_awaited_once()
    forwarded_context = add_command.await_args.args[1]
    assert forwarded_context.args == ["BTCUSDT"]
    assert forwarded_context.application is context.application
    assert "pending_menu_action" not in context.user_data


def test_alerts_screen_provides_reactivate_and_remove_buttons(monkeypatch):
    from decimal import Decimal

    monkeypatch.setattr(
        ux,
        "list_price_alerts",
        lambda db_path, user_id, chat_id: [
            SimpleNamespace(
                id=7,
                direction="below",
                target_price=Decimal("50000"),
                active=False,
                asset_name="Bitcoin",
                symbol="BTCUSDT",
            )
        ],
    )

    from pycriptocoin_bot.bot import handlers

    class FakeCatalog:
        async def get_symbols(self):
            return [SimpleNamespace(symbol="BTCUSDT", quote_asset="USDT")]

    monkeypatch.setattr(
        handlers,
        "get_symbol_catalog",
        lambda context: FakeCatalog(),
    )
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={"settings": SimpleNamespace(database_path="unused.db")}
        )
    )

    text, keyboard = asyncio.run(
        ux.build_alerts_screen(
            context=context,
            user_id=10,
            chat_id=20,
        )
    )
    callback_data = {
        button.callback_data
        for row in keyboard.inline_keyboard
        for button in row
    }

    assert "Alerta #7" in text
    assert "USDT" in text
    assert "menu:alert_reactivate:7" in callback_data
    assert "menu:alert_remove:7" in callback_data
    assert "menu:alert_create" in callback_data



def test_assets_screen_offers_add_and_remove_buttons(monkeypatch):
    monkeypatch.setattr(
        ux,
        "list_watched_assets",
        lambda db_path, user_id, chat_id: [
            SimpleNamespace(asset_name="Bitcoin", symbol="BTCUSDT")
        ],
    )
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={"settings": SimpleNamespace(database_path="unused.db")}
        )
    )

    text, keyboard = ux.build_assets_screen(
        context=context,
        user_id=10,
        chat_id=20,
    )
    callback_data = {
        button.callback_data
        for row in keyboard.inline_keyboard
        for button in row
    }

    assert "Bitcoin (BTCUSDT)" in text
    assert "menu:asset_remove:BTCUSDT" in callback_data
    assert "menu:add" in callback_data


def test_menu_text_parses_the_price_alert_fields(monkeypatch):
    from pycriptocoin_bot.bot import handlers

    create_alert = AsyncMock()
    monkeypatch.setattr(handlers, "alerta", create_alert)

    message = SimpleNamespace(
        text="BTCUSDT abaixo 50000",
        reply_text=AsyncMock(),
    )
    update = SimpleNamespace(effective_message=message)
    context = SimpleNamespace(
        user_data={"pending_menu_action": "alert_create"},
        application=object(),
    )

    asyncio.run(ux.handle_menu_text(update, context))

    create_alert.assert_awaited_once()
    forwarded_context = create_alert.await_args.args[1]
    assert forwarded_context.args == ["BTCUSDT", "abaixo", "50000"]
