from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ConversationHandler
from config import ADMIN_ID
from database import (
    get_pending_submissions_by_type, get_submission_by_id, approve_submission, reject_submission,
    get_all_teams, add_team_score, delete_team, get_all_teams_with_score
)
import asyncio

WAITING_NOTIFY_TEXT = 10

# ------------------- Административное меню -------------------
async def admin_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        if update.message:
            await update.message.reply_text("⛔ Доступ запрещён.")
        elif update.callback_query:
            await update.callback_query.answer("⛔ Доступ запрещён.", show_alert=True)
        return

    keyboard = [
        [InlineKeyboardButton("📬 Проверка заданий", callback_data="admin_check_submissions")],
        [InlineKeyboardButton("📢 Отправить уведомление", callback_data="admin_notify")],
        [InlineKeyboardButton("🏆 Рейтинг команд", callback_data="admin_leaderboard")],
        [InlineKeyboardButton("🗑 Управление командами", callback_data="admin_manage_teams")],
        [InlineKeyboardButton("🔙 Выход", callback_data="admin_exit")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    if update.message:
        await update.message.reply_text(
            "🛠 *Административная панель*\nВыберите действие:",
            reply_markup=reply_markup,
            parse_mode="Markdown"
        )
    else:
        query = update.callback_query
        await query.edit_message_text(
            "🛠 *Административная панель*\nВыберите действие:",
            reply_markup=reply_markup,
            parse_mode="Markdown"
        )


async def admin_manage_teams(update, context):
    pass


async def admin_callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if update.effective_user.id != ADMIN_ID:
        await query.answer("⛔ Доступ запрещён.", show_alert=True)
        return

    if data == "admin_check_submissions":
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("📌 Основные задания", callback_data="admin_subs_main")],
            [InlineKeyboardButton("➕ Дополнительные задания", callback_data="admin_subs_extra")],
            [InlineKeyboardButton("🔙 Назад", callback_data="admin_back")]
        ])
        await query.edit_message_text(
            "Выберите тип заданий для проверки:",
            reply_markup=keyboard
        )

    elif data in ("admin_subs_main", "admin_subs_extra"):
        task_type = "main" if data == "admin_subs_main" else "extra"
        await show_submissions_list(update, context, task_type)

    elif data == "admin_notify":
        keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data="admin_back_from_notify")]])
        await query.edit_message_text(
            "📢 *Отправка уведомления*\n\n"
            "Введите текст сообщения, которое будет отправлено всем командам.\n"
            "Для отмены нажмите кнопку «Назад».",
            reply_markup=keyboard,
            parse_mode="Markdown"
        )
        return WAITING_NOTIFY_TEXT

    elif data == "admin_back":
        await admin_menu(update, context)

    elif data == "admin_exit":
        await query.edit_message_text("🛠 Админ‑панель закрыта.")

    elif data == "admin_leaderboard":
        teams = await get_all_teams_with_score()
        if not teams:
            text = "Нет зарегистрированных команд."
        else:
            text = "🏆 *Рейтинг команд:*\n\n"
            for i, t in enumerate(teams, 1):
                text += f"{i}. {t['name']} — {t['score']} очков\n"
        keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data="admin_back")]])
        await query.edit_message_text(text, reply_markup=keyboard, parse_mode="Markdown")

    elif data == "admin_manage_teams":
        teams = await get_all_teams_with_score()
        if not teams:
            text = "Нет зарегистрированных команд."
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data="admin_back")]])
            await query.edit_message_text(text, reply_markup=keyboard)
        else:
            text = "Выберите команду для удаления:"
            keyboard = []
            for t in teams:
                keyboard.append([InlineKeyboardButton(
                    f"{t['name']} (ID {t['id']})",
                    callback_data=f"admin_delete_team_{t['id']}"
                )])
            keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="admin_back")])
            await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

    elif data.startswith("admin_delete_team_"):
        team_id = int(data.split("_")[3])
        # Запрашиваем подтверждение
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ Да, удалить", callback_data=f"confirm_delete_team_{team_id}")],
            [InlineKeyboardButton("❌ Отмена", callback_data="admin_manage_teams")]
        ])
        await query.edit_message_text(
            f"⚠️ Вы уверены, что хотите удалить команду ID {team_id}?\nЭто действие нельзя отменить.",
            reply_markup=keyboard
        )

    elif data.startswith("confirm_delete_team_"):
        team_id = int(data.split("_")[3])
        await delete_team(team_id)
        await query.answer("Команда удалена.", show_alert=True)
        await admin_manage_teams(update, context)  # или возврат в меню управления командами

# ------------------- Вспомогательная функция показа списка -------------------
async def show_submissions_list(update: Update, context: ContextTypes.DEFAULT_TYPE, task_type: str):
    query = update.callback_query
    submissions = await get_pending_submissions_by_type(task_type)
    if not submissions:
        text = "📭 Нет заданий на проверке."
        keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data="admin_check_submissions")]]
    else:
        text = f"📋 *Задания на проверке ({'основные' if task_type == 'main' else 'дополнительные'}):*\n\n"
        keyboard = []
        for sub in submissions:
            text += f"🔹 {sub['team_name']} – {sub['task_desc'][:50]}...\n"
            keyboard.append([InlineKeyboardButton(
                f"👀 {sub['team_name']} (ID {sub['response_id']})",
                callback_data=f"view_sub_{sub['response_id']}"
            )])
        keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="admin_check_submissions")])
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

# ------------------- Уведомления -------------------
async def back_from_notify(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await admin_menu(update, context)
    return ConversationHandler.END

async def receive_notify_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return ConversationHandler.END
    text = update.message.text.strip()
    teams = await get_all_teams()
    success = 0
    for team_id, user_id in teams:
        try:
            await context.bot.send_message(user_id, text, parse_mode="Markdown")
            success += 1
        except Exception as e:
            print(f"Ошибка отправки {user_id}: {e}")
    await update.message.reply_text(f"✅ Уведомление отправлено {success} командам.\n\n{text[:100]}...")
    await admin_menu(update, context)
    return ConversationHandler.END

# ------------------- Проверка ответов -------------------
async def view_submission_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if update.effective_user.id != ADMIN_ID:
        return
    response_id = int(query.data.split("_")[2])
    sub = await get_submission_by_id(response_id)
    if not sub:
        await query.message.reply_text("Ответ не найден.")
        return
    if sub['photo_before']:
        await context.bot.send_photo(query.message.chat_id, sub['photo_before'],
                                     caption=f"📸 Фото – {sub['team_name']}, Задание: {sub['task_desc']}")
    if sub['photo_after']:
        await context.bot.send_photo(query.message.chat_id, sub['photo_after'],
                                     caption=f"📸 Фото ПОСЛЕ – {sub['team_name']}")
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Подтвердить", callback_data=f"approve_sub_{response_id}"),
         InlineKeyboardButton("❌ Отклонить", callback_data=f"reject_sub_{response_id}")],
        [InlineKeyboardButton("🔙 Назад", callback_data="admin_check_submissions")]
    ])
    await query.message.reply_text("Действие:", reply_markup=keyboard)

async def approve_submission_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if update.effective_user.id != ADMIN_ID:
        return
    response_id = int(query.data.split("_")[2])
    sub = await get_submission_by_id(response_id)
    if sub:
        points = await add_team_score(sub['team_id'], sub['task_id'])
        if points > 0:
            await query.answer(f"✅ Начислено {points} баллов!", show_alert=True)
        else:
            await query.answer("Баллы уже были начислены или произошла ошибка.", show_alert=True)
    await approve_submission(response_id)
    await query.edit_message_text("✅ Задание подтверждено!")
    if sub:
        await show_submissions_list(update, context, sub['task_type'])
    else:
        await admin_menu(update, context)

async def reject_submission_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if update.effective_user.id != ADMIN_ID:
        return
    response_id = int(query.data.split("_")[2])
    sub = await get_submission_by_id(response_id)
    await reject_submission(response_id)
    await query.edit_message_text("❌ Задание отклонено.")
    await show_submissions_list(update, context, sub['task_type'])

async def back_to_submissions_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    task_type = data.split("_")[3]
    await show_submissions_list(update, context, task_type)

# ------------------- ConversationHandler для уведомлений -------------------
notify_conv_handler = ConversationHandler(
    entry_points=[CallbackQueryHandler(admin_callback_handler, pattern="^admin_notify$")],
    states={
        WAITING_NOTIFY_TEXT: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, receive_notify_text),
            CallbackQueryHandler(back_from_notify, pattern="^admin_back_from_notify$")
        ],
    },
    fallbacks=[],
)