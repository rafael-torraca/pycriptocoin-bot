"""Navegação e experiência de uso do PyCriptoCoinBot no Telegram."""

import logging
from html import escape
from types import SimpleNamespace

from telegram import (
    BotCommand,
    ForceReply,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)
from telegram.ext import ContextTypes

from pycriptocoin_bot.infrastructure.persistence.connection import (
    list_price_alerts,
    list_watched_assets,
    reactivate_price_alert,
    remove_price_alert,
    remove_watched_asset,
)
from pycriptocoin_bot.infrastructure.binance.prices import format_number
from pycriptocoin_bot.interfaces.telegram.market_access import get_symbol_catalog


logger = logging.getLogger(__name__)


BOT_COMMANDS = (
    BotCommand("start", "Iniciar o bot"),
    BotCommand("menu", "Abrir o menu principal"),
    BotCommand("cancelar", "Cancelar uma ação em andamento"),
    BotCommand("ajuda", "Ver instruções e exemplos"),
    BotCommand("adicionar", "Adicionar uma criptomoeda"),
    BotCommand("ativos", "Ver suas criptomoedas"),
    BotCommand("remover", "Remover uma criptomoeda"),
    BotCommand("analisar", "Analisar sem adicionar à lista"),
    BotCommand("mercado", "Ver o resumo do mercado"),
    BotCommand("cotacao", "Consultar preço e estatísticas"),
    BotCommand("buscar", "Pesquisar pares Spot da Binance"),
    BotCommand("alerta", "Criar um alerta de preço"),
    BotCommand("alertas", "Consultar seus alertas"),
    BotCommand("configuracoes", "Ver suas configurações"),
)


HELP_TEXT = (
    "<b>PYCRIPTOCOINBOT — GUIA RÁPIDO</b>\n\n"
    "<b>1. ACOMPANHAR CRIPTOMOEDAS</b>\n"
    "/adicionar bitcoin — adiciona o Bitcoin e apresenta a análise inicial\n"
    "/ativos — mostra suas criptomoedas acompanhadas\n"
    "/remover bitcoin — remove uma criptomoeda da sua lista\n\n"
    "<b>2. ANÁLISES E CONSULTAS</b>\n"
    "/analisar ethereum — analisa sem adicionar à sua lista\n"
    "/mercado — resume a classificação das suas criptomoedas\n"
    "/cotacao bitcoin — consulta preço e estatísticas de 24 horas\n"
    "/buscar link — pesquisa pares Spot disponíveis na Binance\n\n"
    "<b>3. ALERTAS DE PREÇO</b>\n"
    "/alerta BTCUSDT abaixo 50000 — alerta abaixo de 50.000 USDT\n"
    "/alerta ETHBTC acima 0.05 — alerta acima de 0,05 BTC\n"
    "/alertas — consulta seus alertas\n"
    "Use os botões exibidos em /alertas para remover ou reativar alertas.\n\n"
    "<b>4. CONFIGURAÇÕES</b>\n"
    "/configuracoes — consulta as notificações e preferências atuais\n"
    "/menu — volta ao menu principal\n"
    "/cancelar — interrompe uma ação iniciada pelo menu\n\n"
    "<b>DICAS</b>\n"
    "Você pode informar o nome, ticker ou par completo. Por exemplo, "
    "ETHBTC seleciona Ethereum cotado em Bitcoin. Ao informar apenas "
    "o ativo, o bot escolhe o par preferencial disponível.\n\n"
)


MAIN_MENU_TEXT = (
    "<b>PyCriptoCoinBot</b> 🪙\n\n"
    "Olá! Escolha uma opção para começar.\n\n"
    "Você pode acompanhar criptomoedas, consultar análises técnicas "
    "e configurar alertas de preço."
)


def main_menu_keyboard() -> InlineKeyboardMarkup:
    """Cria o teclado inline do menu principal."""

    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "➕ Adicionar moeda",
                    callback_data="menu:add",
                ),
                InlineKeyboardButton(
                    "📊 Analisar moeda",
                    callback_data="menu:analyze",
                ),
            ],
            [
                InlineKeyboardButton(
                    "🪙 Minhas moedas",
                    callback_data="menu:assets",
                ),
                InlineKeyboardButton(
                    "📈 Resumo do mercado",
                    callback_data="menu:market",
                ),
            ],
            [
                InlineKeyboardButton(
                    "💱 Consultar cotação",
                    callback_data="menu:quote",
                ),
                InlineKeyboardButton(
                    "🔎 Buscar ativos",
                    callback_data="menu:search",
                ),
            ],
            [
                InlineKeyboardButton(
                    "🔔 Meus alertas",
                    callback_data="menu:alerts",
                ),
                InlineKeyboardButton(
                    "⚙️ Configurações",
                    callback_data="menu:settings",
                ),
            ],
            [
                InlineKeyboardButton(
                    "❓ Ajuda",
                    callback_data="menu:help",
                ),
            ],
        ]
    )


PENDING_MENU_ACTIONS_KEY = "pending_menu_actions"


def set_pending_menu_action(
    context: ContextTypes.DEFAULT_TYPE,
    user_id: int,
    action: str,
) -> None:
    """Registra a ação pendente por usuário dentro do chat atual."""

    pending_actions = context.chat_data.setdefault(
        PENDING_MENU_ACTIONS_KEY,
        {},
    )
    pending_actions[user_id] = action


def pop_pending_menu_action(
    context: ContextTypes.DEFAULT_TYPE,
    user_id: int,
) -> str | None:
    """Consome a ação pendente do usuário no chat atual."""

    pending_actions = context.chat_data.get(PENDING_MENU_ACTIONS_KEY)
    if not isinstance(pending_actions, dict):
        return None

    action = pending_actions.pop(user_id, None)
    if not pending_actions:
        context.chat_data.pop(PENDING_MENU_ACTIONS_KEY, None)

    return action


def back_to_menu_keyboard() -> InlineKeyboardMarkup:
    """Cria um botão para retornar ao menu principal."""

    return InlineKeyboardMarkup(
        [[
            InlineKeyboardButton(
                "⬅️ Voltar ao menu",
                callback_data="menu:home",
            )
        ]]
    )


async def build_alerts_screen(
    context,
    user_id: int,
    chat_id: int,
    feedback: str | None = None,
) -> tuple[str, InlineKeyboardMarkup]:
    """Monta a lista de alertas com moeda de cotação e botões de gestão."""

    settings = context.application.bot_data["settings"]
    alerts = list_price_alerts(
        settings.database_path,
        user_id,
        chat_id,
    )

    try:
        from pycriptocoin_bot.interfaces.telegram.market_access import get_symbol_catalog

        catalog_symbols = await get_symbol_catalog(context).get_symbols()
        quote_assets = {
            item.symbol: item.quote_asset
            for item in catalog_symbols
        }
    except Exception:
        logger.exception(
            "Não foi possível consultar as moedas de cotação dos alertas."
        )
        quote_assets = {}

    lines = ["<b>🔔 SEUS ALERTAS DE PREÇO</b>", ""]
    keyboard = []

    if feedback:
        lines.extend([feedback, ""])

    if not alerts:
        lines.extend([
            "Você ainda não possui alertas.",
            "",
            "Exemplo:",
            "<code>/alerta BTCUSDT abaixo 50000</code>",
        ])
    else:
        for item in alerts:
            condition = "acima de" if item.direction == "above" else "abaixo de"
            status = "🟢 Ativo" if item.active else "⚪ Disparado / inativo"
            quote_asset = quote_assets.get(
                item.symbol,
                "cotação indisponível",
            )
            lines.extend([
                f"<b>Alerta #{item.id}</b>",
                f"{escape(item.asset_name)} ({escape(item.symbol)})",
                f"Meta: {condition} {format_number(item.target_price)} "
                f"{escape(quote_asset)}",
                f"Status: {status}",
                "",
            ])

            controls = []
            if not item.active:
                controls.append(
                    InlineKeyboardButton(
                        f"♻️ Reativar #{item.id}",
                        callback_data=f"menu:alert_reactivate:{item.id}",
                    )
                )
            controls.append(
                InlineKeyboardButton(
                    f"🗑 Remover #{item.id}",
                    callback_data=f"menu:alert_remove:{item.id}",
                )
            )
            keyboard.append(controls)

    keyboard.append([
        InlineKeyboardButton(
            "➕ Criar alerta",
            callback_data="menu:alert_create",
        )
    ])
    keyboard.append([
        InlineKeyboardButton(
            "⬅️ Voltar ao menu",
            callback_data="menu:home",
        )
    ])

    return "\n".join(lines), InlineKeyboardMarkup(keyboard)


def build_assets_screen(
    context,
    user_id: int,
    chat_id: int,
    feedback: str | None = None,
) -> tuple[str, InlineKeyboardMarkup]:
    """Monta a lista de moedas acompanhadas com ações de remoção."""

    settings = context.application.bot_data["settings"]
    assets = list_watched_assets(
        settings.database_path,
        user_id,
        chat_id,
    )

    lines = ["<b>🪙 SUAS CRIPTOMOEDAS</b>", ""]
    keyboard = []

    if feedback:
        lines.extend([feedback, ""])

    if not assets:
        lines.extend([
            "Sua lista ainda está vazia.",
            "",
            "Adicione uma moeda para começar:",
            "<code>/adicionar bitcoin</code>",
        ])
    else:
        lines.append(f"Ativos acompanhados: {len(assets)}")
        lines.append("")
        for asset in assets:
            lines.append(
                f"• {escape(asset.asset_name)} ({escape(asset.symbol)})"
            )
            keyboard.append([
                InlineKeyboardButton(
                    f"🗑 Remover {asset.symbol}",
                    callback_data=f"menu:asset_remove:{asset.symbol}",
                )
            ])

    keyboard.append([
        InlineKeyboardButton(
            "➕ Adicionar moeda",
            callback_data="menu:add",
        )
    ])
    keyboard.append([
        InlineKeyboardButton(
            "⬅️ Voltar ao menu",
            callback_data="menu:home",
        )
    ])

    return "\n".join(lines), InlineKeyboardMarkup(keyboard)


async def send_main_menu(message) -> None:
    """Envia o menu principal para uma mensagem do Telegram."""

    await message.reply_text(
        MAIN_MENU_TEXT,
        parse_mode="HTML",
        reply_markup=main_menu_keyboard(),
    )


async def menu(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Abre o menu principal e encerra uma entrada pendente."""

    if update.effective_user is not None:
        pop_pending_menu_action(context, update.effective_user.id)

    if update.effective_message is None:
        return

    await send_main_menu(update.effective_message)


async def configuracoes(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Apresenta as configurações e notificações atualmente disponíveis."""

    del context

    if update.effective_message is None:
        return

    await update.effective_message.reply_text(
        "<b>⚙️ CONFIGURAÇÕES</b>\n\n"
        "<b>Mudanças na classificação</b>\n"
        "As notificações são enviadas automaticamente quando uma "
        "mudança de classificação do mercado é confirmada.\n\n"
        "<b>Alertas de preço</b>\n"
        "Crie alertas com /alerta e consulte ou gerencie seus alertas "
        "com /alertas.\n\n"
        "<b>Relatórios programados</b>\n"
        "O agendamento de relatórios diários será disponibilizado "
        "em uma próxima atualização.",
        parse_mode="HTML",
        reply_markup=back_to_menu_keyboard(),
    )


async def menu_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Processa as ações dos botões do menu principal."""

    query = update.callback_query

    if query is None:
        return

    await query.answer()

    action = (query.data or "").partition(":")[2]

    if action == "home":
        if update.effective_user is not None:
            pop_pending_menu_action(context, update.effective_user.id)
        await query.edit_message_text(
            MAIN_MENU_TEXT,
            parse_mode="HTML",
            reply_markup=main_menu_keyboard(),
        )
        return

    if action == "assets":
        if update.effective_user is None or update.effective_chat is None:
            return

        text, keyboard = build_assets_screen(
            context,
            update.effective_user.id,
            update.effective_chat.id,
        )
        await query.edit_message_text(
            text,
            parse_mode="HTML",
            reply_markup=keyboard,
        )
        return

    if action.startswith("asset_remove:"):
        if update.effective_user is None or update.effective_chat is None:
            return

        symbol = action.partition(":")[2].upper()
        settings = context.application.bot_data["settings"]
        removed = remove_watched_asset(
            settings.database_path,
            update.effective_user.id,
            update.effective_chat.id,
            symbol,
        )
        feedback = (
            f"✅ {escape(symbol)} removida da sua lista."
            if removed
            else f"⚠️ {escape(symbol)} não foi encontrada na sua lista."
        )
        text, keyboard = build_assets_screen(
            context,
            update.effective_user.id,
            update.effective_chat.id,
            feedback=feedback,
        )
        await query.edit_message_text(
            text,
            parse_mode="HTML",
            reply_markup=keyboard,
        )
        return

    if action == "alerts":
        if update.effective_user is None or update.effective_chat is None:
            return

        text, keyboard = await build_alerts_screen(
            context,
            update.effective_user.id,
            update.effective_chat.id,
        )
        await query.edit_message_text(
            text,
            parse_mode="HTML",
            reply_markup=keyboard,
        )
        return

    if action.startswith("alert_remove:") or action.startswith("alert_reactivate:"):
        if update.effective_user is None or update.effective_chat is None:
            return

        action_name, _, raw_alert_id = action.partition(":")
        try:
            alert_id = int(raw_alert_id)
            if alert_id <= 0:
                raise ValueError
        except ValueError:
            await query.edit_message_text(
                "Identificação de alerta inválida.",
                reply_markup=back_to_menu_keyboard(),
            )
            return

        settings = context.application.bot_data["settings"]
        if action_name == "alert_remove":
            changed = remove_price_alert(
                settings.database_path,
                update.effective_user.id,
                update.effective_chat.id,
                alert_id,
            )
            feedback = (
                f"✅ Alerta #{alert_id} removido."
                if changed
                else f"⚠️ O alerta #{alert_id} não foi encontrado."
            )
        else:
            changed = reactivate_price_alert(
                settings.database_path,
                update.effective_user.id,
                update.effective_chat.id,
                alert_id,
            )
            feedback = (
                f"✅ Alerta #{alert_id} reativado."
                if changed
                else f"⚠️ O alerta #{alert_id} não pode ser reativado."
            )

        text, keyboard = await build_alerts_screen(
            context,
            update.effective_user.id,
            update.effective_chat.id,
            feedback=feedback,
        )
        await query.edit_message_text(
            text,
            parse_mode="HTML",
            reply_markup=keyboard,
        )
        return

    prompts = {
        "add": (
            "Qual criptomoeda deseja adicionar?\n"
            "Informe o nome, ticker ou par completo. Ex.: bitcoin ou BTCUSDT",
            "Nome, ticker ou par",
        ),
        "analyze": (
            "Qual criptomoeda deseja analisar?\n"
            "A consulta não adicionará o ativo à sua lista.",
            "Nome, ticker ou par",
        ),
        "quote": (
            "Qual cotação deseja consultar? Ex.: bitcoin ou ETHBTC",
            "Nome, ticker ou par",
        ),
        "search": (
            "Qual ativo deseja pesquisar na Binance? Ex.: link",
            "Nome ou ticker para pesquisar",
        ),
        "alert_create": (
            "Informe o par, a condição e o preço desejado. Ex.: BTCUSDT abaixo 50000",
            "PAR acima/abaixo PREÇO",
        ),
    }

    if action in prompts:
        prompt, placeholder = prompts[action]
        if update.effective_user is None:
            return
        set_pending_menu_action(context, update.effective_user.id, action)
        await query.edit_message_text(
            "⌨️ Vamos fazer isso. Responda à mensagem abaixo.\n"
            "Digite <code>cancelar</code> para interromper.",
            parse_mode="HTML",
            reply_markup=back_to_menu_keyboard(),
        )
        if query.message is not None:
            await query.message.reply_text(
                prompt,
                reply_markup=ForceReply(
                    input_field_placeholder=placeholder,
                ),
            )
        return

    screens = {
        "settings": (
            "<b>⚙️ CONFIGURAÇÕES E NOTIFICAÇÕES</b>\n\n"
            "• Mudanças de classificação: notificações automáticas "
            "quando a alteração é confirmada.\n"
            "• Alertas de preço: configure com /alerta e gerencie com "
            "/alertas.\n"
            "• Relatórios diários programados: serão adicionados em "
            "uma próxima atualização.\n\n"
            "Use /configuracoes para consultar esta explicação."
        ),
        "help": HELP_TEXT,
    }

    if action == "market":
        await query.edit_message_text(
            "📈 Preparando o resumo das classificações das suas moedas...",
        )
        menu_actions = context.application.bot_data.get("menu_actions", {})
        market_handler = menu_actions.get("market")
        if market_handler is None:
            await query.edit_message_text(
                "O resumo do mercado não está disponível no momento.",
                reply_markup=back_to_menu_keyboard(),
            )
            return

        await market_handler(update, context)
        return

    screen = screens.get(action)

    if screen is None:
        await query.edit_message_text(
            "Opção não reconhecida. Abra /menu para continuar.",
            reply_markup=back_to_menu_keyboard(),
        )
        return

    await query.edit_message_text(
        screen,
        parse_mode="HTML",
        reply_markup=back_to_menu_keyboard(),
    )



async def handle_menu_text(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Encaminha a resposta de um botão para o comando correspondente."""

    message = update.effective_message
    if message is None or not message.text:
        return

    if update.effective_user is None:
        return

    action = pop_pending_menu_action(
        context,
        update.effective_user.id,
    )
    if action is None:
        return

    user_input = message.text.strip()
    if not user_input:
        await message.reply_text("Informe um nome ou ticker válido.")
        return

    if user_input.casefold() == "cancelar":
        await message.reply_text(
            "Ação cancelada. Use /menu para voltar às opções."
        )
        return

    command_context = SimpleNamespace(
        args=[user_input],
        application=context.application,
    )

    menu_actions = context.application.bot_data.get("menu_actions", {})
    action_handler = menu_actions.get(action)

    if action_handler is None:
        await message.reply_text(
            "Esta ação não está disponível no momento. Use /menu para continuar."
        )
        return

    if action == "alert_create":
        command_context.args = user_input.split()

    await action_handler(update, command_context)


async def cancelar(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Cancela uma entrada solicitada pelo menu."""

    if update.effective_user is not None:
        pop_pending_menu_action(context, update.effective_user.id)

    if update.effective_message is not None:
        await update.effective_message.reply_text(
            "Ação cancelada. Use /menu para voltar às opções."
        )
