from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from database import get_all_teams, create_task_response, get_task

async def send_task_to_all(context: ContextTypes.DEFAULT_TYPE, task_id: int = None):
    if not task_id:
        task_id = context.job.data['task_id']
    task = await get_task(task_id)
    if not task:
        print(f"Задание #{task_id} не найдено")
        return
    teams = await get_all_teams()
    for team_id, user_id in teams:
        await create_task_response(task_id, team_id)
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ Принять", callback_data=f"accept_task_{task_id}"),
             InlineKeyboardButton("❌ Отклонить", callback_data=f"reject_task_{task_id}")]
        ])
        caption = f"📋 *Задание #{task_id}*\n\n{task['description']}"
        try:
            if task['photo_file_id']:
                await context.bot.send_photo(chat_id=user_id, photo=task['photo_file_id'],
                                             caption=caption, reply_markup=keyboard, parse_mode="Markdown")
            else:
                await context.bot.send_message(chat_id=user_id, text=caption,
                                               reply_markup=keyboard, parse_mode="Markdown")
        except Exception as e:
            print(f"Ошибка отправки пользователю {user_id}: {e}")