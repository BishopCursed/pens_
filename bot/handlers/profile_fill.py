"""ConversationHandler для дозаполнения профиля перед консультацией"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ContextTypes, ConversationHandler, CommandHandler, 
    MessageHandler, CallbackQueryHandler, filters
)
from loguru import logger
import json


# Состояния ConversationHandler
(NAME, AGE, GENDER, REGION_LIVING, WORK_REGIONS, 
 MARITAL_STATUS, WORK_STATUS, MATERNITY_LEAVE,
 WORK_STARTED_AGE, SPECIAL_EXPERIENCE, NON_INSURANCE_PERIODS,
 DISABILITY) = range(12)

# Маппинг состояний на поля профиля
STATE_TO_FIELD = {
    NAME: 'name',
    AGE: 'age',
    GENDER: 'gender',
    REGION_LIVING: 'region_living',
    WORK_REGIONS: 'work_regions',
    MARITAL_STATUS: 'marital_status',
    WORK_STATUS: 'work_status',
    MATERNITY_LEAVE: 'maternity_leave',
    WORK_STARTED_AGE: 'work_started_age',
    SPECIAL_EXPERIENCE: 'has_special_experience',
    NON_INSURANCE_PERIODS: 'non_insurance_periods',
    DISABILITY: 'disability_status'
}

# Читаемые названия для вопросов
FIELD_QUESTIONS = {
    'name': 'Как вас зовут?',
    'age': 'Сколько вам лет?',
    'gender': 'Ваш пол?',
    'region_living': 'В каком регионе вы проживаете?',
    'work_regions': 'В каких регионах вы работали? (Укажите через запятую: Москва 2015-2020, Питер 2020-2023)',
    'marital_status': 'Ваш семейный статус?',
    'work_status': 'Ваш рабочий статус?',
    'maternity_leave': 'Были ли вы в декрете? (Да/Нет)',
    'work_started_age': 'С какого возраста вы начали работать?',
    'has_special_experience': 'Есть ли у вас специальный трудовой стаж (вредные условия, Север и т.д.)? (Да/Нет)',
    'non_insurance_periods': 'Были ли у вас нестраховые периоды (армия, уход за ребенком)? Опишите их.',
    'disability_status': 'Есть ли у вас инвалидность? Если да, укажите группу.'
}


async def start_fill_profile(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Начать дозаполнение профиля
    
    Args:
        update: Update объект
        context: Контекст бота
        
    Returns:
        int: Следующее состояние
    """
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    
    # Получаем список недостающих полей
    missing_fields = context.user_data.get('missing_fields', [])
    
    if not missing_fields:
        await query.edit_message_text("Профиль уже заполнен!")
        return ConversationHandler.END
    
    # Устанавливаем флаг что идет дозаполнение
    context.user_data['filling_profile'] = True
    context.user_data['current_field_index'] = 0
    
    # Получаем репозиторий и профиль
    repo = context.bot_data.get('user_repo')
    profile = repo.get_profile(user_id) if repo else {}
    context.user_data['profile'] = profile or {}
    
    logger.info(f"[PROFILE_FILL] Начато дозаполнение для {user_id}, недостающих полей: {len(missing_fields)}")
    
    # Начинаем с первого поля
    return await ask_next_field(query.message, context)


async def ask_next_field(message, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Задать вопрос по следующему недостающему полю
    
    Args:
        message: Message объект
        context: Контекст бота
        
    Returns:
        int: Следующее состояние или END
    """
    missing_fields = context.user_data.get('missing_fields', [])
    current_index = context.user_data.get('current_field_index', 0)
    
    # Проверяем есть ли еще поля
    if current_index >= len(missing_fields):
        # Все поля заполнены
        return await finish_fill_profile(message, context)
    
    # Получаем текущее поле
    current_field = missing_fields[current_index]
    question = FIELD_QUESTIONS.get(current_field, f"Укажите {current_field}")
    
    # Определяем состояние
    state = None
    for s, f in STATE_TO_FIELD.items():
        if f == current_field:
            state = s
            break
    
    if state is None:
        # Поле неизвестно - пропускаем
        logger.warning(f"[PROFILE_FILL] Неизвестное поле: {current_field}")
        context.user_data['current_field_index'] = current_index + 1
        return await ask_next_field(message, context)
    
    # Для полей с выбором - показываем кнопки
    keyboard = None
    
    if current_field == 'gender':
        keyboard = [
            [InlineKeyboardButton("Мужской", callback_data='fill_gender_М')],
            [InlineKeyboardButton("Женский", callback_data='fill_gender_Ж')]
        ]
    elif current_field == 'marital_status':
        keyboard = [
            [InlineKeyboardButton("Женат/Замужем", callback_data='fill_marital_женат')],
            [InlineKeyboardButton("Не женат/Не замужем", callback_data='fill_marital_не женат')],
            [InlineKeyboardButton("Разведен(а)", callback_data='fill_marital_разведен')],
            [InlineKeyboardButton("Вдовец/Вдова", callback_data='fill_marital_вдовец')]
        ]
    elif current_field == 'work_status':
        keyboard = [
            [InlineKeyboardButton("Работаю", callback_data='fill_work_работает')],
            [InlineKeyboardButton("Безработный", callback_data='fill_work_безработный')],
            [InlineKeyboardButton("Пенсионер", callback_data='fill_work_пенсионер')],
            [InlineKeyboardButton("Студент", callback_data='fill_work_студент')]
        ]
    
    reply_markup = InlineKeyboardMarkup(keyboard) if keyboard else None
    
    progress = f"[{current_index + 1}/{len(missing_fields)}] "
    await message.reply_text(progress + question, reply_markup=reply_markup)
    
    return state


async def collect_text_field(update: Update, context: ContextTypes.DEFAULT_TYPE, field_name: str) -> int:
    """
    Собрать текстовое поле
    
    Args:
        update: Update объект
        context: Контекст бота
        field_name: Название поля
        
    Returns:
        int: Следующее состояние
    """
    user_id = update.effective_user.id
    text = update.message.text.strip()
    
    # Сохраняем в профиле
    profile = context.user_data.get('profile', {})
    
    # Валидация и преобразование
    if field_name == 'age':
        try:
            age = int(text)
            if age < 18 or age > 100:
                await update.message.reply_text("Укажите корректный возраст (от 18 до 100)")
                return STATE_TO_FIELD.items().__iter__().__next__()[0]  # Текущее состояние
            profile['age'] = age
        except ValueError:
            await update.message.reply_text("Укажите возраст числом")
            return AGE
    
    elif field_name == 'work_started_age':
        try:
            age = int(text)
            if age < 14 or age > 70:
                await update.message.reply_text("Укажите корректный возраст начала работы (от 14 до 70)")
                return WORK_STARTED_AGE
            profile['work_started_age'] = age
        except ValueError:
            await update.message.reply_text("Укажите возраст числом")
            return WORK_STARTED_AGE
    
    elif field_name == 'work_regions':
        # Парсим регионы работы
        # Формат: "Москва 2015-2020, Питер 2020-2023"
        regions = []
        parts = text.split(',')
        for part in parts:
            part = part.strip()
            # Простой парсинг: "Регион YYYY-YYYY"
            tokens = part.split()
            if len(tokens) >= 2:
                region_name = ' '.join(tokens[:-1])
                dates = tokens[-1]
                if '-' in dates:
                    start_date, end_date = dates.split('-')
                    regions.append({
                        'region': region_name,
                        'start_date': start_date,
                        'end_date': end_date
                    })
        
        if regions:
            profile['work_regions'] = regions
        else:
            profile['work_regions'] = [{'region': text, 'start_date': '', 'end_date': ''}]
    
    elif field_name == 'non_insurance_periods':
        # Сохраняем как текст, потом можно распарсить через SmartProfileAnalyzer
        profile['non_insurance_periods'] = [{'type': 'other', 'duration_months': 0, 'start_date': '', 'end_date': '', 'description': text}]
    
    else:
        # Обычные текстовые поля
        profile[field_name] = text
    
    context.user_data['profile'] = profile
    
    # Переходим к следующему полю
    context.user_data['current_field_index'] = context.user_data.get('current_field_index', 0) + 1
    return await ask_next_field(update.message, context)


async def collect_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await collect_text_field(update, context, 'name')


async def collect_age(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await collect_text_field(update, context, 'age')


async def collect_region_living(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await collect_text_field(update, context, 'region_living')


async def collect_work_regions(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await collect_text_field(update, context, 'work_regions')


async def collect_work_started_age(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await collect_text_field(update, context, 'work_started_age')


async def collect_non_insurance_periods(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await collect_text_field(update, context, 'non_insurance_periods')


async def collect_disability(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip().lower()
    profile = context.user_data.get('profile', {})
    
    if text in ['нет', 'нету', 'не']:
        profile['disability_status'] = None
    else:
        profile['disability_status'] = update.message.text.strip()
    
    context.user_data['profile'] = profile
    context.user_data['current_field_index'] = context.user_data.get('current_field_index', 0) + 1
    return await ask_next_field(update.message, context)


async def handle_button_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Обработчик выбора через кнопки
    
    Args:
        update: Update объект
        context: Контекст бота
        
    Returns:
        int: Следующее состояние
    """
    query = update.callback_query
    await query.answer()
    
    data = query.data
    
    profile = context.user_data.get('profile', {})
    
    # Парсим callback_data
    if data.startswith('fill_gender_'):
        gender = data.replace('fill_gender_', '')
        profile['gender'] = gender
    elif data.startswith('fill_marital_'):
        status = data.replace('fill_marital_', '')
        profile['marital_status'] = status
    elif data.startswith('fill_work_'):
        status = data.replace('fill_work_', '')
        profile['work_status'] = status
    
    context.user_data['profile'] = profile
    
    # Переходим к следующему полю
    context.user_data['current_field_index'] = context.user_data.get('current_field_index', 0) + 1
    return await ask_next_field(query.message, context)


async def finish_fill_profile(message, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Завершить дозаполнение профиля
    
    Args:
        message: Message объект
        context: Контекст бота
        
    Returns:
        int: ConversationHandler.END
    """
    user_id = message.chat.id if hasattr(message, 'chat') else context._user_id
    
    # Сохраняем профиль
    profile = context.user_data.get('profile', {})
    repo = context.bot_data.get('user_repo')
    
    if repo and profile:
        profile['telegram_id'] = user_id
        repo.save_profile(user_id, profile)
        logger.info(f"[PROFILE_FILL] Профиль пользователя {user_id} обновлен")
    
    # Очищаем флаги
    context.user_data['filling_profile'] = False
    context.user_data.pop('missing_fields', None)
    context.user_data.pop('current_field_index', None)
    
    await message.reply_text(
        "✅ Профиль успешно заполнен!\n\n"
        "Теперь формирую заявку на консультацию..."
    )
    
    # Возвращаемся к сценарию 3 для создания заявки
    from .scenario_consultation import create_consultation_request
    
    # Эмулируем query для create_consultation_request
    class FakeQuery:
        def __init__(self, msg):
            self.message = msg
            self.from_user = msg.from_user if hasattr(msg, 'from_user') else None
    
    fake_query = FakeQuery(message)
    fake_query.from_user = type('User', (), {'id': user_id})()
    
    await create_consultation_request(fake_query, context, fake_query.from_user, profile)
    
    return ConversationHandler.END


async def cancel_fill_profile(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Отменить дозаполнение профиля
    
    Args:
        update: Update объект
        context: Контекст бота
        
    Returns:
        int: ConversationHandler.END
    """
    query = update.callback_query
    await query.answer()
    
    context.user_data['filling_profile'] = False
    context.user_data.pop('missing_fields', None)
    context.user_data.pop('current_field_index', None)
    
    await query.edit_message_text(
        "Заполнение профиля отменено.\n\n"
        "Вы можете вернуться к записи на консультацию позже."
    )
    
    # Возвращаем в сценарий 1
    context.user_data['current_scenario'] = 1
    
    return ConversationHandler.END
