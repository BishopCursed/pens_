"""Тест на продолжительность жизни"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler
from loguru import logger
import sys

# Настройка логирования
logger.remove()
logger.add(sys.stderr, level="INFO")

# Состояния диалога
(AGE, GENDER, SMOKING, EXERCISE, CHRONIC_DISEASES, 
 STRESS, SLEEP_QUALITY, BMI, FAMILY_LONGEVITY) = range(9)


async def lifetest_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начало теста на продолжительность жизни"""
    user = update.effective_user
    logger.info(f"Пользователь {user.id} начал тест на продолжительность жизни")
    
    # Инициализация данных теста
    context.user_data['test_data'] = {}
    context.user_data['test_data']['base_life_expectancy'] = 73  # Базовая продолжительность
    
    message = """🧬 **Тест на продолжительность жизни**

Этот тест поможет вам оценить предполагаемую продолжительность жизни и понять, сколько лет вы проживете на пенсии.

Результаты помогут вам:
✅ Спланировать финансы на пенсию
✅ Оценить необходимые накопления
✅ Задуматься об улучшении образа жизни

📝 Ответьте на несколько вопросов (это займет 2-3 минуты)

**Вопрос 1 из 9**
Сколько вам полных лет?

Введите число:"""
    
    await update.message.reply_text(message, parse_mode='Markdown')
    return AGE


async def age_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка возраста"""
    try:
        age = int(update.message.text)
        if age < 18 or age > 100:
            await update.message.reply_text("Пожалуйста, введите корректный возраст (от 18 до 100)")
            return AGE
        
        context.user_data['test_data']['age'] = age
        
        # Кнопки для выбора пола
        keyboard = [
            [InlineKeyboardButton("Мужской", callback_data='gender_male')],
            [InlineKeyboardButton("Женский", callback_data='gender_female')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "**Вопрос 2 из 9**\nУкажите ваш пол:",
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
        return GENDER
        
    except ValueError:
        await update.message.reply_text("Пожалуйста, введите число")
        return AGE


async def gender_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка пола"""
    query = update.callback_query
    await query.answer()
    
    gender = query.data.split('_')[1]
    context.user_data['test_data']['gender'] = gender
    
    # Корректировка базовой продолжительности по полу
    if gender == 'female':
        context.user_data['test_data']['base_life_expectancy'] += 7  # Женщины живут дольше
    
    # Кнопки для вопроса о курении
    keyboard = [
        [InlineKeyboardButton("Не курю", callback_data='smoking_no')],
        [InlineKeyboardButton("Курю", callback_data='smoking_yes')],
        [InlineKeyboardButton("Бросил/бросила", callback_data='smoking_quit')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        "**Вопрос 3 из 9**\nВы курите?",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    return SMOKING


async def smoking_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка вопроса о курении"""
    query = update.callback_query
    await query.answer()
    
    smoking = query.data.split('_')[1]
    context.user_data['test_data']['smoking'] = smoking
    
    # Корректировка по курению
    if smoking == 'yes':
        context.user_data['test_data']['base_life_expectancy'] -= 10
    elif smoking == 'quit':
        context.user_data['test_data']['base_life_expectancy'] -= 2
    
    # Вопрос о физической активности
    keyboard = [
        [InlineKeyboardButton("Регулярно (3+ раз в неделю)", callback_data='exercise_regular')],
        [InlineKeyboardButton("Иногда (1-2 раза в неделю)", callback_data='exercise_sometimes')],
        [InlineKeyboardButton("Редко или никогда", callback_data='exercise_no')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        "**Вопрос 4 из 9**\nКак часто вы занимаетесь спортом или физической активностью?",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    return EXERCISE


async def exercise_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка вопроса о физической активности"""
    query = update.callback_query
    await query.answer()
    
    exercise = query.data.split('_')[1]
    context.user_data['test_data']['exercise'] = exercise
    
    if exercise == 'regular':
        context.user_data['test_data']['base_life_expectancy'] += 5
    elif exercise == 'sometimes':
        context.user_data['test_data']['base_life_expectancy'] += 2
    
    # Вопрос о хронических заболеваниях
    keyboard = [
        [InlineKeyboardButton("Нет", callback_data='chronic_no')],
        [InlineKeyboardButton("Одно заболевание", callback_data='chronic_one')],
        [InlineKeyboardButton("Несколько", callback_data='chronic_multiple')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        "**Вопрос 5 из 9**\nЕсть ли у вас хронические заболевания?",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    return CHRONIC_DISEASES


async def chronic_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка вопроса о хронических заболеваниях"""
    query = update.callback_query
    await query.answer()
    
    chronic = query.data.split('_')[1]
    context.user_data['test_data']['chronic'] = chronic
    
    if chronic == 'one':
        context.user_data['test_data']['base_life_expectancy'] -= 3
    elif chronic == 'multiple':
        context.user_data['test_data']['base_life_expectancy'] -= 7
    
    # Вопрос об уровне стресса
    keyboard = [
        [InlineKeyboardButton("Низкий", callback_data='stress_low')],
        [InlineKeyboardButton("Средний", callback_data='stress_medium')],
        [InlineKeyboardButton("Высокий", callback_data='stress_high')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        "**Вопрос 6 из 9**\nКакой у вас обычный уровень стресса?",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    return STRESS


async def stress_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка вопроса об уровне стресса"""
    query = update.callback_query
    await query.answer()
    
    stress = query.data.split('_')[1]
    context.user_data['test_data']['stress'] = stress
    
    if stress == 'low':
        context.user_data['test_data']['base_life_expectancy'] += 3
    elif stress == 'high':
        context.user_data['test_data']['base_life_expectancy'] -= 4
    
    # Вопрос о качестве сна
    keyboard = [
        [InlineKeyboardButton("Отличное (7-9 часов)", callback_data='sleep_good')],
        [InlineKeyboardButton("Среднее (5-7 часов)", callback_data='sleep_medium')],
        [InlineKeyboardButton("Плохое (менее 5 часов)", callback_data='sleep_bad')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        "**Вопрос 7 из 9**\nКак вы оцениваете качество своего сна?",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    return SLEEP_QUALITY


async def sleep_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка вопроса о качестве сна"""
    query = update.callback_query
    await query.answer()
    
    sleep = query.data.split('_')[1]
    context.user_data['test_data']['sleep'] = sleep
    
    if sleep == 'good':
        context.user_data['test_data']['base_life_expectancy'] += 3
    elif sleep == 'bad':
        context.user_data['test_data']['base_life_expectancy'] -= 3
    
    # Вопрос о долгожителях в семье
    keyboard = [
        [InlineKeyboardButton("Да, есть", callback_data='longevity_yes')],
        [InlineKeyboardButton("Нет", callback_data='longevity_no')],
        [InlineKeyboardButton("Не знаю", callback_data='longevity_unknown')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        "**Вопрос 8 из 9**\nЕсть ли в вашей семье долгожители (родственники, прожившие 85+ лет)?",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    return FAMILY_LONGEVITY


async def longevity_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка вопроса о долгожителях"""
    query = update.callback_query
    await query.answer()
    
    longevity = query.data.split('_')[1]
    context.user_data['test_data']['longevity'] = longevity
    
    if longevity == 'yes':
        context.user_data['test_data']['base_life_expectancy'] += 4
    
    # Последний вопрос
    await query.edit_message_text(
        "**Вопрос 9 из 9**\nУкажите ваш индекс массы тела (ИМТ).\n\n"
        "Если не знаете, введите 0 для пропуска.\n"
        "Формула: вес(кг) / рост(м)²\n\n"
        "Введите число:",
        parse_mode='Markdown'
    )
    return BMI


async def bmi_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ИМТ и показ результатов"""
    try:
        bmi = float(update.message.text)
        
        if bmi > 0:
            context.user_data['test_data']['bmi'] = bmi
            
            if 18.5 <= bmi <= 24.9:
                context.user_data['test_data']['base_life_expectancy'] += 3
            elif bmi < 18.5 or bmi > 30:
                context.user_data['test_data']['base_life_expectancy'] -= 3
        
        # Расчет результатов
        await show_results(update, context)
        return ConversationHandler.END
        
    except ValueError:
        await update.message.reply_text("Пожалуйста, введите число или 0 для пропуска")
        return BMI


async def show_results(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показ результатов теста"""
    test_data = context.user_data['test_data']
    predicted_age = test_data['base_life_expectancy']
    current_age = test_data['age']
    years_left = predicted_age - current_age
    
    # Возраст выхода на пенсию (упрощенно)
    retirement_age = 65 if test_data['gender'] == 'male' else 60
    years_on_pension = predicted_age - retirement_age if predicted_age > retirement_age else 0
    
    result_message = f"""🎯 **Результаты теста на продолжительность жизни**

📊 **Прогнозируемая продолжительность жизни:** {predicted_age} лет

⏳ **У вас впереди:** ~{years_left} лет

💰 **На пенсии вы проживете:** ~{years_on_pension} лет
(при выходе на пенсию в {retirement_age} лет)

---

💡 **Что это значит для вашей пенсии?**

Если вы планируете тратить 30 000 ₽ в месяц на пенсии, то за {years_on_pension} лет вам понадобится:
~{years_on_pension * 12 * 30000:,} ₽

📈 **Рекомендации:**
• Начните копить на пенсию прямо сейчас
• Рассмотрите дополнительные источники дохода
• Изучите возможности накопительной пенсии
• Узнайте о доступных льготах и выплатах

🏃 **Как улучшить прогноз:**
"""
    
    # Персонализированные рекомендации
    recommendations = []
    
    if test_data.get('smoking') == 'yes':
        recommendations.append("• Откажитесь от курения (+10 лет)")
    
    if test_data.get('exercise') in ['no', 'sometimes']:
        recommendations.append("• Увеличьте физическую активность (+3-5 лет)")
    
    if test_data.get('stress') == 'high':
        recommendations.append("• Снизьте уровень стресса (+4 года)")
    
    if test_data.get('sleep') != 'good':
        recommendations.append("• Улучшите качество сна (+3 года)")
    
    if recommendations:
        result_message += "\n".join(recommendations)
    else:
        result_message += "• Продолжайте вести здоровый образ жизни!"
    
    result_message += "\n\n❓ **Есть вопросы о пенсии?**\nЗадайте их мне прямо сейчас!"
    
    await update.message.reply_text(result_message, parse_mode='Markdown')
    
    logger.info(f"Пользователь {update.effective_user.id} завершил тест. Результат: {predicted_age} лет")


async def cancel_test(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена теста"""
    await update.message.reply_text(
        "Тест отменен. Вы можете начать заново командой /lifetest"
    )
    return ConversationHandler.END
