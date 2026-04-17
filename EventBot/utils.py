from telegram import Message

def validate_participant_input(text: str):
    text = text.strip()
    parts = text.rsplit(' ', 1)
    if len(parts) != 2:
        return False, None, None
    name_part, username_part = parts
    if not username_part.startswith('@') or len(username_part) < 2:
        return False, None, None
    name_words = name_part.split()
    if len(name_words) < 2:
        return False, None, None
    return True, name_part, username_part

async def safe_delete_message(message: Message):
    try:
        await message.delete()
    except:
        pass

async def update_or_send_message(update, context, text, reply_markup=None, parse_mode=None):
    chat_id = update.effective_chat.id
    if 'last_bot_message_id' in context.user_data:
        try:
            await context.bot.delete_message(chat_id, context.user_data['last_bot_message_id'])
        except:
            pass
    msg = await context.bot.send_message(chat_id, text, reply_markup=reply_markup, parse_mode=parse_mode)
    context.user_data['last_bot_message_id'] = msg.message_id
    return msg

async def edit_or_send_message(update, context, text, reply_markup=None, parse_mode=None):
    chat_id = update.effective_chat.id
    message_id = context.user_data.get('last_bot_message_id')
    if message_id:
        try:
            await context.bot.edit_message_text(chat_id=chat_id, message_id=message_id,
                                                text=text, reply_markup=reply_markup, parse_mode=parse_mode)
            return
        except:
            pass
    msg = await context.bot.send_message(chat_id, text, reply_markup=reply_markup, parse_mode=parse_mode)
    context.user_data['last_bot_message_id'] = msg.message_id
    return msg

async def check_username_exists(bot, username: str) -> bool:
    """Проверяет, существует ли пользователь с данным username в Telegram."""
    if not username.startswith('@'):
        username = '@' + username
    try:
        await bot.get_chat(username)
        return True
    except Exception:
        return False