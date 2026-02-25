"""Сценарий 3: Запись на консультацию (проверка согласия и 13 полей)"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from loguru import logger


# 13 обязательных полей для консультации
REQUIRED_FIELDS = [
    'telegram_id',
    'name',
    'age',
    'gender',
    'region_living',
    'work_regions',  # JSON: [{region, start_date, end_date}]
    'marital_status',
    'work_status',
    'maternity_leave',  # Только для Ж
    'work_started_age',
    'has_special_experience',
    'non_insurance_periods',  # JSON
    'disability_status'
]

# Читаемые названия полей
FIELD_NAMES = {
    'telegram_id': 'Telegram ID',
    'name': 'Имя',
    'age': 'Возраст',
    'gender': 'Пол',
    'region_living': 'Регион проживания',
    'work_regions': 'Регионы работы с датами',
    'marital_status': 'Семейный статус',
    'work_status': 'Рабочий статус',
    'maternity_leave': 'Декрет (дата начала/окончания, длительность)',
    'work_started_age': 'С какого возраста стаж',
    'has_special_experience': 'Наличие специального стажа',
    'non_insurance_periods': 'Нестраховые периоды (армия, уход, декрет)',
    'disability_status': 'Инвалидность'
}


def check_profile_completeness(profile: dict) -> tuple[bool, list]:
    """
    Проверить полноту профиля для консультации
    
    Args:
        profile: Профиль пользователя
        
    Returns:
        tuple: (все_заполнено, список_недостающих_полей)
    """
    if not profile:
        return False, REQUIRED_FIELDS.copy()
    
    missing = []
    
    for field in REQUIRED_FIELDS:
        # Telegram ID всегда есть
        if field == 'telegram_id':
            continue
        
        # Декрет только для женщин
        if field == 'maternity_leave' and profile.get('gender') != 'Ж':
            continue
        
        # Проверяем наличие значения
        value = profile.get(field)
        
        # Для списков и JSON проверяем что не пустые
        if field in ['work_regions', 'non_insurance_periods']:
            if not value or (isinstance(value, list) and len(value) == 0):
                missing.append(field)
        else:
            if not value:
                missing.append(field)
    
    return len(missing) == 0, missing


async def start_consultation(query_or_update, context: ContextTypes.DEFAULT_TYPE):
    """
    Начать процесс записи на консультацию
    
    Args:
        query_or_update: CallbackQuery или Update
        context: Контекст бота
    """
    # Определяем тип входящего объекта
    if hasattr(query_or_update, 'callback_query'):
        # Это Update
        query = query_or_update.callback_query
        user = query.from_user
    else:
        # Это CallbackQuery
        query = query_or_update
        user = query.from_user
    
    user_id = user.id
    
    logger.info(f"[СЦЕНАРИЙ 3] Пользователь {user_id} начал запись на консультацию")
    
    # Получаем репозиторий
    repo = context.bot_data.get('user_repo')
    if not repo:
        await query.message.reply_text("⚠️ Ошибка: база данных недоступна")
        return
    
    # ШАГ 1: ЗАПРОС СОГЛАСИЯ НА ОБРАБОТКУ ДАННЫХ
    if not context.user_data.get('privacy_consent'):
        text = """📋 Запись на консультацию

Для записи необходимо ваше согласие на обработку персональных данных.

Мы собираем информацию о вашей пенсионной ситуации для предоставления консультации.

Даете согласие?"""
        
        keyboard = [
            [InlineKeyboardButton("✅ Согласен", callback_data='privacy_agree')],
            [InlineKeyboardButton("❌ Отказаться", callback_data='privacy_decline')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(text, reply_markup=reply_markup)
        return
    
    # ШАГ 2: ПРОВЕРКА ПРОФИЛЯ
    profile = repo.get_profile(user_id)
    is_complete, missing = check_profile_completeness(profile)
    
    if not is_complete:
        # Профиль неполный - начинаем дозаполнение
        missing_names = [FIELD_NAMES.get(f, f) for f in missing]
        
        text = f"""Проверяю ваш профиль...

Не хватает данных для консультации:
"""
        for i, name in enumerate(missing_names[:5], 1):  # Показываем первые 5
            text += f"{i}. {name}\n"
        
        if len(missing_names) > 5:
            text += f"... и еще {len(missing_names) - 5} полей\n"
        
        text += "\nДавайте заполним недостающую информацию."
        
        keyboard = [
            [InlineKeyboardButton("✏️ Заполнить профиль", callback_data='fill_profile_start')],
            [InlineKeyboardButton("❌ Отменить", callback_data='cancel_consultation')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Сохраняем список недостающих полей
        context.user_data['missing_fields'] = missing
        
        await query.edit_message_text(text, reply_markup=reply_markup)
        return
    
    # ШАГ 3: ВСЕ ДАННЫЕ ЕСТЬ - СОЗДАЕМ HTML И ОТПРАВЛЯЕМ
    await query.edit_message_text("✅ Профиль полный! Формирую заявку на консультацию...")
    
    await create_consultation_request(query, context, user, profile)


async def handle_scenario_3(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработчик текстовых сообщений в сценарии 3
    
    Если пользователь в процессе дозаполнения профиля, обрабатываем его ответы
    
    Args:
        update: Update объект
        context: Контекст бота
    """
    # Проверяем, не идет ли дозаполнение профиля
    if context.user_data.get('filling_profile'):
        # Обрабатывается через ConversationHandler в profile_fill.py
        return
    
    # Если просто текст - напоминаем что мы в сценарии консультации
    await update.message.reply_text(
        "Вы в процессе записи на консультацию.\n\n"
        "Используйте кнопки для продолжения или вернитесь к общению командой /start"
    )


async def handle_privacy_consent(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработчик согласия/отказа на обработку данных
    
    Args:
        update: Update объект
        context: Контекст бота
    """
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    
    if query.data == 'privacy_agree':
        # Согласие получено
        context.user_data['privacy_consent'] = True
        logger.info(f"[СЦЕНАРИЙ 3] Пользователь {user_id} дал согласие на обработку данных")
        
        # Продолжаем процесс консультации
        await start_consultation(query, context)
        
    elif query.data == 'privacy_decline':
        # Отказ
        logger.info(f"[СЦЕНАРИЙ 3] Пользователь {user_id} отказался от обработки данных")
        
        await query.edit_message_text(
            "Понятно. Без согласия на обработку данных я не могу записать вас на консультацию.\n\n"
            "Если передумаете - выберите 'Запись на консультацию' снова."
        )
        
        # Возвращаем в сценарий 1
        context.user_data['current_scenario'] = 1


async def create_consultation_request(query, context: ContextTypes.DEFAULT_TYPE, user, profile: dict):
    """
    Создать заявку на консультацию и отправить админу
    
    Args:
        query: CallbackQuery
        context: Контекст бота
        user: User объект
        profile: Профиль пользователя
    """
    user_id = user.id
    repo = context.bot_data.get('user_repo')
    
    try:
        # Генерируем HTML файл
        from .html_generator import generate_consultation_html
        
        # Получаем всю историю сообщений
        all_messages = repo.get_message_history(user_id, limit=100)
        
        # Генерируем HTML
        html_content = generate_consultation_html(profile, all_messages)
        
        # Сохраняем файл
        from datetime import datetime
        import os
        
        # Создаем директорию если нет
        os.makedirs('data/consultations', exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        html_file_path = f'data/consultations/consultation_{user_id}_{timestamp}.html'
        
        with open(html_file_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        # Создаем запись в БД
        request_id = repo.create_consultation_request(user_id, html_file_path)
        
        # Отправляем админу
        admin_id = 482990286  # @kes_2003
        
        try:
            with open(html_file_path, 'rb') as f:
                await context.bot.send_document(
                    chat_id=admin_id,
                    document=f,
                    filename=f"consultation_{request_id}.html",
                    caption=f"""📋 Новая заявка на консультацию

🆔 Заявка №{request_id}
👤 Пользователь: {profile.get('name', 'Без имени')}
📱 Telegram ID: {user_id}
📞 Телефон: {profile.get('phone_number', 'Не указан')}
📅 Дата: {datetime.now().strftime('%d.%m.%Y %H:%M')}"""
                )
            logger.info(f"[СЦЕНАРИЙ 3] Заявка #{request_id} отправлена администратору")
        except Exception as e:
            logger.error(f"[СЦЕНАРИЙ 3] Ошибка при отправке заявки администратору: {e}")
        
        # Уведомляем пользователя
        await query.message.reply_text(
            f"""✅ Заявка успешно отправлена!

📋 Ваш номер заявки: **{request_id}**

Специалист свяжется с вами в ближайшее время.
Обычное время ответа: 1-2 рабочих дня.

💡 Вы получите уведомление, когда заявка будет обработана.""",
            parse_mode='Markdown'
        )
        
        logger.info(f"[СЦЕНАРИЙ 3] Заявка #{request_id} создана для пользователя {user_id}")
        
        # Возвращаем в сценарий 1
        context.user_data['current_scenario'] = 1
        
    except Exception as e:
        logger.error(f"[СЦЕНАРИЙ 3] Ошибка при создании заявки: {e}", exc_info=True)
        await query.message.reply_text(
            "❌ Произошла ошибка при создании заявки. Попробуйте позже."
        )
