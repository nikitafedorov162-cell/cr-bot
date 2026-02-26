import os
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List
import requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, ContextTypes, CallbackQueryHandler, MessageHandler, filters
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()

# Конфигурация
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
CLASH_API_TOKEN = os.getenv("CLASH_API_TOKEN")
CLAN_TAG = os.getenv("CLAN_TAG", "#GG80VLG9")
API_BASE_URL = "https://proxy.royaleapi.dev/v1"

# Настройка логирования
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

def format_tag(tag: str) -> str:
    """Преобразует тег для URL (добавляет %23 вместо #)"""
    if not tag:
        return ""
    if tag.startswith('#'):
        tag = tag[1:]
    return f"%23{tag}"

def make_api_request(endpoint: str) -> Optional[Dict[str, Any]]:
    """Базовый запрос к API Clash Royale"""
    url = f"{API_BASE_URL}{endpoint}"
    headers = {"Authorization": f"Bearer {CLASH_API_TOKEN}"}
    try:
        logger.info(f"Запрос к API: {url}")
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.HTTPError as e:
        logger.error(f"HTTP ошибка: {e.response.status_code} - {e.response.text}")
        if e.response.status_code == 404:
            return None
        raise
    except Exception as e:
        logger.error(f"Ошибка запроса: {e}")
        return None

def get_main_keyboard():
    """Создает главную клавиатуру с кнопками"""
    keyboard = [
        [
            InlineKeyboardButton("🏰 Клан", callback_data="clan"),
            InlineKeyboardButton("👥 Участники", callback_data="members")
        ],
        [
            InlineKeyboardButton("⚔️ Война", callback_data="war"),
            InlineKeyboardButton("📜 История войн", callback_data="warhistory")
        ],
        [
            InlineKeyboardButton("🏆 Топ-10", callback_data="top"),
            InlineKeyboardButton("🃏 Карты", callback_data="cards")
        ],
        [
            InlineKeyboardButton("🔍 Поиск клана", callback_data="clansearch_prompt"),
            InlineKeyboardButton("🏟️ Турниры", callback_data="tournaments")
        ],
        [
            InlineKeyboardButton("👤 Игрок", callback_data="player_prompt"),
            InlineKeyboardButton("📦 Сундуки", callback_data="upcoming_prompt")
        ],
        [
            InlineKeyboardButton("❓ Помощь", callback_data="help")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Приветственное сообщение с кнопками"""
    if update.message is None:
        return
    text = (
        "🤖 <b>Clash Royale Клановый бот</b>\n\n"
        "Я помогу вам отслеживать статистику клана, войны и игроков.\n"
        "Используйте кнопки ниже для навигации:"
    )
    await update.message.reply_html(text, reply_markup=get_main_keyboard())

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Справка по командам"""
    if update.message is None:
        return
    text = """
<b>📋 Доступные команды через кнопки:</b>

🏰 <b>Клан</b> - информация о клане
👥 <b>Участники</b> - список участников
⚔️ <b>Война</b> - статус текущей войны
📜 <b>История войн</b> - последние 5 войн
🏆 <b>Топ-10</b> - топ игроков клана
🃏 <b>Карты</b> - список всех карт
🔍 <b>Поиск клана</b> - поиск по названию
🏟️ <b>Турниры</b> - активные турниры
👤 <b>Игрок</b> - информация об игроке
📦 <b>Сундуки</b> - следующие сундуки

Также можно использовать текстовые команды:
/player #TAG, /upcoming #TAG, /card НАЗВАНИЕ
    """
    if update.message:
        await update.message.reply_html(text, reply_markup=get_main_keyboard())

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик нажатий на инлайн-кнопки"""
    query = update.callback_query
    if query is None:
        return
    
    await query.answer()
    
    data = query.data
    if data is None:
        return
    
    if data == "clan":
        await show_clan_info(query)
    elif data == "members":
        await show_members(query)
    elif data == "war":
        await show_war_status(query)
    elif data == "warhistory":
        await show_war_history(query)
    elif data == "top":
        await show_top_players(query)
    elif data == "cards":
        await show_cards_list(query)
    elif data == "tournaments":
        await show_tournaments(query)
    elif data == "help":
        await show_help(query)
    elif data == "clansearch_prompt":
        if query.message:
            await query.edit_message_text(
                "🔍 Введите название клана для поиска (например: Russian Bears):\n"
                "Или используйте кнопку ниже для возврата в меню.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
                ]])
            )
        if context.user_data is not None:
            context.user_data['awaiting'] = 'clansearch'
    elif data == "player_prompt":
        if query.message:
            await query.edit_message_text(
                "👤 Введите тег игрока (например: #8L8L8L2):\n"
                "Или используйте кнопку ниже для возврата в меню.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
                ]])
            )
        if context.user_data is not None:
            context.user_data['awaiting'] = 'player'
    elif data == "upcoming_prompt":
        if query.message:
            await query.edit_message_text(
                "📦 Введите тег игрока для просмотра сундуков (например: #8L8L8L2):\n"
                "Или используйте кнопку ниже для возврата в меню.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
                ]])
            )
        if context.user_data is not None:
            context.user_data['awaiting'] = 'upcoming'
    elif data == "back_to_menu":
        if query.message:
            await query.edit_message_text(
                "🤖 Главное меню:",
                reply_markup=get_main_keyboard()
            )
        if context.user_data is not None and 'awaiting' in context.user_data:
            del context.user_data['awaiting']

async def show_clan_info(query):
    """Показывает информацию о клане"""
    if query is None or query.message is None:
        return
        
    tag = format_tag(CLAN_TAG)
    data = make_api_request(f"/clans/{tag}")
    if not data:
        await query.edit_message_text(
            "❌ Клан не найден или ошибка доступа.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return

    name = data.get("name", "???")
    tag_display = data.get("tag", CLAN_TAG)
    score = data.get("clanScore", 0)
    required = data.get("requiredTrophies", 0)
    members_count = data.get("members", 0)
    location = data.get("location", {})
    location_name = location.get("name", "Не указана") if isinstance(location, dict) else "Не указана"
    type_ = data.get("type", "Закрытый")
    description = data.get("description", "Нет описания")
    if len(description) > 200:
        description = description[:200] + "..."

    text = (
        f"<b>{name}</b> {tag_display}\n\n"
        f"🏆 Трофеи клана: {score}\n"
        f"👥 Участников: {members_count}\n"
        f"🔞 Требуется трофеев: {required}\n"
        f"🌍 Локация: {location_name}\n"
        f"🔐 Тип: {type_}\n\n"
        f"📝 <i>{description}</i>"
    )
    
    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
        ]]),
        parse_mode='HTML'
    )

async def show_members(query):
    """Показывает список участников клана"""
    if query is None or query.message is None:
        return
        
    tag = format_tag(CLAN_TAG)
    data = make_api_request(f"/clans/{tag}/members")
    if not data:
        await query.edit_message_text(
            "❌ Не удалось получить список участников.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return

    members = data.get("items", [])
    if not members:
        await query.edit_message_text(
            "В клане нет участников? Странно.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return

    # Фильтруем только словари
    members_list = []
    for m in members:
        if isinstance(m, dict):
            members_list.append(m)
    
    if not members_list:
        await query.edit_message_text(
            "Нет данных об участниках.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return
        
    members_list.sort(key=lambda m: m.get("trophies", 0), reverse=True)

    role_emoji = {
        "leader": "👑",
        "coLeader": "⚜️",
        "elder": "🛡️",
        "member": "🗡️"
    }

    lines = [f"<b>Состав клана (всего {len(members_list)}):</b>"]
    for m in members_list[:20]:  # Показываем первых 20 чтобы не превысить лимит
        name = m.get("name", "Без имени")
        role = m.get("role", "member")
        trophies = m.get("trophies", 0)
        emoji = role_emoji.get(role, "•")
        lines.append(f"{emoji} {name} – 🏆 {trophies}")

    text = "\n".join(lines)
    if len(members_list) > 20:
        text += f"\n\n... и ещё {len(members_list) - 20} участников"
    
    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
        ]]),
        parse_mode='HTML'
    )

async def show_war_status(query):
    """Показывает статус текущей войны"""
    if query is None or query.message is None:
        return
        
    tag = format_tag(CLAN_TAG)
    data = make_api_request(f"/clans/{tag}/currentriverrace")
    if not data:
        await query.edit_message_text(
            "❌ Не удалось получить данные о войне.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return

    state = data.get("state", "unknown")
    if state != "inWar":
        await query.edit_message_text(
            "⚔️ В данный момент война не активна.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return

    clan_data = data.get("clan", {})
    if not isinstance(clan_data, dict):
        clan_data = {}
        
    period_index = data.get("sectionIndex", 0) + 1
    period_type = data.get("periodType", "weekly")
    time_remaining = data.get("timeRemaining", "???")

    participants = data.get("participants", [])
    participants_list = []
    for p in participants:
        if isinstance(p, dict):
            participants_list.append(p)
            
    participants_list.sort(key=lambda p: p.get("fame", 0), reverse=True)

    text = (
        f"<b>⚔️ Текущая речная гонка</b>\n"
        f"🏆 Клан: {clan_data.get('name', '???')}\n"
        f"📊 Этап: {period_index}/4 ({period_type})\n"
        f"⏳ Осталось: {time_remaining}\n\n"
        f"<b>Участники:</b>\n"
    )

    for p in participants_list[:10]:
        name = p.get("name", "???")
        fame = p.get("fame", 0)
        decks_used = p.get("decksUsed", 0)
        text += f"• {name} – 👑 {fame} (колод: {decks_used}/4)\n"
    
    if len(participants_list) > 10:
        text += f"... и ещё {len(participants_list) - 10} участников"

    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
        ]]),
        parse_mode='HTML'
    )

async def show_war_history(query):
    """Показывает историю войн"""
    if query is None or query.message is None:
        return
        
    tag = format_tag(CLAN_TAG)
    data = make_api_request(f"/clans/{tag}/warlog")
    if not data:
        await query.edit_message_text(
            "❌ Не удалось получить историю войн.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return

    items = data.get("items", [])
    if not items:
        await query.edit_message_text(
            "История войн пуста.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return

    items_list = []
    for item in items:
        if isinstance(item, dict):
            items_list.append(item)
    
    if not items_list:
        await query.edit_message_text(
            "История войн пуста (неверный формат данных).",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return
    
    lines = ["<b>📜 Последние 5 войн:</b>"]
    for war in items_list[:5]:
        created = war.get("createdDate", "")
        try:
            dt = datetime.strptime(created, "%Y%m%dT%H%M%S.%fZ")
            date_str = dt.strftime("%d.%m.%Y")
        except:
            date_str = created[:10] if created else "???"

        clan = war.get("clan", {})
        opponent = war.get("opponent", {})
        
        clan_score = 0
        opponent_score = 0
        clan_name = "???"
        opponent_name = "???"
        
        if isinstance(clan, dict):
            clan_score = clan.get("score", 0)
            clan_name = clan.get("name", "???")
        if isinstance(opponent, dict):
            opponent_score = opponent.get("score", 0)
            opponent_name = opponent.get("name", "???")
            
        result = "🏆 Победа" if clan_score > opponent_score else "💔 Поражение" if clan_score < opponent_score else "🤝 Ничья"

        lines.append(
            f"{date_str}: {clan_name} {clan_score} – {opponent_score} {opponent_name} {result}"
        )

    await query.edit_message_text(
        "\n".join(lines),
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
        ]]),
        parse_mode='HTML'
    )

async def show_top_players(query):
    """Показывает топ игроков клана"""
    if query is None or query.message is None:
        return
        
    tag = format_tag(CLAN_TAG)
    data = make_api_request(f"/clans/{tag}/members")
    if not data:
        await query.edit_message_text(
            "❌ Не удалось получить список участников.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return

    members = data.get("items", [])
    if not members:
        await query.edit_message_text(
            "Нет участников.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return

    members_list = []
    for m in members:
        if isinstance(m, dict):
            members_list.append(m)
    
    if not members_list:
        await query.edit_message_text(
            "Нет данных об участниках.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return
        
    members_list.sort(key=lambda m: m.get("trophies", 0), reverse=True)

    lines = ["<b>🏆 Топ-10 игроков клана:</b>"]
    for i, m in enumerate(members_list[:10], 1):
        name = m.get("name", "???")
        trophies = m.get("trophies", 0)
        role = m.get("role", "member")
        role_emoji = {"leader": "👑", "coLeader": "⚜️", "elder": "🛡️"}.get(role, "")
        lines.append(f"{i}. {role_emoji} {name} – 🏆 {trophies}")

    await query.edit_message_text(
        "\n".join(lines),
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
        ]]),
        parse_mode='HTML'
    )

async def show_cards_list(query):
    """Показывает список карт"""
    if query is None or query.message is None:
        return
        
    data = make_api_request("/cards")
    if not data:
        await query.edit_message_text(
            "❌ Не удалось получить список карт.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return

    items = data.get("items", [])
    if not items:
        await query.edit_message_text(
            "Нет данных о картах.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return

    items_list = []
    for item in items:
        if isinstance(item, dict):
            items_list.append(item)
    
    if not items_list:
        await query.edit_message_text(
            "Нет данных о картах (неверный формат).",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return
    
    # Создаем компактный вывод
    text = "<b>🃏 Карты Clash Royale</b>\n\n"
    
    # Группируем по редкости
    common = []
    rare = []
    epic = []
    legendary = []
    champion = []
    
    for card in items_list:
        rarity = card.get("rarity", "")
        name = card.get("name", "")
        elixir = card.get("elixir", "?")
        card_text = f"{name} ({elixir}💧)"
        
        if rarity == "Common":
            common.append(card_text)
        elif rarity == "Rare":
            rare.append(card_text)
        elif rarity == "Epic":
            epic.append(card_text)
        elif rarity == "Legendary":
            legendary.append(card_text)
        elif rarity == "Champion":
            champion.append(card_text)
    
    if common:
        text += f"\n<b>Обычные ({len(common)}):</b>\n" + ", ".join(common[:10])
        if len(common) > 10:
            text += f" и ещё {len(common) - 10}"
        text += "\n"
    if rare:
        text += f"\n<b>Редкие ({len(rare)}):</b>\n" + ", ".join(rare[:10])
        if len(rare) > 10:
            text += f" и ещё {len(rare) - 10}"
        text += "\n"
    if epic:
        text += f"\n<b>Эпические ({len(epic)}):</b>\n" + ", ".join(epic[:10])
        if len(epic) > 10:
            text += f" и ещё {len(epic) - 10}"
        text += "\n"
    if legendary:
        text += f"\n<b>Легендарные ({len(legendary)}):</b>\n" + ", ".join(legendary[:10])
        if len(legendary) > 10:
            text += f" и ещё {len(legendary) - 10}"
        text += "\n"
    if champion:
        text += f"\n<b>Чемпионы ({len(champion)}):</b>\n" + ", ".join(champion)
        text += "\n"
    
    text += "\nДля информации о конкретной карте используйте команду:\n/card НАЗВАНИЕ"

    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
        ]]),
        parse_mode='HTML'
    )

async def show_tournaments(query):
    """Показывает активные турниры"""
    if query is None or query.message is None:
        return
        
    data = make_api_request("/tournaments")
    if not data:
        await query.edit_message_text(
            "❌ Не удалось получить список турниров.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return

    items = data.get("items", [])
    if not items:
        await query.edit_message_text(
            "Нет активных турниров.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return

    items_list = []
    for item in items:
        if isinstance(item, dict):
            items_list.append(item)
    
    if not items_list:
        await query.edit_message_text(
            "Нет активных турниров.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
            ]])
        )
        return
    
    lines = ["<b>🏆 Активные турниры:</b>"]
    for t in items_list[:10]:
        name = t.get("name", "???")
        tag = t.get("tag", "???")
        players = t.get("players", {})
        players_count = 0
        if isinstance(players, dict):
            players_count = players.get("count", 0)
        capacity = t.get("capacity", 100)
        status = t.get("status", "inProgress")
        emoji = "🟢" if status == "inProgress" else "🔴"
        lines.append(f"{emoji} {name} {tag} – {players_count}/{capacity} игроков")

    if len(items_list) > 10:
        lines.append(f"... и ещё {len(items_list) - 10} турниров")

    await query.edit_message_text(
        "\n".join(lines),
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
        ]]),
        parse_mode='HTML'
    )

async def show_help(query):
    """Показывает справку"""
    if query is None or query.message is None:
        return
        
    text = """
<b>📋 Доступные команды через кнопки:</b>

🏰 <b>Клан</b> - информация о клане
👥 <b>Участники</b> - список участников
⚔️ <b>Война</b> - статус текущей войны
📜 <b>История войн</b> - последние 5 войн
🏆 <b>Топ-10</b> - топ игроков клана
🃏 <b>Карты</b> - список всех карт
🔍 <b>Поиск клана</b> - поиск по названию
🏟️ <b>Турниры</b> - активные турниры
👤 <b>Игрок</b> - информация об игроке
📦 <b>Сундуки</b> - следующие сундуки

<b>Текстовые команды:</b>
/player #TAG - информация об игроке
/upcoming #TAG - следующие сундуки
/card НАЗВАНИЕ - информация о карте
    """
    
    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("« Назад в меню", callback_data="back_to_menu")
        ]]),
        parse_mode='HTML'
    )

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик текстовых сообщений (для ввода тегов и названий)"""
    if update.message is None or update.message.text is None:
        return
    
    text = update.message.text.strip()
    
    # Проверяем, ждем ли мы ввод от пользователя
    if context.user_data is None:
        return
        
    awaiting = context.user_data.get('awaiting')
    
    if awaiting == 'clansearch':
        # Поиск клана по названию
        data = make_api_request(f"/clans?name={text}")
        if not data:
            await update.message.reply_text(
                "❌ Ошибка поиска.",
                reply_markup=get_main_keyboard()
            )
        else:
            items = data.get("items", [])
            if not items:
                await update.message.reply_text(
                    "Кланы не найдены.",
                    reply_markup=get_main_keyboard()
                )
            else:
                items_list = []
                for item in items:
                    if isinstance(item, dict):
                        items_list.append(item)
                
                if items_list:
                    lines = [f"<b>🔍 Результаты поиска по '{text}':</b>"]
                    for clan in items_list[:10]:
                        clan_name = clan.get("name", "???")
                        clan_tag = clan.get("tag", "???")
                        members = clan.get("members", 0)
                        score = clan.get("clanScore", 0)
                        lines.append(f"• {clan_name} {clan_tag} – 👥 {members} | 🏆 {score}")
                    
                    if len(items_list) > 10:
                        lines.append(f"... и ещё {len(items_list) - 10} кланов")
                    
                    await update.message.reply_html("\n".join(lines), reply_markup=get_main_keyboard())
                else:
                    await update.message.reply_text("Кланы не найдены.", reply_markup=get_main_keyboard())
        
        if 'awaiting' in context.user_data:
            del context.user_data['awaiting']
        
    elif awaiting == 'player':
        # Информация об игроке
        tag_input = text
        if not tag_input.startswith('#'):
            tag_input = '#' + tag_input
        
        tag = format_tag(tag_input)
        data = make_api_request(f"/players/{tag}")
        if not data:
            await update.message.reply_text(
                "❌ Игрок не найден.",
                reply_markup=get_main_keyboard()
            )
        else:
            name = data.get("name", "???")
            tag_display = data.get("tag", tag_input)
            trophies = data.get("trophies", 0)
            best_trophies = data.get("bestTrophies", 0)
            exp_level = data.get("expLevel", 0)
            arena = data.get("arena", {})
            arena_name = arena.get("name", "Неизвестно") if isinstance(arena, dict) else "Неизвестно"
            clan = data.get("clan", {})
            clan_name = clan.get("name", "Нет клана") if isinstance(clan, dict) else "Нет клана"
            wins = data.get("wins", 0)
            losses = data.get("losses", 0)
            battle_count = data.get("battleCount", 0)
            three_crown_wins = data.get("threeCrownWins", 0)

            text = (
                f"<b>{name}</b> {tag_display}\n\n"
                f"🏆 Трофеи: {trophies} (лучшие: {best_trophies})\n"
                f"📊 Уровень: {exp_level}\n"
                f"🏟️ Арена: {arena_name}\n"
                f"👥 Клан: {clan_name}\n\n"
                f"⚔️ Всего боёв: {battle_count}\n"
                f"✅ Побед: {wins}\n"
                f"❌ Поражений: {losses}\n"
                f"👑 Трёхкоронных: {three_crown_wins}"
            )
            await update.message.reply_html(text, reply_markup=get_main_keyboard())
        
        if 'awaiting' in context.user_data:
            del context.user_data['awaiting']
        
    elif awaiting == 'upcoming':
        # Следующие сундуки игрока
        tag_input = text
        if not tag_input.startswith('#'):
            tag_input = '#' + tag_input
        
        tag = format_tag(tag_input)
        data = make_api_request(f"/players/{tag}/upcomingchests")
        if not data:
            await update.message.reply_text(
                "❌ Игрок не найден или нет данных о сундуках.",
                reply_markup=get_main_keyboard()
            )
        else:
            items = data.get("items", [])
            if not items:
                await update.message.reply_text(
                    "Нет информации о предстоящих сундуках.",
                    reply_markup=get_main_keyboard()
                )
            else:
                items_list = []
                for item in items:
                    if isinstance(item, dict):
                        items_list.append(item)
                
                if items_list:
                    lines = [f"<b>📦 Следующие сундуки для игрока {tag_input}:</b>"]
                    for i, chest in enumerate(items_list[:10], 1):
                        index = chest.get("index", "?")
                        name = chest.get("name", "???")
                        lines.append(f"{i}. {name} (через {index} боёв)")
                    
                    if len(items_list) > 10:
                        lines.append(f"... и ещё {len(items_list) - 10} сундуков")
                    
                    await update.message.reply_html("\n".join(lines), reply_markup=get_main_keyboard())
                else:
                    await update.message.reply_text("Нет данных о сундуках.", reply_markup=get_main_keyboard())
        
        if 'awaiting' in context.user_data:
            del context.user_data['awaiting']
        
    elif text.startswith('/'):
        # Обработка текстовых команд
        if text.startswith('/player'):
            parts = text.split()
            if len(parts) > 1:
                tag_input = parts[1]
                tag = format_tag(tag_input)
                data = make_api_request(f"/players/{tag}")
                if not data:
                    await update.message.reply_text("❌ Игрок не найден.")
                else:
                    name = data.get("name", "???")
                    tag_display = data.get("tag", tag_input)
                    trophies = data.get("trophies", 0)
                    best_trophies = data.get("bestTrophies", 0)
                    exp_level = data.get("expLevel", 0)
                    arena = data.get("arena", {})
                    arena_name = arena.get("name", "Неизвестно") if isinstance(arena, dict) else "Неизвестно"
                    clan = data.get("clan", {})
                    clan_name = clan.get("name", "Нет клана") if isinstance(clan, dict) else "Нет клана"
                    wins = data.get("wins", 0)
                    losses = data.get("losses", 0)
                    battle_count = data.get("battleCount", 0)
                    three_crown_wins = data.get("threeCrownWins", 0)

                    text = (
                        f"<b>{name}</b> {tag_display}\n\n"
                        f"🏆 Трофеи: {trophies} (лучшие: {best_trophies})\n"
                        f"📊 Уровень: {exp_level}\n"
                        f"🏟️ Арена: {arena_name}\n"
                        f"👥 Клан: {clan_name}\n\n"
                        f"⚔️ Всего боёв: {battle_count}\n"
                        f"✅ Побед: {wins}\n"
                        f"❌ Поражений: {losses}\n"
                        f"👑 Трёхкоронных: {three_crown_wins}"
                    )
                    await update.message.reply_html(text, reply_markup=get_main_keyboard())
            else:
                await update.message.reply_text("Укажите тег игрока: /player #8L8L8L2", reply_markup=get_main_keyboard())
                
        elif text.startswith('/upcoming'):
            parts = text.split()
            if len(parts) > 1:
                tag_input = parts[1]
                tag = format_tag(tag_input)
                data = make_api_request(f"/players/{tag}/upcomingchests")
                if not data:
                    await update.message.reply_text("❌ Игрок не найден или нет данных о сундуках.")
                else:
                    items = data.get("items", [])
                    if not items:
                        await update.message.reply_text("Нет информации о предстоящих сундуках.")
                    else:
                        items_list = []
                        for item in items:
                            if isinstance(item, dict):
                                items_list.append(item)
                        
                        if items_list:
                            lines = [f"<b>📦 Следующие сундуки для игрока {tag_input}:</b>"]
                            for i, chest in enumerate(items_list[:10], 1):
                                index = chest.get("index", "?")
                                name = chest.get("name", "???")
                                lines.append(f"{i}. {name} (через {index} боёв)")
                            await update.message.reply_html("\n".join(lines), reply_markup=get_main_keyboard())
                        else:
                            await update.message.reply_text("Нет данных о сундуках.")
            else:
                await update.message.reply_text("Укажите тег игрока: /upcoming #8L8L8L2", reply_markup=get_main_keyboard())
                
        elif text.startswith('/card'):
            parts = text.split(maxsplit=1)
            if len(parts) > 1:
                card_name = parts[1].lower()
                data = make_api_request("/cards")
                if not data:
                    await update.message.reply_text("❌ Не удалось получить список карт.")
                else:
                    items = data.get("items", [])
                    items_list = []
                    for item in items:
                        if isinstance(item, dict):
                            items_list.append(item)
                    
                    found = None
                    for card in items_list:
                        if card_name in card.get("name", "").lower():
                            found = card
                            break
                    
                    if not found:
                        await update.message.reply_text("❌ Карта не найдена.")
                    else:
                        name = found.get("name", "???")
                        rarity = found.get("rarity", "???")
                        elixir = found.get("elixir", "?")
                        description = found.get("description", "Нет описания")
                        max_level = found.get("maxLevel", 0)

                        text = (
                            f"<b>{name}</b>\n"
                            f"Редкость: {rarity}\n"
                            f"Стоимость: {elixir}💧\n"
                            f"Макс. уровень: {max_level}\n\n"
                            f"{description}"
                        )
                        await update.message.reply_html(text, reply_markup=get_main_keyboard())
            else:
                await update.message.reply_text("Укажите название карты: /card Мегарыцарь", reply_markup=get_main_keyboard())
    else:
        # Если не ждем ввод и это не команда - показываем меню
        await update.message.reply_text(
            "Используйте кнопки для навигации:",
            reply_markup=get_main_keyboard()
        )

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик ошибок"""
    logger.error("Exception while handling an update:", exc_info=context.error)
    if isinstance(update, Update) and update.message:
        await update.message.reply_text(
            "Произошла внутренняя ошибка. Попробуйте позже.",
            reply_markup=get_main_keyboard()
        )

def main():
    """Запуск бота"""
    if not TELEGRAM_TOKEN or not CLASH_API_TOKEN:
        logger.error("Не заданы TELEGRAM_TOKEN или CLASH_API_TOKEN в .env")
        return

    app = Application.builder().token(TELEGRAM_TOKEN).build()

    # Регистрация обработчиков
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CallbackQueryHandler(button_handler))
    
    # Регистрация текстовых команд как отдельных обработчиков
    app.add_handler(CommandHandler("player", player_info))
    app.add_handler(CommandHandler("upcoming", upcoming_chests))
    app.add_handler(CommandHandler("card", card_info))
    app.add_handler(CommandHandler("clan", clan_info))
    app.add_handler(CommandHandler("members", members_list))
    app.add_handler(CommandHandler("war", war_status))
    app.add_handler(CommandHandler("warhistory", war_history))
    app.add_handler(CommandHandler("top", top_players))
    app.add_handler(CommandHandler("cards", cards_list))
    app.add_handler(CommandHandler("tournaments", tournaments_list))
    app.add_handler(CommandHandler("clansearch", clan_search))
    
    # Обработчик текстовых сообщений (должен быть после CommandHandler)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))

    # Обработчик ошибок
    app.add_error_handler(error_handler)

    logger.info("Бот с кнопками запущен...")
    app.run_polling()

# Сохраняем старые функции для обратной совместимости
async def clan_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    tag = format_tag(CLAN_TAG)
    data = make_api_request(f"/clans/{tag}")
    if not data:
        await update.message.reply_text("❌ Клан не найден или ошибка доступа.")
        return

    name = data.get("name", "???")
    tag_display = data.get("tag", CLAN_TAG)
    score = data.get("clanScore", 0)
    required = data.get("requiredTrophies", 0)
    members_count = data.get("members", 0)
    location = data.get("location", {})
    location_name = location.get("name", "Не указана") if isinstance(location, dict) else "Не указана"
    type_ = data.get("type", "Закрытый")
    description = data.get("description", "Нет описания")
    if len(description) > 200:
        description = description[:200] + "..."

    text = (
        f"<b>{name}</b> {tag_display}\n\n"
        f"🏆 Трофеи клана: {score}\n"
        f"👥 Участников: {members_count}\n"
        f"🔞 Требуется трофеев: {required}\n"
        f"🌍 Локация: {location_name}\n"
        f"🔐 Тип: {type_}\n\n"
        f"📝 <i>{description}</i>"
    )
    await update.message.reply_html(text, reply_markup=get_main_keyboard())

async def members_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    tag = format_tag(CLAN_TAG)
    data = make_api_request(f"/clans/{tag}/members")
    if not data:
        await update.message.reply_text("❌ Не удалось получить список участников.")
        return

    members = data.get("items", [])
    if not members:
        await update.message.reply_text("В клане нет участников? Странно.")
        return

    members_list = []
    for m in members:
        if isinstance(m, dict):
            members_list.append(m)
    
    if not members_list:
        await update.message.reply_text("Нет данных об участниках.")
        return
        
    members_list.sort(key=lambda m: m.get("trophies", 0), reverse=True)

    role_emoji = {
        "leader": "👑",
        "coLeader": "⚜️",
        "elder": "🛡️",
        "member": "🗡️"
    }

    lines = [f"<b>Состав клана (всего {len(members_list)}):</b>"]
    for m in members_list[:20]:
        name = m.get("name", "Без имени")
        role = m.get("role", "member")
        trophies = m.get("trophies", 0)
        emoji = role_emoji.get(role, "•")
        lines.append(f"{emoji} {name} – 🏆 {trophies}")

    text = "\n".join(lines)
    if len(members_list) > 20:
        text += f"\n... и ещё {len(members_list) - 20} участников"
    await update.message.reply_html(text, reply_markup=get_main_keyboard())

async def war_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    tag = format_tag(CLAN_TAG)
    data = make_api_request(f"/clans/{tag}/currentriverrace")
    if not data:
        await update.message.reply_text("❌ Не удалось получить данные о войне.")
        return

    state = data.get("state", "unknown")
    if state != "inWar":
        await update.message.reply_text("⚔️ В данный момент война не активна.")
        return

    clan_data = data.get("clan", {})
    if not isinstance(clan_data, dict):
        clan_data = {}
        
    period_index = data.get("sectionIndex", 0) + 1
    period_type = data.get("periodType", "weekly")
    time_remaining = data.get("timeRemaining", "???")

    participants = data.get("participants", [])
    participants_list = []
    for p in participants:
        if isinstance(p, dict):
            participants_list.append(p)
            
    participants_list.sort(key=lambda p: p.get("fame", 0), reverse=True)

    text = (
        f"<b>⚔️ Текущая речная гонка</b>\n"
        f"🏆 Клан: {clan_data.get('name', '???')}\n"
        f"📊 Этап: {period_index}/4 ({period_type})\n"
        f"⏳ Осталось: {time_remaining}\n\n"
        f"<b>Участники:</b>\n"
    )

    for p in participants_list[:10]:
        name = p.get("name", "???")
        fame = p.get("fame", 0)
        decks_used = p.get("decksUsed", 0)
        text += f"• {name} – 👑 {fame} (колод: {decks_used}/4)\n"
    
    if len(participants_list) > 10:
        text += f"... и ещё {len(participants_list) - 10} участников"

    await update.message.reply_html(text, reply_markup=get_main_keyboard())

async def war_history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    tag = format_tag(CLAN_TAG)
    data = make_api_request(f"/clans/{tag}/warlog")
    if not data:
        await update.message.reply_text("❌ Не удалось получить историю войн.")
        return

    items = data.get("items", [])
    if not items:
        await update.message.reply_text("История войн пуста.")
        return

    items_list = []
    for item in items:
        if isinstance(item, dict):
            items_list.append(item)
    
    if not items_list:
        await update.message.reply_text("История войн пуста (неверный формат данных).")
        return
    
    lines = ["<b>📜 Последние 5 войн:</b>"]
    for war in items_list[:5]:
        created = war.get("createdDate", "")
        try:
            dt = datetime.strptime(created, "%Y%m%dT%H%M%S.%fZ")
            date_str = dt.strftime("%d.%m.%Y")
        except:
            date_str = created[:10] if created else "???"

        clan = war.get("clan", {})
        opponent = war.get("opponent", {})
        
        clan_score = 0
        opponent_score = 0
        clan_name = "???"
        opponent_name = "???"
        
        if isinstance(clan, dict):
            clan_score = clan.get("score", 0)
            clan_name = clan.get("name", "???")
        if isinstance(opponent, dict):
            opponent_score = opponent.get("score", 0)
            opponent_name = opponent.get("name", "???")
            
        result = "🏆 Победа" if clan_score > opponent_score else "💔 Поражение" if clan_score < opponent_score else "🤝 Ничья"

        lines.append(
            f"{date_str}: {clan_name} {clan_score} – {opponent_score} {opponent_name} {result}"
        )

    await update.message.reply_html("\n".join(lines), reply_markup=get_main_keyboard())

async def top_players(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    tag = format_tag(CLAN_TAG)
    data = make_api_request(f"/clans/{tag}/members")
    if not data:
        await update.message.reply_text("❌ Не удалось получить список участников.")
        return

    members = data.get("items", [])
    if not members:
        await update.message.reply_text("Нет участников.")
        return

    members_list = []
    for m in members:
        if isinstance(m, dict):
            members_list.append(m)
    
    if not members_list:
        await update.message.reply_text("Нет данных об участниках.")
        return
        
    members_list.sort(key=lambda m: m.get("trophies", 0), reverse=True)

    lines = ["<b>🏆 Топ-10 игроков клана:</b>"]
    for i, m in enumerate(members_list[:10], 1):
        name = m.get("name", "???")
        trophies = m.get("trophies", 0)
        role = m.get("role", "member")
        role_emoji = {"leader": "👑", "coLeader": "⚜️", "elder": "🛡️"}.get(role, "")
        lines.append(f"{i}. {role_emoji} {name} – 🏆 {trophies}")

    await update.message.reply_html("\n".join(lines), reply_markup=get_main_keyboard())

async def player_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    if not context.args:
        await update.message.reply_text("Укажите тег игрока: /player #8L8L8L2")
        return

    tag_input = context.args[0].strip()
    tag = format_tag(tag_input)
    data = make_api_request(f"/players/{tag}")
    if not data:
        await update.message.reply_text("❌ Игрок не найден.")
        return

    name = data.get("name", "???")
    tag_display = data.get("tag", tag_input)
    trophies = data.get("trophies", 0)
    best_trophies = data.get("bestTrophies", 0)
    exp_level = data.get("expLevel", 0)
    arena = data.get("arena", {})
    arena_name = arena.get("name", "Неизвестно") if isinstance(arena, dict) else "Неизвестно"
    clan = data.get("clan", {})
    clan_name = clan.get("name", "Нет клана") if isinstance(clan, dict) else "Нет клана"
    wins = data.get("wins", 0)
    losses = data.get("losses", 0)
    battle_count = data.get("battleCount", 0)
    three_crown_wins = data.get("threeCrownWins", 0)

    text = (
        f"<b>{name}</b> {tag_display}\n\n"
        f"🏆 Трофеи: {trophies} (лучшие: {best_trophies})\n"
        f"📊 Уровень: {exp_level}\n"
        f"🏟️ Арена: {arena_name}\n"
        f"👥 Клан: {clan_name}\n\n"
        f"⚔️ Всего боёв: {battle_count}\n"
        f"✅ Побед: {wins}\n"
        f"❌ Поражений: {losses}\n"
        f"👑 Трёхкоронных: {three_crown_wins}"
    )
    await update.message.reply_html(text, reply_markup=get_main_keyboard())

async def upcoming_chests(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    if not context.args:
        await update.message.reply_text("Укажите тег игрока: /upcoming #8L8L8L2")
        return

    tag_input = context.args[0].strip()
    tag = format_tag(tag_input)
    data = make_api_request(f"/players/{tag}/upcomingchests")
    if not data:
        await update.message.reply_text("❌ Игрок не найден или нет данных о сундуках.")
        return

    items = data.get("items", [])
    if not items:
        await update.message.reply_text("Нет информации о предстоящих сундуках.")
        return

    items_list = []
    for item in items:
        if isinstance(item, dict):
            items_list.append(item)
    
    if not items_list:
        await update.message.reply_text("Нет информации о предстоящих сундуках (неверный формат).")
        return
    
    lines = [f"<b>📦 Следующие сундуки для игрока {tag_input}:</b>"]
    for i, chest in enumerate(items_list[:10], 1):
        index = chest.get("index", "?")
        name = chest.get("name", "???")
        lines.append(f"{i}. {name} (через {index} боёв)")

    await update.message.reply_html("\n".join(lines), reply_markup=get_main_keyboard())

async def cards_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    data = make_api_request("/cards")
    if not data:
        await update.message.reply_text("❌ Не удалось получить список карт.")
        return

    items = data.get("items", [])
    if not items:
        await update.message.reply_text("Нет данных о картах.")
        return

    items_list = []
    for item in items:
        if isinstance(item, dict):
            items_list.append(item)
    
    if not items_list:
        await update.message.reply_text("Нет данных о картах (неверный формат).")
        return
    
    # Компактный вывод
    common = []
    rare = []
    epic = []
    legendary = []
    champion = []
    
    for card in items_list:
        rarity = card.get("rarity", "")
        name = card.get("name", "")
        elixir = card.get("elixir", "?")
        card_text = f"{name} ({elixir}💧)"
        
        if rarity == "Common":
            common.append(card_text)
        elif rarity == "Rare":
            rare.append(card_text)
        elif rarity == "Epic":
            epic.append(card_text)
        elif rarity == "Legendary":
            legendary.append(card_text)
        elif rarity == "Champion":
            champion.append(card_text)
    
    text = "<b>🃏 Карты Clash Royale</b>\n"
    
    if common:
        text += f"\n<b>Обычные ({len(common)}):</b>\n" + ", ".join(common[:15])
        if len(common) > 15:
            text += f" и ещё {len(common) - 15}"
        text += "\n"
    if rare:
        text += f"\n<b>Редкие ({len(rare)}):</b>\n" + ", ".join(rare[:15])
        if len(rare) > 15:
            text += f" и ещё {len(rare) - 15}"
        text += "\n"
    if epic:
        text += f"\n<b>Эпические ({len(epic)}):</b>\n" + ", ".join(epic[:15])
        if len(epic) > 15:
            text += f" и ещё {len(epic) - 15}"
        text += "\n"
    if legendary:
        text += f"\n<b>Легендарные ({len(legendary)}):</b>\n" + ", ".join(legendary[:15])
        if len(legendary) > 15:
            text += f" и ещё {len(legendary) - 15}"
        text += "\n"
    if champion:
        text += f"\n<b>Чемпионы ({len(champion)}):</b>\n" + ", ".join(champion)
        text += "\n"
    
    text += "\nДля информации о конкретной карте используйте:\n/card НАЗВАНИЕ"

    await update.message.reply_html(text, reply_markup=get_main_keyboard())

async def card_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    if not context.args:
        await update.message.reply_text("Укажите название карты: /card Мегарыцарь")
        return

    card_name = " ".join(context.args).lower()
    data = make_api_request("/cards")
    if not data:
        await update.message.reply_text("❌ Не удалось получить список карт.")
        return

    items = data.get("items", [])
    items_list = []
    for item in items:
        if isinstance(item, dict):
            items_list.append(item)
    
    found = None
    for card in items_list:
        if card_name in card.get("name", "").lower():
            found = card
            break

    if not found:
        await update.message.reply_text("❌ Карта не найдена.")
        return

    name = found.get("name", "???")
    rarity = found.get("rarity", "???")
    elixir = found.get("elixir", "?")
    description = found.get("description", "Нет описания")
    max_level = found.get("maxLevel", 0)

    text = (
        f"<b>{name}</b>\n"
        f"Редкость: {rarity}\n"
        f"Стоимость: {elixir}💧\n"
        f"Макс. уровень: {max_level}\n\n"
        f"{description}"
    )
    await update.message.reply_html(text, reply_markup=get_main_keyboard())

async def clan_search(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    if not context.args:
        await update.message.reply_text("Укажите название клана для поиска: /clansearch Russian Bears")
        return

    name = " ".join(context.args)
    data = make_api_request(f"/clans?name={name}")
    if not data:
        await update.message.reply_text("❌ Ошибка поиска.")
        return

    items = data.get("items", [])
    if not items:
        await update.message.reply_text("Кланы не найдены.")
        return

    items_list = []
    for item in items:
        if isinstance(item, dict):
            items_list.append(item)
    
    if not items_list:
        await update.message.reply_text("Кланы не найдены.")
        return
    
    lines = [f"<b>🔍 Результаты поиска по '{name}':</b>"]
    for clan in items_list[:10]:
        clan_name = clan.get("name", "???")
        clan_tag = clan.get("tag", "???")
        members = clan.get("members", 0)
        score = clan.get("clanScore", 0)
        lines.append(f"• {clan_name} {clan_tag} – 👥 {members} | 🏆 {score}")

    await update.message.reply_html("\n".join(lines), reply_markup=get_main_keyboard())

async def tournaments_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    data = make_api_request("/tournaments")
    if not data:
        await update.message.reply_text("❌ Не удалось получить список турниров.")
        return

    items = data.get("items", [])
    if not items:
        await update.message.reply_text("Нет активных турниров.")
        return

    items_list = []
    for item in items:
        if isinstance(item, dict):
            items_list.append(item)
    
    if not items_list:
        await update.message.reply_text("Нет активных турниров.")
        return
    
    lines = ["<b>🏆 Активные турниры:</b>"]
    for t in items_list[:10]:
        name = t.get("name", "???")
        tag = t.get("tag", "???")
        players = t.get("players", {})
        players_count = 0
        if isinstance(players, dict):
            players_count = players.get("count", 0)
        capacity = t.get("capacity", 100)
        status = t.get("status", "inProgress")
        emoji = "🟢" if status == "inProgress" else "🔴"
        lines.append(f"{emoji} {name} {tag} – {players_count}/{capacity} игроков")

    await update.message.reply_html("\n".join(lines), reply_markup=get_main_keyboard())

if __name__ == "__main__":
    main()