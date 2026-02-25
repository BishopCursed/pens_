"""Обработчики команд /start, /help, /reset"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from loguru import logger


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработчик команды /start - показывает приветствие и 3 кнопки выбора сценария
    
    Args:
        update: Update объект
        context: Контекст бота
    """
    user = update.effective_user
    user_name = user.first_name if user.first_name else "Пользователь"
    
    logger.info(f"Пользователь {user.id} ({user.username}) запустил бота (/start)")
    
    # Обновляем время активности
    repo = context.bot_data.get('user_repo')
    if repo:
        repo.update_last_active(user.id)
    
    welcome_text = f"""Привет, {user_name}! 👋

Я - пенсионный помощник. Помогу разобраться с вопросами о пенсии.

Выбери удобный формат общения:"""
    
    keyboard = [
        [InlineKeyboardButton("💬 Общее общение", callback_data='scenario_1')],
        [InlineKeyboardButton("👤 Личный чат", callback_data='scenario_2')],
        [InlineKeyboardButton("📞 Запись на консультацию", callback_data='scenario_3')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(welcome_text, reply_markup=reply_markup)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработчик команды /help - показывает справку
    
    Args:
        update: Update объект
        context: Контекст бота
    """
    help_text = """📖 Справка по боту

🤖 Я помогу вам с пенсионными вопросами.

**Сценарии работы:**

1️⃣ **Общее общение** - Краткие ответы на вопросы о пенсиях без персонализации

2️⃣ **Личный чат** - Детальный разбор вашей пенсионной ситуации с учетом ваших данных

3️⃣ **Запись на консультацию** - Персональная консультация специалиста

**Команды:**
/start - Начать работу с ботом
/help - Показать эту справку
/reset - Сбросить текущий диалог
/clear_all - 🗑️ Полная очистка всех данных

Выберите сценарий и задавайте вопросы!"""
    
    keyboard = [
        [InlineKeyboardButton("🔙 Вернуться к выбору сценария", callback_data='back_to_start')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(help_text, parse_mode='Markdown', reply_markup=reply_markup)


async def reset_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработчик команды /reset - сбрасывает текущий диалог
    
    Args:
        update: Update объект
        context: Контекст бота
    """
    user = update.effective_user
    
    # Очищаем историю сессии
    repo = context.bot_data.get('user_repo')
    if repo:
        repo.clear_session_history(user.id)
    
    # Очищаем context.user_data
    context.user_data.clear()
    
    logger.info(f"Пользователь {user.id} сбросил диалог (/reset)")
    
    await update.message.reply_text(
        "✅ Диалог сброшен. История текущей сессии очищена.\n\n"
        "Используйте /start для выбора нового сценария."
    )


async def handle_back_to_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработчик кнопки возврата к началу
    
    Args:
        update: Update объект
        context: Контекст бота
    """
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    user_name = user.first_name if user.first_name else "Пользователь"
    
    welcome_text = f"""Привет, {user_name}! 👋

Я - пенсионный помощник. Помогу разобраться с вопросами о пенсии.

Выбери удобный формат общения:"""
    
    keyboard = [
        [InlineKeyboardButton("💬 Общее общение", callback_data='scenario_1')],
        [InlineKeyboardButton("👤 Личный чат", callback_data='scenario_2')],
        [InlineKeyboardButton("📞 Запись на консультацию", callback_data='scenario_3')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(welcome_text, reply_markup=reply_markup)


async def clear_all_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработчик команды /clear_all - запрашивает подтверждение на полное удаление данных
    
    Args:
        update: Update объект
        context: Контекст бота
    """
    user = update.effective_user
    
    logger.warning(f"Пользователь {user.id} ({user.username}) запросил полную очистку данных (/clear_all)")
    
    warning_text = """⚠️ **ПОЛНАЯ ОЧИСТКА ДАННЫХ** ⚠️

Вы собираетесь **БЕЗВОЗВРАТНО УДАЛИТЬ** все ваши данные:

❌ Профиль пользователя
❌ Всю историю сообщений
❌ Анализ выписки СФР
❌ Все заявки на консультации
❌ Историю текущей сессии

**Это действие НЕОБРАТИМО!**

После удаления вы начнете с чистого листа, как новый пользователь.

Вы уверены?"""
    
    keyboard = [
        [InlineKeyboardButton("🗑️ Да, удалить ВСЁ", callback_data='confirm_clear_all')],
        [InlineKeyboardButton("❌ Отмена", callback_data='cancel_clear_all')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        warning_text,
        parse_mode='Markdown',
        reply_markup=reply_markup
    )


async def handle_confirm_clear_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработчик подтверждения полной очистки данных
    
    Args:
        update: Update объект
        context: Контекст бота
    """
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    
    # Получаем репозиторий
    repo = context.bot_data.get('user_repo')
    if not repo:
        await query.edit_message_text("⚠️ Ошибка: база данных недоступна.")
        logger.error("user_repo не найден в bot_data при попытке удаления")
        return
    
    # Показываем процесс удаления
    await query.edit_message_text("🔄 Удаление всех данных...")
    
    # УДАЛЯЕМ ВСЕ ДАННЫЕ
    success = repo.delete_all_user_data(user.id)
    
    if success:
        # Очищаем context.user_data
        context.user_data.clear()
        
        logger.warning(f"✅ Все данные пользователя {user.id} ({user.username}) успешно удалены")
        
        # Показываем приветствие для нового пользователя
        user_name = user.first_name if user.first_name else "Пользователь"
        
        welcome_text = f"""✅ **Все данные удалены**

Привет, {user_name}! 👋

Вы начинаете с чистого листа.

Выберите удобный формат общения:"""
        
        keyboard = [
            [InlineKeyboardButton("💬 Общее общение", callback_data='scenario_1')],
            [InlineKeyboardButton("👤 Личный чат", callback_data='scenario_2')],
            [InlineKeyboardButton("📞 Запись на консультацию", callback_data='scenario_3')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            welcome_text,
            parse_mode='Markdown',
            reply_markup=reply_markup
        )
    else:
        await query.edit_message_text(
            "❌ Произошла ошибка при удалении данных. Попробуйте позже или обратитесь к администратору."
        )
        logger.error(f"Не удалось удалить данные пользователя {user.id}")


async def handle_cancel_clear_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработчик отмены очистки данных
    
    Args:
        update: Update объект
        context: Контекст бота
    """
    query = update.callback_query
    await query.answer("Операция отменена")
    
    user = query.from_user
    
    logger.info(f"Пользователь {user.id} отменил очистку данных")
    
    await query.edit_message_text(
        "✅ Операция отменена. Ваши данные сохранены.\n\n"
        "Используйте /start для продолжения работы."
    )
