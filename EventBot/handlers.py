import aiosqlite
import os
import asyncio
import logging
from datetime import date
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ContextTypes, ConversationHandler, CallbackQueryHandler,
    MessageHandler, CommandHandler, filters
)
from config import DB_PATH, ADMIN_ID, FORBIDDEN_WORDS, MIN_PARTICIPANTS, MAX_PARTICIPANTS
from states import (
    WAITING_TEAM_NAME, MANAGING_PARTICIPANTS,
    WAITING_PARTICIPANT_DATA, WAITING_PARTICIPANT_DELETE
)
from database import (
    get_user_team, get_team_participants, create_team,
    delete_team, update_team, get_total_participants,
    update_task_response, get_tasks_by_type, get_task_full,
    create_task_response, get_extra_tasks, get_team_task_responses,
    get_team_score
)
from keyboards import (
    main_menu_keyboard, participant_management_keyboard,
    team_info_keyboard, participant_delete_keyboard,
    tasks_menu_keyboard, plots_keyboard
)
from utils import (
    validate_participant_input, safe_delete_message,
    update_or_send_message, edit_or_send_message, check_username_exists
)

logger = logging.getLogger(__name__)
user_temp_data = {}

PLOT_TASKS = {
    1: {"title": "Участок 1", "description": "Зеленая зона в районе дома 6 по ул.Карбышева", "photo_path": "1.jpg"},
    2: {"title": "Участок 2", "description": "Зеленая зона в районе дома 36 по ул.Отрадная", "photo_path": "2.jpg"},
    3: {"title": "Участок 3", "description": "Зеленая зона по ул.Высотная, между домом 7 по ул.Высотная и ГСК «Вахитовец»", "photo_path": "3.jpg"},
    4: {"title": "Участок 4", "description": "Зона между ГСК «Алтай» и МАДОУ «Детский сад №167»", "photo_path": "4.jpg"},
    5: {"title": "Участок 5", "description": "Зеленая зона на пересечении Садового Тракта и ул.Торфяная, в районе ЖД переезда", "photo_path": "5.jpg"}
}

MAIN_TASKS_AVAILABLE_DATE = date(2026, 4, 17)

# ------------------- Вспомогательные функции -------------------
async def safe_edit_or_send(update: Update, context: ContextTypes.DEFAULT_TYPE, text: str, reply_markup=None, parse_mode=None, message_id: int = None):
    """Редактирует сообщение по message_id, если не получается – отправляет новое."""
    chat_id = update.effective_chat.id
    if message_id:
        try:
            await context.bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=text,
                reply_markup=reply_markup,
                parse_mode=parse_mode
            )
            return message_id
        except Exception as e:
            logger.warning(f"Не удалось отредактировать сообщение {message_id}: {e}")
    msg = await context.bot.send_message(chat_id, text, reply_markup=reply_markup, parse_mode=parse_mode)
    return msg.message_id

async def return_to_tasks_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Возвращает пользователя в меню выбора категорий заданий."""
    await show_tasks_menu(update, context)

# ------------------- Главное меню -------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE, edit_message: bool = False):
    print("[TRACE] start called")
    user_id = update.effective_user.id
    if update.message:
        await safe_delete_message(update.message)
    elif update.callback_query:
        await safe_delete_message(update.callback_query.message)

    team = await get_user_team(user_id)
    has_team = team is not None

    caption = "👋 Добро пожаловать в эко-квест «Чисто в Советском»! Я помогу вашей команде принять участие в самой масштабной уборке района и побороться за крутые призы.\nВыберите действие:"
    reply_markup = main_menu_keyboard(has_team)

    if edit_message and 'last_bot_message_id' in context.user_data:
        try:
            msg = await context.bot.edit_message_caption(
                chat_id=update.effective_chat.id,
                message_id=context.user_data['last_bot_message_id'],
                caption=caption,
                reply_markup=reply_markup
            )
            context.user_data['last_bot_message_id'] = msg.message_id
            return
        except Exception as e:
            logger.warning(f"Не удалось отредактировать меню: {e}")

    image_path = "0.jpg"
    if os.path.exists(image_path):
        try:
            with open(image_path, 'rb') as photo:
                msg = await context.bot.send_photo(
                    chat_id=update.effective_chat.id,
                    photo=photo,
                    caption=caption,
                    reply_markup=reply_markup
                )
                context.user_data['last_bot_message_id'] = msg.message_id
                return
        except Exception as e:
            logger.error(f"Ошибка при отправке изображения: {e}")

    msg = await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=caption,
        reply_markup=reply_markup
    )
    context.user_data['last_bot_message_id'] = msg.message_id

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("[TRACE] button_handler called")
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "total_participants":
        total = await get_total_participants()
        text = f"👥 Общее количество участников во всех командах: {total}"
        keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")]])
        await safe_delete_message(query.message)
        await context.bot.send_message(chat_id=update.effective_chat.id, text=text, reply_markup=keyboard)

    elif data == "faq":
        faq_text = (
            "❓ *Добро пожаловать в часто задаваемые вопросы эко‑квеста «Чистый Советский»*\n\n"
            "*Сколько человек может быть в команде?*\n"
            "От 3 до 8 человек\\. Создаёт команду капитан\\.\n\n"
            "*Как создать команду?*\n"
            "Нажмите «Добавить участника» и введите данные в формате:\n"
            "Фамилия Имя @тг \\(ник\\) \\- это необходимо, чтобы в дальнейшем администратор мог связаться с Вами при возникших вопросах\\.\n\n"
            "*Могу ли я изменить команду?*\n"
            "Да, в разделе «Моя команда» есть кнопки редактирования и удаления\\.\n\n"
            "*Как получить задание?*\n"
            "Нажать кнопку «Задания» и выбрать категорию задания: «Основные задания» и «Дополнительные задания», нажать на задание и подтвердить его\\.\n\n"
            "*Как отправлять выполнение?*\n"
            "После выполнения выбранного задания необходимо отправить в чат\\-бот фото «до/после» и дождаться, когда администратор проверит задание и начислит вашей команде баллы\\.\n\n"
            "*Сколько баллов я получу за конкретные задания?*\n"
            "Мы разделили задания на основные и дополнительные\\.\n"
            "Основные задания поделены на 5 зон, за каждую из которых можно получить *10 баллов*\\.\n"
            "Дополнительные задания:\n"
            "*5 баллов*\n"
            "1\\. Сдать на переработку что\\-то из: обувь, шины, лекарства, опасные отходы в новый пункт приема вторсырья \\- «Точка сбора» на ул\\.Родина, 45\n"
            "2\\. Дать вторую жизнь вещам:\n"
            "   \\- Перебрать одежду и отнести в секонд\\-стор «Svalka»\n"
            "   \\- Отнести одежду в «Приют человека» \\- https://t\\.me/priutcheloveka\n"
            "   \\- Отнести одежду в Благотворительный фонд «Чуткие сердца»\n"
            "   \\- Отнести одежду в Благотворительный фонд «БлагоДарим»\n"
            "   \\- Отдать/обменяться вещами в чате «Табигать» \\- https://t\\.me/eco\\_tabiga\n"
            "3\\. Сходить в парк на прогулку/пикник без одноразового пластика\n"
            "4\\. Съездить в приют для собак/кошек или передать им помощь\n"
            "5\\. Заказать кофе с собой в свой многоразовый стакан\n"
            "6\\. Сдать органику в проект «Вернивгрунт» \\- https://t\\.me/vernivgruntTg\n"
            "7\\. Сдать в желтую сетку стеклянные банки/пэт бутылки/алюминиевые банки\n"
            "8\\. Поставить у себя в подъезде коробку для батареек и сдать их на переработку\n"
            "9\\. Организовать субботник у себя во дворе\n"
            "*3 балла*\n"
            "1\\. Рассказать на своей странице в группе Вконтакте об участии в эко\\-квесте \\(в посте обязательно должно быть описание какого\\-либо задания и фотография с его выполнением с хештегом \\#ЧистовСоветском\\)\n"
            "2\\. Начать у себя дома сортировать мусор \\(фото от каждого члена команды\\)\n"
            "3\\. Сходить в магазин за продуктами с многоразовыми пакетами/авоськами\n"
            "4\\. Сделать общее фото команды во время уборки территорий\n"
            "5\\. Предложите свою идею о том, как привлечь больше людей к раздельному сбору мусора \\- опубликуйте пост у себя на странице в соц\\.сетях с этой идеей\\.\n\n"
            "*Какие призы?*\n"
            "1 место \\- выходные в глэмпинге для всей команды;\n"
            "2 место \\- сертификаты в Ozon;\n"
            "3 место \\- умные колонки и часы\\.\n\n"
            "*Как определится победитель?*\n"
            "Команда с наибольшим количеством баллов на момент окончания игры\\."
        )
        keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")]])
        await safe_delete_message(query.message)
        await context.bot.send_message(chat_id=update.effective_chat.id, text=faq_text, parse_mode="MarkdownV2", reply_markup=keyboard)

    elif data == "my_team":
        await show_team_info(update, context)

    elif data == "back_to_main":
        await start(update, context, edit_message=True)

    elif data == "tasks_menu":
        await show_tasks_menu(update, context)

    elif data == "my_tasks":
        await my_tasks(update, context)

# ------------------- Просмотр команды -------------------
async def show_team_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("[TRACE] show_team_info called")
    query = update.callback_query
    user_id = update.effective_user.id

    team = await get_user_team(user_id)
    if not team:
        await query.message.reply_text("У вас ещё нет команды.")
        return

    team_id, team_name, score = team
    participants = await get_team_participants(team_id)

    text = f"👥 Команда «{team_name}»\n"
    text += f"🏆 Очки: {score}\n\n"
    text += f"Участники ({len(participants)}):\n"
    for i, (full_name, username) in enumerate(participants, 1):
        text += f"{i}. {full_name} {username}\n"

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📋 Задания", callback_data="tasks_menu")],
        [InlineKeyboardButton("📊 Мои задания", callback_data="my_tasks")],
        [InlineKeyboardButton("✏️ Редактировать", callback_data=f"edit_team_{team_id}")],
        [InlineKeyboardButton("🗑️ Удалить команду", callback_data=f"delete_team_{team_id}")],
        [InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")]
    ])
    await safe_delete_message(query.message)
    await context.bot.send_message(chat_id=update.effective_chat.id, text=text, reply_markup=keyboard)

# ------------------- Удаление команды -------------------
async def delete_team_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("[TRACE] delete_team_handler called")
    query = update.callback_query
    await query.answer()
    data = query.data
    team_id = int(data.split("_")[2])
    await delete_team(team_id)
    await query.message.reply_text("✅ Команда удалена.")
    await start(update, context, edit_message=True)

# ------------------- Создание / Редактирование команды -------------------
async def team_entry(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("[TRACE] team_entry called")
    query = update.callback_query
    await query.answer()
    user_id = update.effective_user.id
    data = query.data

    if data == "add_team":
        user = update.effective_user
        full_name = user.full_name
        username = f"@{user.username}" if user.username else "@unknown"
        user_temp_data[user_id] = {
            "participants": [{"full_name": full_name, "username": username, "user_id": user_id}],
            "is_editing": False
        }
        await update_or_send_message(update, context, "Введите название вашей команды:")
        return WAITING_TEAM_NAME

    elif data.startswith("edit_team_"):
        team_id = int(data.split("_")[2])
        participants = await get_team_participants(team_id)
        team = await get_user_team(user_id)

        async with aiosqlite.connect(DB_PATH) as db:
            cursor = await db.execute("SELECT user_id FROM teams WHERE id = ?", (team_id,))
            row = await cursor.fetchone()
            creator_user_id = row[0] if row else user_id

        participants_list = []
        for fn, un in participants:
            p_data = {"full_name": fn, "username": un}
            if un.lower() == f"@{update.effective_user.username}".lower() if update.effective_user.username else False:
                p_data["user_id"] = creator_user_id
            participants_list.append(p_data)

        user_temp_data[user_id] = {
            "team_id": team_id,
            "name": team[1],
            "participants": participants_list,
            "is_editing": True,
            "creator_user_id": creator_user_id
        }
        await safe_delete_message(query.message)
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("⏭️ Пропустить", callback_data="skip_name_edit")],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_from_edit_name")]
        ])
        await update_or_send_message(
            update, context,
            f"Редактирование команды «{team[1]}»\n\nВведите новое название или нажмите «Пропустить», чтобы оставить текущее.",
            reply_markup=keyboard
        )
        return WAITING_TEAM_NAME

async def receive_team_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("[TRACE] receive_team_name called")
    user_id = update.effective_user.id
    team_name = update.message.text.strip()
    await safe_delete_message(update.message)

    for word in FORBIDDEN_WORDS:
        if word.lower() in team_name.lower():
            await update_or_send_message(
                update, context,
                "❌ Название содержит недопустимое слово. Пожалуйста, выберите другое название."
            )
            return WAITING_TEAM_NAME

    data = user_temp_data.get(user_id)
    if not data:
        await start(update, context)
        return ConversationHandler.END

    if data.get("is_editing"):
        if team_name == data["name"]:
            await show_participant_management(update, context)
            return MANAGING_PARTICIPANTS

        async with aiosqlite.connect(DB_PATH) as db:
            cursor = await db.execute(
                "SELECT id FROM teams WHERE user_id = ? AND name = ? AND id != ?",
                (user_id, team_name, data["team_id"])
            )
            if await cursor.fetchone():
                await update_or_send_message(
                    update, context,
                    "❌ У вас уже есть команда с таким названием. Введите другое название или нажмите «Пропустить»."
                )
                return WAITING_TEAM_NAME

        data["name"] = team_name
        await show_participant_management(update, context)
        return MANAGING_PARTICIPANTS

    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT id FROM teams WHERE name = ?", (team_name,))
        if await cursor.fetchone():
            await update_or_send_message(
                update, context,
                "❌ Команда с таким названием уже существует. Пожалуйста, выберите другое название."
            )
            return WAITING_TEAM_NAME

    data["name"] = team_name
    await show_participant_management(update, context)
    return MANAGING_PARTICIPANTS

async def show_participant_management(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("[TRACE] show_participant_management called")
    user_id = update.effective_user.id
    data = user_temp_data.get(user_id)
    if not data:
        await start(update, context)
        return ConversationHandler.END

    participants = data.get("participants", [])
    count = len(participants)

    text = f"Команда: {data['name']}\n\nУчастники ({count}/{MAX_PARTICIPANTS}):\n"
    if participants:
        for i, p in enumerate(participants, 1):
            text += f"{i}. {p['full_name']} {p['username']}\n"
    else:
        text += "— пока нет участников —\n"
    text += f"\nДобавьте от {MIN_PARTICIPANTS} до {MAX_PARTICIPANTS} участников."

    await update_or_send_message(
        update, context, text,
        reply_markup=participant_management_keyboard(count)
    )

async def participant_management_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("[TRACE] participant_management_callback called")
    query = update.callback_query
    action = query.data
    user_id = update.effective_user.id

    if action == "add_participant":
        await query.answer()
        data = user_temp_data.get(user_id, {})
        data.pop("pending_participant_text", None)
        data.pop("pending_confirmation", None)

        text = (
            "➕ *Добавление участника*\n\n"
            "Введите данные в формате:\n"
            "`Фамилия Имя @username`\n\n"
            "📌 *Пример:*\n"
            "`Иванов Иван @ivanov`\n\n"
            "После ввода нажмите кнопку ✅ *Добавить* или 🔙 *Назад* для отмены."
        )
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ Добавить", callback_data="confirm_add_participant")],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_participants_from_add")]
        ])
        await update_or_send_message(update, context, text, reply_markup=keyboard, parse_mode="Markdown")
        return WAITING_PARTICIPANT_DATA

    elif action == "delete_participant":
        await query.answer()
        data = user_temp_data.get(user_id)
        if not data or not data.get("participants"):
            await query.answer("Нет участников для удаления", show_alert=True)
            return MANAGING_PARTICIPANTS
        await show_participant_delete_menu(update, context)
        return WAITING_PARTICIPANT_DELETE

    elif action == "finish_team":
        return await save_team(update, context)

    elif action == "cancel_team":
        await query.answer()
        user_temp_data.pop(user_id, None)
        await start(update, context)
        return ConversationHandler.END

async def receive_participant_data(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("[TRACE] receive_participant_data called")
    user_id = update.effective_user.id
    text = update.message.text.strip()
    await safe_delete_message(update.message)

    data = user_temp_data.get(user_id)
    if not data:
        await start(update, context)
        return ConversationHandler.END

    data["pending_participant_text"] = text

    new_text = (
        f"➕ *Добавление участника*\n\n"
        f"Введённые данные:\n`{text}`\n\n"
        f"Если всё верно, нажмите ✅ *Добавить*.\n"
        f"Или введите другие данные."
    )
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Добавить", callback_data="confirm_add_participant")],
        [InlineKeyboardButton("🔙 Назад", callback_data="back_to_participants_from_add")]
    ])
    await update_or_send_message(update, context, new_text, reply_markup=keyboard, parse_mode="Markdown")
    return WAITING_PARTICIPANT_DATA

async def waiting_participant_data_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("[TRACE] waiting_participant_data_callback called")
    query = update.callback_query
    action = query.data
    user_id = update.effective_user.id

    if action == "back_to_participants_from_add":
        await query.answer()
        await show_participant_management(update, context)
        return MANAGING_PARTICIPANTS

    elif action == "confirm_add_participant":
        data = user_temp_data.get(user_id, {})
        pending_text = data.get("pending_participant_text")
        if not pending_text:
            await query.answer("Сначала введите данные участника", show_alert=True)
            return WAITING_PARTICIPANT_DATA

        is_valid, full_name, username = validate_participant_input(pending_text)
        if not is_valid:
            await query.answer("❌ Неверный формат! Используйте: Фамилия Имя @username", show_alert=True)
            return WAITING_PARTICIPANT_DATA

        for p in data.get("participants", []):
            if p["username"].lower() == username.lower():
                await query.answer("❌ Этот участник уже в команде!", show_alert=True)
                return WAITING_PARTICIPANT_DATA

        if len(data.get("participants", [])) >= MAX_PARTICIPANTS:
            await query.answer(f"❌ Максимум {MAX_PARTICIPANTS} участников!", show_alert=True)
            return WAITING_PARTICIPANT_DATA

        already_warned = data.get("pending_confirmation") == username
        if not already_warned:
            exists = await check_username_exists(context.bot, username)
            if not exists:
                data["pending_confirmation"] = username
                await query.answer(
                    "⚠️ Не удалось проверить пользователя. Нажмите «Добавить» ещё раз для подтверждения.",
                    show_alert=True
                )
                return WAITING_PARTICIPANT_DATA

        data["participants"].append({"full_name": full_name, "username": username})
        data.pop("pending_participant_text", None)
        data.pop("pending_confirmation", None)
        await query.answer("✅ Участник добавлен!")
        await show_participant_management(update, context)
        return MANAGING_PARTICIPANTS

async def show_participant_delete_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("[TRACE] show_participant_delete_menu called")
    user_id = update.effective_user.id
    data = user_temp_data.get(user_id)
    participants = [(p["full_name"], p["username"]) for p in data.get("participants", [])]

    await update_or_send_message(
        update, context,
        "Выберите участника для удаления:",
        reply_markup=participant_delete_keyboard(participants)
    )

async def delete_participant_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("[TRACE] delete_participant_handler called")
    query = update.callback_query
    data = query.data
    user_id = update.effective_user.id

    if data == "back_to_participants":
        await query.answer()
        await show_participant_management(update, context)
        return MANAGING_PARTICIPANTS

    try:
        idx = int(data.split("_")[2])
    except (IndexError, ValueError):
        await query.answer("❌ Ошибка данных.", show_alert=True)
        return WAITING_PARTICIPANT_DELETE

    temp = user_temp_data.get(user_id)
    if not temp:
        await query.answer("❌ Данные команды не найдены.", show_alert=True)
        return WAITING_PARTICIPANT_DELETE

    participants = temp.get("participants", [])
    if idx < 0 or idx >= len(participants):
        await query.answer("❌ Участник не найден.", show_alert=True)
        return WAITING_PARTICIPANT_DELETE

    participant = participants[idx]

    creator_user_id = temp.get("creator_user_id", user_id)
    is_captain = False
    if participant.get("user_id") == creator_user_id:
        is_captain = True
    elif update.effective_user.username and participant["username"].lower() == f"@{update.effective_user.username}".lower():
        is_captain = True

    if is_captain:
        await query.answer("❌ Нельзя удалить капитана команды!", show_alert=True)
        return WAITING_PARTICIPANT_DELETE

    del temp["participants"][idx]
    await query.answer("✅ Участник удалён.")
    await show_participant_management(update, context)
    return MANAGING_PARTICIPANTS

async def save_team(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("[TRACE] save_team called")
    query = update.callback_query
    user_id = update.effective_user.id
    data = user_temp_data.pop(user_id, None)

    if not data or len(data["participants"]) < MIN_PARTICIPANTS:
        await query.answer(f"В команде должно быть минимум {MIN_PARTICIPANTS} участника!", show_alert=True)
        return MANAGING_PARTICIPANTS

    if data.get("is_editing"):
        clean_participants = []
        for p in data["participants"]:
            clean_participants.append({"full_name": p["full_name"], "username": p["username"]})
        await update_team(data["team_id"], data["name"], clean_participants)
        await query.message.reply_text("✅ Команда обновлена!")
    else:
        clean_participants = []
        for p in data["participants"]:
            clean_participants.append({"full_name": p["full_name"], "username": p["username"]})
        await create_team(user_id, data["name"], clean_participants)
        await query.message.reply_text(f"✅ Команда «{data['name']}» успешно создана!")

    await start(update, context)
    return ConversationHandler.END

# ------------------- Callback-обработчики для WAITING_TEAM_NAME -------------------
async def skip_name_edit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("[TRACE] skip_name_edit called")
    query = update.callback_query
    await query.answer()
    await show_participant_management(update, context)
    return MANAGING_PARTICIPANTS

async def back_from_edit_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("[TRACE] back_from_edit_name called")
    query = update.callback_query
    await query.answer()
    user_id = update.effective_user.id
    user_temp_data.pop(user_id, None)
    team = await get_user_team(user_id)
    if team:
        team_id, team_name, score = team
        participants = await get_team_participants(team_id)
        text = f"👥 Команда «{team_name}»\n🏆 Очки: {score}\n\nУчастники ({len(participants)}):\n"
        for i, (full_name, username) in enumerate(participants, 1):
            text += f"{i}. {full_name} {username}\n"
        keyboard = team_info_keyboard(team_id)
        await safe_edit_or_send(update, context, text, reply_markup=keyboard, message_id=query.message.message_id)
    else:
        await start(update, context, edit_message=True)
    return ConversationHandler.END

# ------------------- Меню заданий для пользователя -------------------
async def show_tasks_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, message_id: int = None):
    print("[TRACE] show_tasks_menu called")
    query = update.callback_query
    if query:
        await query.answer()
    text = "Выберите категорию заданий:"
    reply_markup = tasks_menu_keyboard()
    if message_id:
        new_id = await safe_edit_or_send(update, context, text, reply_markup, message_id=message_id)
    else:
        new_id = await safe_edit_or_send(update, context, text, reply_markup, message_id=query.message.message_id if query else None)
    if query:
        context.user_data['last_bot_message_id'] = new_id

async def show_tasks_by_type(update: Update, context: ContextTypes.DEFAULT_TYPE, task_type_override: str = None, message_id: int = None):
    query = update.callback_query
    if query:
        await query.answer()
    data = query.data if query and not task_type_override else None
    if task_type_override:
        task_type = task_type_override
    elif data == "tasks_main":
        task_type = "main"
    elif data == "tasks_extra":
        task_type = "extra"
    else:
        task_type = "extra"
    print(f"[TRACE] show_tasks_by_type called: data={data}, task_type={task_type}")

    if task_type == "main":
        today = date.today()
        if today < MAIN_TASKS_AVAILABLE_DATE:
            text = f"⏳ Основные задания станут доступны с {MAIN_TASKS_AVAILABLE_DATE.strftime('%d.%m.%Y')}."
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data="tasks_menu")]])
        else:
            text = (
                "📍 <b>Выбирайте зону и приходите на локацию с 9 до 12 часов.</b>\n"
                "На точке вас встретит регистрационный стол:\n"
                "1️⃣ Получите спец. инвентарь.\n"
                "2️⃣ Отметьте команду.\n"
                "3️⃣ Выполните задание.\n"
                "4️⃣ Сдайте инвентарь и отметьтесь по окончанию уборки.\n"
                "5️⃣ Отправьте фото до/после в этот чат-бот.\n"
                "6️⃣ Администратор проверит фото и начислит баллы.\n\n"
                "👇 <b>Выберите участок для уборки:</b>"
            )
            keyboard = plots_keyboard()   # уже InlineKeyboardMarkup
    else:
        tasks = await get_extra_tasks()
        if not tasks:
            text = "Нет доступных дополнительных заданий."
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data="tasks_menu")]])
        else:
            text = "Дополнительные задания:\n\n"
            kb_buttons = []
            for t in tasks:
                btn_text = t['title'][:50]
                kb_buttons.append([InlineKeyboardButton(btn_text, callback_data=f"extra_preset_{t['id']}")])
            kb_buttons.append([InlineKeyboardButton("🔙 Назад", callback_data="tasks_menu")])
            keyboard = InlineKeyboardMarkup(kb_buttons)

    mid = message_id if message_id else (query.message.message_id if query else None)
    new_id = await safe_edit_or_send(update, context, text, reply_markup=keyboard, parse_mode="HTML", message_id=mid)
    if query:
        context.user_data['last_bot_message_id'] = new_id

async def handle_plot_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    plot_num = int(data.split("_")[1])
    preset = PLOT_TASKS.get(plot_num)
    if not preset:
        await query.answer("Задание не найдено.", show_alert=True)
        return

    user_id = update.effective_user.id
    team = await get_user_team(user_id)
    if not team:
        await query.answer("У вас нет команды.", show_alert=True)
        return
    team_id, _, _ = team

    task_id = 1000 + plot_num
    await create_task_response(task_id, team_id)

    caption = f"📋 Задание: {preset['title']}\n\n{preset['description']}"
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Принять", callback_data=f"accept_plot_{task_id}"),
         InlineKeyboardButton("❌ Отклонить", callback_data=f"reject_task_{task_id}")]
    ])

    if preset.get("photo_path") and os.path.exists(preset["photo_path"]):
        try:
            with open(preset["photo_path"], 'rb') as photo:
                await context.bot.send_photo(
                    chat_id=user_id,
                    photo=photo,
                    caption=caption,
                    reply_markup=keyboard
                )
        except Exception as e:
            logger.error(f"Ошибка при отправке фото для участка {plot_num}: {e}")
            await context.bot.send_message(
                chat_id=user_id,
                text=caption,
                reply_markup=keyboard
            )
    else:
        await context.bot.send_message(
            chat_id=user_id,
            text=caption,
            reply_markup=keyboard
        )

    await safe_delete_message(query.message)

async def handle_extra_preset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    task_id = int(data.split("_")[2])
    user_id = update.effective_user.id
    team = await get_user_team(user_id)
    if not team:
        await query.answer("У вас нет команды.", show_alert=True)
        return
    team_id, _, _ = team

    tasks = await get_extra_tasks()
    task = next((t for t in tasks if t['id'] == task_id), None)
    if not task:
        await query.answer("Задание не найдено.", show_alert=True)
        return

    await create_task_response(task_id, team_id)

    caption = f"📋 {task['title']}\n\n{task['description']}"
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Принять", callback_data=f"accept_extra_{task_id}"),
         InlineKeyboardButton("❌ Отклонить", callback_data=f"reject_task_{task_id}")]
    ])

    if task.get("photo_file_id"):
        await context.bot.send_photo(
            chat_id=user_id,
            photo=task["photo_file_id"],
            caption=caption,
            reply_markup=keyboard
        )
    else:
        await context.bot.send_message(
            chat_id=user_id,
            text=caption,
            reply_markup=keyboard
        )

    await safe_delete_message(query.message)

# ------------------- Обработка квестовых заданий -------------------
async def task_response_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("[TRACE] task_response_callback called")
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = update.effective_user.id

    team = await get_user_team(user_id)
    if not team:
        await query.answer("У вас нет команды!", show_alert=True)
        return

    team_id, _, _ = team
    message = query.message
    message_id = message.message_id

    # Отклонение / Назад
    if data.startswith("reject_task_") or data == "back_from_extra_task":
        task_id = int(data.split("_")[2]) if data.startswith("reject_task_") else None
        if task_id and 1000 < task_id <= 1005:
            await safe_delete_message(message)
            await show_tasks_by_type(update, context, task_type_override="main")
        else:
            await show_tasks_by_type(update, context, task_type_override="extra", message_id=message_id)
        return

    # Принятие основного задания (два фото, без кнопок)
    if data.startswith("accept_plot_"):
        task_id = int(data.split("_")[2])
        await update_task_response(team_id, task_id, status="accepted")
        await safe_delete_message(message)
        await context.bot.send_message(chat_id=user_id, text="✅ Задание принято! Сначала отправьте фото ДО.")
        context.user_data['awaiting_photo'] = ('before', task_id)
        return

    # Принятие дополнительного задания (одно фото, без кнопок)
    if data.startswith("accept_extra_"):
        task_id = int(data.split("_")[2])
        await update_task_response(team_id, task_id, status="accepted")
        await safe_delete_message(message)
        await context.bot.send_message(chat_id=user_id, text="✅ Задание принято! Отправьте фото выполненного задания.")
        context.user_data['awaiting_photo'] = ('extra', task_id)
        return

    # Старые обработчики upload_... больше не нужны, их можно удалить или оставить пустыми
    if data.startswith("upload_before_") or data.startswith("upload_after_") or data.startswith("upload_extra_"):
        # Эти кнопки больше не используются, просто отвечаем
        await query.answer("Пожалуйста, просто отправьте фото в чат.")
        return

async def back_from_extra_task(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await show_tasks_by_type(update, context, task_type_override="extra", message_id=query.message.message_id)

async def receive_photo_upload(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("[TRACE] receive_photo_upload called")
    user_id = update.effective_user.id
    if 'awaiting_photo' not in context.user_data:
        return

    photo_type, task_id = context.user_data['awaiting_photo']
    team = await get_user_team(user_id)
    if not team:
        await update.message.reply_text("У вас нет команды.")
        return

    team_id, team_name, _ = team
    photo_file_id = update.message.photo[-1].file_id

    if photo_type == 'before':
        await update_task_response(team_id, task_id, photo_before=photo_file_id)
        await update.message.reply_text("✅ Фото ДО сохранено. Теперь отправьте фото ПОСЛЕ.")
        context.user_data['awaiting_photo'] = ('after', task_id)

    elif photo_type == 'after':
        await update_task_response(team_id, task_id, photo_after=photo_file_id, status='submitted')
        await update.message.reply_text("✅ Фото ПОСЛЕ сохранено. Задание отправлено на проверку!")
        context.user_data.pop('awaiting_photo', None)

        # Уведомление админу
        task_info = f"основное задание (Участок {task_id - 1000})" if 1000 < task_id <= 1005 else f"задание #{task_id}"
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=f"📬 Команда *{team_name}* отправила на проверку {task_info}",
            parse_mode="Markdown"
        )
        async with aiosqlite.connect(DB_PATH) as db:
            cursor = await db.execute(
                "SELECT photo_before_file_id, photo_after_file_id FROM task_responses WHERE team_id = ? AND task_id = ?",
                (team_id, task_id)
            )
            row = await cursor.fetchone()
            if row:
                if row[0]:
                    await context.bot.send_photo(chat_id=ADMIN_ID, photo=row[0], caption=f"Фото ДО – {task_info}")
                if row[1]:
                    await context.bot.send_photo(chat_id=ADMIN_ID, photo=row[1], caption=f"Фото ПОСЛЕ – {task_info}")

        await asyncio.sleep(2)
        await return_to_tasks_menu(update, context)

    elif photo_type == 'extra':
        await update_task_response(team_id, task_id, photo_before=photo_file_id, status='submitted')
        await update.message.reply_text("✅ Фото сохранено. Задание отправлено на проверку!")
        context.user_data.pop('awaiting_photo', None)

        task_info = f"дополнительное задание (ID {task_id})"
        if 6 <= task_id <= 19:
            async with aiosqlite.connect(DB_PATH) as db:
                cursor = await db.execute("SELECT title FROM task_presets WHERE id = ?", (task_id,))
                row = await cursor.fetchone()
                if row:
                    task_info = f"дополнительное задание «{row[0]}»"
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=f"📬 Команда *{team_name}* отправила на проверку {task_info}",
            parse_mode="Markdown"
        )
        await context.bot.send_photo(chat_id=ADMIN_ID, photo=photo_file_id, caption=f"Фото к заданию: {task_info}")

        await asyncio.sleep(2)
        await return_to_tasks_menu(update, context)

# ------------------- Мои задания -------------------
async def my_tasks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = update.effective_user.id
    team = await get_user_team(user_id)
    if not team:
        await query.answer("У вас нет команды.", show_alert=True)
        return
    team_id, team_name, _ = team
    responses = await get_team_task_responses(team_id)
    score = await get_team_score(team_id)
    if not responses:
        text = f"🏆 Очки: {score}\n\nУ вас пока нет отправленных заданий."
    else:
        text = f"📊 *Статусы заданий команды «{team_name}»*\n"
        text += f"🏆 Всего очков: {score}\n\n"
        for r in responses:
            text += f"• {r['task_title']}: {r['status_text']}\n"
    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data="my_team")]])
    await safe_delete_message(query.message)
    await context.bot.send_message(chat_id=update.effective_chat.id, text=text, reply_markup=keyboard, parse_mode="Markdown")

# ------------------- ConversationHandler -------------------
conv_handler = ConversationHandler(
    entry_points=[
        CallbackQueryHandler(team_entry, pattern="^(add_team|edit_team_)"),
    ],
    states={
        WAITING_TEAM_NAME: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, receive_team_name),
            CallbackQueryHandler(skip_name_edit, pattern="^skip_name_edit$"),
            CallbackQueryHandler(back_from_edit_name, pattern="^back_from_edit_name$")
        ],
        MANAGING_PARTICIPANTS: [
            CallbackQueryHandler(participant_management_callback, pattern="^(add_participant|delete_participant|finish_team|cancel_team)$")
        ],
        WAITING_PARTICIPANT_DATA: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, receive_participant_data),
            CallbackQueryHandler(waiting_participant_data_callback, pattern="^(confirm_add_participant|back_to_participants_from_add)$")
        ],
        WAITING_PARTICIPANT_DELETE: [
            CallbackQueryHandler(delete_participant_handler, pattern="^(del_part_|back_to_participants)")
        ],
    },
    fallbacks=[CallbackQueryHandler(lambda u, c: start(u, c), pattern="^cancel_team$")],
    allow_reentry=True
)