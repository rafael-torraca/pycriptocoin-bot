"""Navegação e experiência de uso do PyCriptoCoinBot no Telegram."""

from html import escape

from telegram import (
    BotCommand,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)
from telegram.ext import ContextTypes

from pycriptocoin_bot.database.connection import (
    list_price_alerts,
    list_watched_assets,
)


BOT_COMMANDS = (
    BotCommand("start", "Iniciar o bot"),
    BotCommand("menu", "Abrir o menu principal"),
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
    BotCommand("remover_alerta", "Excluir um alerta"),
    BotCommand("reativar_alerta", "Reativar um alerta disparado"),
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
    "/remover_alerta 1 — exclui o alerta número 1\n"
    "/reativar_alerta 1 — reativa um alerta disparado\n\n"
    "<b>4. CONFIGURAÇÕES</b>\n"
    "/configuracoes — consulta as notificações e preferências atuais\n"
    "/menu — volta ao menu principal\n\n"
    "<b>DICAS</b>\n"
    "Você pode informar o nome, ticker ou par completo. Por exemplo, "
    "ETHBTC seleciona Ethereum cotado em Bitcoin. Ao informar apenas "
    "o ativo, o bot escolhe o par preferencial disponível.\n\n"
    "Os comandos antigos /cadastrar, /listar e /preco continuam "
    "funcionando para manter a compatibilidade."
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
    """Abre o menu principal."""

    del context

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
        await query.edit_message_text(
            MAIN_MENU_TEXT,
            parse_mode="HTML",
            reply_markup=main_menu_keyboard(),
        )
        return

    if action == "assets":
        if update.effective_user is None or update.effective_chat is None:
            return

        settings = context.application.bot_data["settings"]
        assets = list_watched_assets(
            settings.database_path,
            update.effective_user.id,
            update.effective_chat.id,
        )

        if assets:
            lines = [
                "<b>🪙 SUAS CRIPTOMOEDAS</b>",
                "",
            ]
            lines.extend(
                f"• {escape(asset.asset_name)} ({escape(asset.symbol)})"
                for asset in assets
            )
            lines.extend([
                "",
                "Para adicionar outra moeda, use /adicionar.",
                "Para remover uma moeda, use /remover bitcoin.",
            ])
        else:
            lines = [
                "<b>🪙 SUAS CRIPTOMOEDAS</b>",
                "",
                "Sua lista ainda está vazia.",
                "",
                "Comece com /adicionar bitcoin.",
            ]

        await query.edit_message_text(
            "\n".join(lines),
            parse_mode="HTML",
            reply_markup=back_to_menu_keyboard(),
        )
        return

    if action == "alerts":
        if update.effective_user is None or update.effective_chat is None:
            return

        settings = context.application.bot_data["settings"]
        alerts = list_price_alerts(
            settings.database_path,
            update.effective_user.id,
            update.effective_chat.id,
        )

        lines = ["<b>🔔 SEUS ALERTAS DE PREÇO</b>", ""]

        if not alerts:
            lines.extend([
                "Você ainda não possui alertas.",
                "",
                "Exemplo:",
                "/alerta BTCUSDT abaixo 50000",
            ])
        else:
            for item in alerts:
                condition = (
                    "acima de"
                    if item.direction == "above"
                    else "abaixo de"
                )
                status = "🟢 Ativo" if item.active else "⚪ Disparado / inativo"
                lines.extend([
                    f"<b>Alerta #{item.id}</b>",
                    f"{escape(item.asset_name)} ({escape(item.symbol)})",
                    f"Meta: {condition} {escape(str(item.target_price))}",
                    f"Status: {status}",
                    "",
                ])

            lines.append(
                "Use /remover_alerta ID para excluir um alerta."
            )

        await query.edit_message_text(
            "\n".join(lines),
            parse_mode="HTML",
            reply_markup=back_to_menu_keyboard(),
        )
        return

    screens = {
        "add": (
            "<b>➕ ADICIONAR CRIPTOMOEDA</b>\n\n"
            "Adicione um ativo à sua lista e receba a análise técnica inicial.\n\n"
            "Exemplos:\n"
            "<code>/adicionar bitcoin</code>\n"
            "<code>/adicionar LINKUSDT</code>"
        ),
        "analyze": (
            "<b>📊 ANÁLISE PONTUAL</b>\n\n"
            "Consulte uma análise técnica sem adicionar o ativo à sua lista.\n\n"
            "Exemplo:\n"
            "<code>/analisar ethereum</code>"
        ),
        "quote": (
            "<b>💱 CONSULTAR COTAÇÃO</b>\n\n"
            "Consulte preço e estatísticas de 24 horas.\n\n"
            "Exemplos:\n"
            "<code>/cotacao bitcoin</code>\n"
            "<code>/cotacao ETHBTC</code>"
        ),
        "search": (
            "<b>🔎 BUSCAR ATIVOS</b>\n\n"
            "Pesquise os pares Spot disponíveis na Binance.\n\n"
            "Exemplo:\n"
            "<code>/buscar link</code>"
        ),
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
        from pycriptocoin_bot.bot.market_handlers import mercado

        await mercado(update, context)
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
