import asyncio
import logging
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from config import BOT_TOKEN
from database import init_db, init_presets
from handlers import (
    start, button_handler, conv_handler, delete_team_handler,
    task_response_callback, receive_photo_upload,
    show_tasks_menu, show_tasks_by_type, handle_plot_selection, handle_extra_preset,
    back_from_extra_task
)
from admin import (
    admin_menu, admin_callback_handler, notify_conv_handler,
    view_submission_callback, approve_submission_callback, reject_submission_callback
)

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

async def async_init():
    await init_db()
    await init_presets()
    logger.info("База данных инициализирована")

def main():
    asyncio.run(async_init())
    app = Application.builder().token(BOT_TOKEN).build()

    # Основные команды и меню
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_menu))
    app.add_handler(CallbackQueryHandler(button_handler, pattern="^(total_participants|faq|my_team|back_to_main|tasks_menu|my_tasks)$"))
    app.add_handler(CallbackQueryHandler(delete_team_handler, pattern="^delete_team_"))
    app.add_handler(conv_handler)

    # Административные обработчики
    app.add_handler(notify_conv_handler)
    app.add_handler(CallbackQueryHandler(admin_callback_handler, pattern="^admin_"))
    app.add_handler(CallbackQueryHandler(view_submission_callback, pattern="^view_sub_"))
    app.add_handler(CallbackQueryHandler(approve_submission_callback, pattern="^approve_sub_"))
    app.add_handler(CallbackQueryHandler(reject_submission_callback, pattern="^reject_sub_"))

    # Пользовательские задания
    app.add_handler(CallbackQueryHandler(show_tasks_by_type, pattern="^tasks_(main|extra)$"))
    app.add_handler(CallbackQueryHandler(handle_plot_selection, pattern="^plot_"))
    app.add_handler(CallbackQueryHandler(handle_extra_preset, pattern="^extra_preset_"))

    # Обработка ответов на задания
    app.add_handler(CallbackQueryHandler(task_response_callback, pattern="^(accept_plot_|accept_extra_|reject_task_|upload_before_|upload_after_|upload_extra_)"))
    app.add_handler(CallbackQueryHandler(back_from_extra_task, pattern="^back_from_extra_task$"))

    # Загрузка фото
    app.add_handler(MessageHandler(filters.PHOTO, receive_photo_upload))

    logger.info("Бот запущен...")
    app.run_polling()

if __name__ == "__main__":
    main()