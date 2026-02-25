"""Главный роутер сообщений с проверкой активности и переходами между сценариями"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from loguru import logger
from datetime import datetime, timedelta
from .state_machine import ScenarioStateMachine, ScenarioState


def should_show_welcome(last_active: datetime) -> bool:
    """
    Определить, нужно ли показать приветствие
    
    Args:
        last_active: Время последней активности
        
    Returns:
        bool: True если прошло 24+ часов или пользователь новый
    """
    if not last_active:
        return True
    
    # Проверка: прошло ли 24 часа
    time_since_last = datetime.now() - last_active
    return time_since_last > timedelta(hours=24)


async def show_welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Показать приветствие и 3 кнопки выбора сценария
    
    Args:
        update: Update объект
        context: Контекст бота
    """
    user = update.effective_user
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
    
    await update.message.reply_text(welcome_text, reply_markup=reply_markup)
    
    logger.info(f"Показано приветствие пользователю {user.id}")


async def route_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Главный роутер всех текстовых сообщений
    
    Args:
        update: Update объект
        context: Контекст бота
    """
    user = update.effective_user
    user_id = user.id
    message_text = update.message.text
    
    # Получаем репозиторий
    repo = context.bot_data.get('user_repo')
    if not repo:
        await update.message.reply_text("⚠️ Бот не полностью инициализирован. Попробуйте позже.")
        logger.error("user_repo не найден в bot_data")
        return
    
    # Проверка последней активности
    last_active = repo.get_last_active(user_id)
    
    if should_show_welcome(last_active):
        # Показываем приветствие и выход
        await show_welcome(update, context)
        return
    
    # Обновляем время активности
    repo.update_last_active(user_id)
    
    # Сохраняем сообщение в общую историю (для аналитики)
    repo.add_message_to_history(user_id, 'user', message_text)
    
    # Определяем текущий сценарий
    current_scenario = context.user_data.get('current_scenario', 1)
    
    logger.info(f"Роутинг сообщения от пользователя {user_id} в сценарий {current_scenario}")
    
    # --- STATE MACHINE: анализ намерения и автопереход ---
    # Инициализируем state machine если еще нет
    if 'state_machine' not in context.bot_data:
        assistant = context.bot_data.get('assistant')
        if assistant:
            context.bot_data['state_machine'] = ScenarioStateMachine(assistant.gigachat)
    
    state_machine = context.bot_data.get('state_machine')
    
    if state_machine and current_scenario in (ScenarioState.GENERAL, ScenarioState.PERSONAL):
        # Проверяем нужен ли переход
        profile = repo.get_profile(user_id) if repo else {}
        should_transit, target_state, reason = await state_machine.should_transition(
            message_text,
            current_scenario,
            profile,
            cache=context.user_data
        )
        
        if should_transit and target_state != current_scenario:
            logger.info(f"[STATE MACHINE] Переход {current_scenario}→{target_state}: {reason}")
            
            # ТИХИЙ ПЕРЕХОД (без уведомления пользователю)
            context.user_data['current_scenario'] = target_state
            current_scenario = target_state
            
            # Дополнительные действия при переходе в личный режим
            if target_state == ScenarioState.PERSONAL:
                repo.clear_session_history(user_id)
                context.user_data['session_start'] = datetime.now()
    
    # --- Роутинг по текущему состоянию ---
    if current_scenario == 1:
        from .scenario_general import handle_scenario_1
        await handle_scenario_1(update, context)
    elif current_scenario == 2:
        from .scenario_personal import handle_scenario_2
        await handle_scenario_2(update, context)
    elif current_scenario == 3:
        from .scenario_consultation import handle_scenario_3
        await handle_scenario_3(update, context)
    else:
        # По умолчанию - сценарий 1
        context.user_data['current_scenario'] = 1
        from .scenario_general import handle_scenario_1
        await handle_scenario_1(update, context)


async def handle_scenario_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработчик выбора сценария через кнопки
    
    Args:
        update: Update объект
        context: Контекст бота
    """
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    scenario = query.data  # 'scenario_1', 'scenario_2', 'scenario_3'
    
    # Получаем репозиторий
    repo = context.bot_data.get('user_repo')
    
    # Извлекаем номер сценария
    scenario_num = int(scenario.split('_')[1])
    context.user_data['current_scenario'] = scenario_num
    
    logger.info(f"Пользователь {user_id} выбрал сценарий {scenario_num}")
    
    # Сценарий 1: Общее общение
    if scenario_num == 1:
        await query.edit_message_text(
            "Отлично! Задавай любые вопросы о пенсиях.\n\n"
            "Я отвечу кратко и понятно. Если потребуется детальный разбор - "
            "перейдем к личному чату."
        )
        
    # Сценарий 2: Личный чат
    elif scenario_num == 2:
        # Очищаем историю сессии при входе в сценарий 2
        if repo:
            repo.clear_session_history(user_id)
        
        # Сохраняем время начала сессии
        context.user_data['session_start'] = datetime.now()
        
        await query.edit_message_text(
            "Перехожу в режим личного чата.\n\n"
            "Буду анализировать ваши ответы и собирать информацию для персональных рекомендаций.\n\n"
            "Задавайте вопросы о вашей пенсии!"
        )
        
    # Сценарий 3: Запись на консультацию
    elif scenario_num == 3:
        from .scenario_consultation import start_consultation
        await start_consultation(query, context)
