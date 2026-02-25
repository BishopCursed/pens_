"""Сценарий 2: Личный чат (детальные ответы с извлечением данных)"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from loguru import logger
from datetime import datetime
from .state_machine import ScenarioState


def get_personal_system_prompt() -> str:
    """
    Системный промпт для сценария 2 (личный чат)
    
    Returns:
        str: Системный промпт
    """
    return """Ты - персональный пенсионный консультант.

ПРАВИЛА ОТВЕТОВ:
1. Отвечай ДЕТАЛЬНО, с учетом данных пользователя
2. Используй информацию из профиля для персонализации
3. Задавай уточняющие вопросы для сбора недостающих данных
4. Будь конкретным в рекомендациях
5. Ссылайся на законы и нормативные акты

ФОРМАТ ОТВЕТА:
- Конкретный ответ с учетом профиля (2-4 предложения)
- Детальное объяснение если нужно
- Ссылка на закон (если есть в контексте)
- Рекомендации что делать дальше

СТИЛЬ:
- Персональный подход
- Конкретные цифры и даты
- Понятный язык без канцеляризмов
- Уточняющие вопросы для сбора данных

ПРИМЕРЫ:

Профиль: возраст 56, стаж 30 лет, регион Москва
Вопрос: "Когда мне на пенсию?"
Ответ: "В вашем случае (возраст 56, стаж 30 лет) вы сможете выйти на страховую пенсию в 65 лет - это 2035 год. Однако у вас большой стаж, возможно досрочный выход. У вас есть работа во вредных условиях или на Севере?"

Профиль: Не хватает данных о стаже
Вопрос: "Какая будет моя пенсия?"
Ответ: "Для расчета пенсии мне нужно знать ваш трудовой стаж и количество пенсионных баллов (ИПК). Сколько лет вы работали? Есть ли у вас выписка из СФР?"
"""


def format_profile_for_context(profile: dict) -> str:
    """
    Форматировать профиль для контекста
    
    Args:
        profile: Профиль пользователя
        
    Returns:
        str: Отформатированный профиль
    """
    if not profile:
        return "Профиль пользователя не заполнен."
    
    parts = []
    
    # Основные данные
    if profile.get('name'):
        parts.append(f"Имя: {profile['name']}")
    if profile.get('age'):
        parts.append(f"Возраст: {profile['age']} лет")
    if profile.get('gender'):
        parts.append(f"Пол: {profile['gender']}")
    if profile.get('region_living'):
        parts.append(f"Регион: {profile['region_living']}")
    
    # Семейный и рабочий статус
    if profile.get('marital_status'):
        parts.append(f"Семейный статус: {profile['marital_status']}")
    if profile.get('work_status'):
        parts.append(f"Рабочий статус: {profile['work_status']}")
    
    # Стаж и работа
    if profile.get('insurance_experience_years'):
        parts.append(f"Страховой стаж: {profile['insurance_experience_years']} лет")
    if profile.get('work_started_age'):
        parts.append(f"Начал работать с: {profile['work_started_age']} лет")
    
    # Регионы работы
    work_regions = profile.get('work_regions', [])
    if work_regions:
        regions_str = ", ".join([f"{wr['region']} ({wr.get('start_date', '?')}-{wr.get('end_date', '?')})" 
                                  for wr in work_regions])
        parts.append(f"Регионы работы: {regions_str}")
    
    # ИПК
    if profile.get('ipk_current'):
        parts.append(f"ИПК (пенсионные баллы): {profile['ipk_current']}")
    
    # Специальный стаж
    if profile.get('has_special_experience'):
        parts.append(f"Специальный стаж: ДА")
        if profile.get('special_experience_details'):
            parts.append(f"Детали: {profile['special_experience_details']}")
    
    # Нестраховые периоды
    non_insurance = profile.get('non_insurance_periods', [])
    if non_insurance:
        periods_str = ", ".join([f"{p['type']}: {p.get('duration_months', '?')} мес." 
                                  for p in non_insurance])
        parts.append(f"Нестраховые периоды: {periods_str}")
    
    # Декрет (для женщин)
    if profile.get('gender') == 'Ж' and profile.get('maternity_leave'):
        ml = profile['maternity_leave']
        if ml.get('active'):
            parts.append("В декрете: ДА")
        elif ml.get('duration_months'):
            parts.append(f"Был в декрете: {ml['duration_months']} мес.")
    
    # Инвалидность
    if profile.get('disability_status'):
        parts.append(f"Инвалидность: {profile['disability_status']}")
    
    return "\n".join(parts) if parts else "Профиль почти пустой."


def format_session_history(session_history: list) -> str:
    """
    Форматировать историю сессии для контекста
    
    Args:
        session_history: История сессии
        
    Returns:
        str: Отформатированная история
    """
    if not session_history:
        return "История диалога пуста."
    
    formatted = []
    for msg in session_history:
        role = "Пользователь" if msg['role'] == 'user' else "Ассистент"
        formatted.append(f"{role}: {msg['content']}")
    
    return "\n".join(formatted)


async def handle_scenario_2(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработчик сценария 2: Личный чат
    
    Args:
        update: Update объект
        context: Контекст бота
    """
    user = update.effective_user
    user_id = user.id
    question = update.message.text
    
    logger.info(f"[СЦЕНАРИЙ 2] Вопрос от {user_id}: {question}")
    
    # Показываем что бот печатает
    await update.message.chat.send_action("typing")
    
    # Получаем компоненты
    assistant = context.bot_data.get('assistant')
    repo = context.bot_data.get('user_repo')
    
    if not assistant or not repo:
        await update.message.reply_text("⚠️ Бот не полностью инициализирован. Попробуйте позже.")
        logger.error("assistant или repo не найдены в bot_data")
        return
    
    try:
        # --- STATE MACHINE: проверка возврата 2→1 ---
        state_machine = context.bot_data.get('state_machine')
        if state_machine:
            profile_sm = repo.get_profile(user_id) or {}
            should_transit, target, reason = await state_machine.should_transition(
                question, ScenarioState.PERSONAL, profile_sm, cache=context.user_data
            )
            if should_transit and target == ScenarioState.GENERAL:
                logger.info(f"[AUTO 2→1] {reason}")
                context.user_data['current_scenario'] = ScenarioState.GENERAL
                # Перенаправляем в сценарий 1
                from .scenario_general import handle_scenario_1
                await handle_scenario_1(update, context)
                return

        # 1. ИЗВЛЕКАЕМ ДАННЫЕ ИЗ СООБЩЕНИЯ
        from .smart_profile_analyzer import SmartProfileAnalyzer
        
        analyzer = SmartProfileAnalyzer(assistant.gigachat)
        
        # Анализируем текущее сообщение
        extracted_data = await analyzer.analyze_messages_for_profile([
            {"content": question, "timestamp": datetime.now().isoformat()}
        ])
        
        # 2. ОБНОВЛЯЕМ ПРОФИЛЬ
        if extracted_data:
            current_profile = repo.get_profile(user_id) or {}
            
            # Мерджим новые данные (не перезаписываем существующие)
            updated = False
            for key, value in extracted_data.items():
                if value is not None and not current_profile.get(key):
                    current_profile[key] = value
                    updated = True
            
            if updated:
                repo.save_profile(user_id, current_profile)
                logger.info(f"[СЦЕНАРИЙ 2] Обновлен профиль {user_id}: {list(extracted_data.keys())}")
        
        # 3. ПОЛУЧАЕМ ПРОФИЛЬ И ИСТОРИЮ СЕССИИ
        profile = repo.get_profile(user_id) or {}
        session_history = repo.get_session_history(user_id)
        
        # 4. СОХРАНЯЕМ СООБЩЕНИЕ В ИСТОРИЮ СЕССИИ
        session_start = context.user_data.get('session_start', datetime.now())
        repo.add_session_message(user_id, 'user', question, session_start)
        
        # 5. ФОРМИРУЕМ РАСШИРЕННЫЙ КОНТЕКСТ
        profile_text = format_profile_for_context(profile)
        history_text = format_session_history(session_history)
        
        # Получаем RAG контекст
        rag_context = assistant.retriever.retrieve_and_format(question)
        
        # Строим полный промпт
        full_prompt = f"""ПРОФИЛЬ ПОЛЬЗОВАТЕЛЯ:
{profile_text}

ИСТОРИЯ ТЕКУЩЕГО ДИАЛОГА:
{history_text}

БАЗА ЗНАНИЙ:
{rag_context}

ВОПРОС ПОЛЬЗОВАТЕЛЯ:
{question}

Ответь детально с учетом профиля пользователя. БЕЗ упоминания источников."""
        
        # 6. ГЕНЕРИРУЕМ ОТВЕТ
        system_prompt = get_personal_system_prompt()
        answer = assistant.gigachat.generate_response(
            prompt=full_prompt,
            system_prompt=system_prompt,
            temperature=0.5,
            max_tokens=1500
        )
        
        # 7. СОХРАНЯЕМ ОТВЕТ В ИСТОРИЮ СЕССИИ
        repo.add_session_message(user_id, 'assistant', answer, session_start)
        
        # 8. ПРОВЕРЯЕМ ГОТОВНОСТЬ К СЦЕНАРИЮ 3
        questions_count = context.user_data.get('scenario_2_questions', 0) + 1
        context.user_data['scenario_2_questions'] = questions_count
        
        # Проверяем наличие основных данных для консультации
        required_fields = ['name', 'age', 'gender', 'region_living', 'work_regions', 
                          'marital_status', 'work_status', 'work_started_age']
        
        filled_count = sum(1 for field in required_fields if profile.get(field))
        
        # После 5 вопросов и если заполнено хотя бы 50% полей - предлагаем консультацию
        keyboard = None
        if questions_count >= 5 and filled_count >= len(required_fields) // 2:
            if not context.user_data.get('scenario_3_offered'):
                answer += "\n\n💡 У меня уже достаточно информации о вас. Хотите записаться на консультацию для детального разбора?"
                keyboard = [
                    [InlineKeyboardButton("📞 Записаться на консультацию", callback_data='scenario_3')]
                ]
                context.user_data['scenario_3_offered'] = True
        
        reply_markup = InlineKeyboardMarkup(keyboard) if keyboard else None
        
        # 9. ОТПРАВЛЯЕМ ОТВЕТ
        await update.message.reply_text(answer, reply_markup=reply_markup)
        
        # Сохраняем в общую историю
        repo.add_message_to_history(user_id, 'assistant', answer)
        
        logger.info(f"[СЦЕНАРИЙ 2] Ответ отправлен (вопрос #{questions_count}, заполнено {filled_count}/{len(required_fields)} полей)")
        
    except Exception as e:
        logger.error(f"[СЦЕНАРИЙ 2] Ошибка: {e}", exc_info=True)
        await update.message.reply_text(
            "😔 Извините, произошла ошибка. Попробуйте переформулировать вопрос."
        )
