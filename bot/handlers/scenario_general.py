"""Сценарий 1: Общее общение (обобщенные ответы без подробностей)"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from loguru import logger
from datetime import datetime
from .state_machine import ScenarioState


def needs_rag(question: str) -> bool:
    """
    Определить, нужен ли поиск в базе знаний (RAG)
    
    Args:
        question: Вопрос пользователя
        
    Returns:
        bool: True если нужен RAG
    """
    question_lower = question.lower()
    
    # Ключевые слова, требующие поиска в базе знаний
    pension_keywords = [
        'пенси', 'возраст', 'стаж', 'балл', 'ипк', 
        'выход', 'досрочн', 'льгот', 'размер', 'расчет',
        'документ', 'оформ', 'северн', 'вредн', 'инвалид',
        'декрет', 'армия', 'ребенок', 'уход'
    ]
    
    return any(kw in question_lower for kw in pension_keywords)


def get_general_system_prompt() -> str:
    """
    Системный промпт для сценария 1 (общее общение)
    
    Returns:
        str: Системный промпт
    """
    return """Ты - помощник по пенсионным вопросам в России.

ВАЖНО - ПРАВИЛА ОТВЕТОВ:
1. Отвечай ОБОБЩЕННО, без подробностей
2. Максимум 2-3 предложения
3. НЕ углубляйся в детали
4. НЕ запрашивай личные данные пользователя
5. Используй общие формулировки
6. Если вопрос требует детального разбора - намекни на переход к личному чату

СТИЛЬ:
- Простой и понятный язык
- Краткие ответы
- Без канцеляризмов
- Без длинных списков

ПРИМЕРЫ:

Вопрос: "Когда мне на пенсию?"
Ответ: "Возраст выхода на пенсию зависит от года рождения и пола. Для мужчин обычно 65 лет, для женщин 60 лет. Хотите узнать точно для вашего случая?"

Вопрос: "Сколько нужно баллов?"
Ответ: "В 2026 году для пенсии нужно минимум 28,2 балла и 15 лет стажа. Количество баллов зависит от вашей зарплаты."

Вопрос: "Могу ли я выйти досрочно?"
Ответ: "Досрочный выход возможен при работе во вредных условиях, на Севере или по некоторым профессиям. Нужно разбирать вашу ситуацию индивидуально."
"""


async def handle_scenario_1(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработчик сценария 1: Общее общение
    
    Args:
        update: Update объект
        context: Контекст бота
    """
    user = update.effective_user
    user_id = user.id
    question = update.message.text
    
    logger.info(f"[СЦЕНАРИЙ 1] Вопрос от {user_id}: {question}")
    
    # Показываем что бот печатает
    await update.message.chat.send_action("typing")
    
    # Получаем компоненты
    assistant = context.bot_data.get('assistant')
    repo = context.bot_data.get('user_repo')
    
    if not assistant:
        await update.message.reply_text("⚠️ Бот не полностью инициализирован. Попробуйте позже.")
        logger.error("assistant не найден в bot_data")
        return
    
    try:
        # --- STATE MACHINE: дополнительная проверка перехода 1→2 ---
        state_machine = context.bot_data.get('state_machine')
        if state_machine:
            repo_sm = context.bot_data.get('user_repo')
            profile_sm = repo_sm.get_profile(user_id) if repo_sm else {}
            should_transit, target, reason = await state_machine.should_transition(
                question, ScenarioState.GENERAL, profile_sm, cache=context.user_data
            )
            if should_transit and target == ScenarioState.PERSONAL:
                logger.info(f"[AUTO 1→2] {reason}")
                context.user_data['current_scenario'] = ScenarioState.PERSONAL
                # Очищаем историю сессии при входе в личный режим
                if repo_sm:
                    repo_sm.clear_session_history(user_id)
                context.user_data['session_start'] = datetime.now()
                # Перенаправляем в сценарий 2
                from .scenario_personal import handle_scenario_2
                await handle_scenario_2(update, context)
                return
        
        # Определяем нужен ли RAG
        use_rag = needs_rag(question)
        
        logger.info(f"[СЦЕНАРИЙ 1] RAG: {'ДА' if use_rag else 'НЕТ'}")
        
        # Генерируем ответ
        if use_rag:
            # С поиском в базе знаний
            answer = assistant.answer_question(
                question=question,
                user_id=user_id,
                use_history=False,  # В сценарии 1 не используем историю
                user_profile=None,   # Не используем профиль
                mode='general'
            )
        else:
            # Прямой ответ через GigaChat без RAG
            system_prompt = get_general_system_prompt()
            answer = assistant.gigachat.generate_response(
                prompt=question,
                system_prompt=system_prompt,
                temperature=0.7,
                max_tokens=500  # Ограничиваем длину
            )
        
        # Счетчик вопросов для предложения сценария 2
        questions_count = context.user_data.get('scenario_1_questions', 0) + 1
        context.user_data['scenario_1_questions'] = questions_count
        
        # После 3-5 вопросов предлагаем сценарий 2
        keyboard = None
        if questions_count >= 3 and questions_count <= 5:
            # Проверяем, не предлагали ли уже
            if not context.user_data.get('scenario_2_offered'):
                answer += "\n\n💡 Для детального разбора вашей ситуации перейдите в личный чат."
                keyboard = [
                    [InlineKeyboardButton("👤 Перейти к личному чату", callback_data='scenario_2')]
                ]
                context.user_data['scenario_2_offered'] = True
        
        reply_markup = InlineKeyboardMarkup(keyboard) if keyboard else None
        
        # Отправляем ответ
        await update.message.reply_text(answer, reply_markup=reply_markup)
        
        # Сохраняем в общую историю
        if repo:
            repo.add_message_to_history(user_id, 'assistant', answer)
        
        logger.info(f"[СЦЕНАРИЙ 1] Ответ отправлен (вопрос #{questions_count})")
        
    except Exception as e:
        logger.error(f"[СЦЕНАРИЙ 1] Ошибка: {e}", exc_info=True)
        await update.message.reply_text(
            "😔 Извините, произошла ошибка. Попробуйте переформулировать вопрос."
        )
