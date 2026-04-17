from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from config import MIN_PARTICIPANTS, MAX_PARTICIPANTS

def main_menu_keyboard(has_team: bool):
    keyboard = []
    if has_team:
        keyboard.append([InlineKeyboardButton("👀 Моя команда", callback_data="my_team")])
    else:
        keyboard.append([InlineKeyboardButton("➕ Добавить команду", callback_data="add_team")])
    keyboard.append([InlineKeyboardButton("👥 Количество участников", callback_data="total_participants")])
    keyboard.append([InlineKeyboardButton("❓ FAQ", callback_data="faq")])
    return InlineKeyboardMarkup(keyboard)

def participant_management_keyboard(participants_count: int, min_participants: int = MIN_PARTICIPANTS, max_participants: int = MAX_PARTICIPANTS):
    keyboard = []
    if participants_count < max_participants:
        keyboard.append([InlineKeyboardButton("➕ Добавить участника", callback_data="add_participant")])
    if participants_count > 0:
        keyboard.append([InlineKeyboardButton("❌ Удалить участника", callback_data="delete_participant")])
    if participants_count >= min_participants:
        keyboard.append([InlineKeyboardButton("✅ Продолжить", callback_data="finish_team")])
    keyboard.append([InlineKeyboardButton("🔙 Отмена", callback_data="cancel_team")])
    return InlineKeyboardMarkup(keyboard)

def team_info_keyboard(team_id: int):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📋 Задания", callback_data="tasks_menu")],
        [InlineKeyboardButton("📊 Мои задания", callback_data="my_tasks")],
        [InlineKeyboardButton("✏️ Редактировать", callback_data=f"edit_team_{team_id}")],
        [InlineKeyboardButton("🗑️ Удалить команду", callback_data=f"delete_team_{team_id}")],
        [InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")]
    ])

def participant_delete_keyboard(participants: list):
    keyboard = []
    for idx, (full_name, username) in enumerate(participants):
        keyboard.append([
            InlineKeyboardButton(f"{idx+1}. {full_name} {username}", callback_data=f"del_part_{idx}")
        ])
    keyboard.append([InlineKeyboardButton("🔙 Назад к участникам", callback_data="back_to_participants")])
    return InlineKeyboardMarkup(keyboard)

def tasks_menu_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📌 Основные задания", callback_data="tasks_main")],
        [InlineKeyboardButton("➕ Дополнительные задания", callback_data="tasks_extra")],
        [InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")]
    ])

def plots_keyboard():
    keyboard = [
        [InlineKeyboardButton("🌳 Участок 1", callback_data="plot_1")],
        [InlineKeyboardButton("🌿 Участок 2", callback_data="plot_2")],
        [InlineKeyboardButton("🍃 Участок 3", callback_data="plot_3")],
        [InlineKeyboardButton("🌱 Участок 4", callback_data="plot_4")],
        [InlineKeyboardButton("🌲 Участок 5", callback_data="plot_5")],
        [InlineKeyboardButton("🔙 Назад", callback_data="tasks_menu")]
    ]
    return InlineKeyboardMarkup(keyboard)