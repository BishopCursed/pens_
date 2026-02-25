"""State Machine для автоматического переключения между сценариями"""
import json
import re
from loguru import logger


class ScenarioState:
    """Константы состояний"""
    GENERAL = 1       # Общее общение
    PERSONAL = 2      # Личный чат
    CONSULTATION = 3  # Консультация

    NAMES = {
        1: "Общее общение",
        2: "Личный чат",
        3: "Консультация"
    }

    @classmethod
    def get_name(cls, state: int) -> str:
        return cls.NAMES.get(state, "Неизвестно")


class ScenarioStateMachine:
    """
    Конечный автомат для управления сценариями бота.
    
    Правила переходов:
    - 1→2: АВТОМАТИЧЕСКИ при запросе детального разбора (тихо)
    - 2→1: АВТОМАТИЧЕСКИ при общих вопросах (тихо)
    - 2→3: ТОЛЬКО ВРУЧНУЮ (кнопка)
    - 3→1: После завершения консультации
    """

    def __init__(self, gigachat_client):
        """
        Инициализация state machine
        
        Args:
            gigachat_client: Клиент GigaChat для анализа намерений
        """
        self.gigachat = gigachat_client
        logger.info("[STATE MACHINE] Инициализирован")

    async def analyze_intent(self, message: str, current_state: int, cache: dict = None) -> dict:
        """
        Анализировать намерение пользователя через GigaChat.
        Результат кэшируется в cache (если передан) для избежания повторных вызовов.
        
        Args:
            message: Сообщение пользователя
            current_state: Текущее состояние (1, 2, 3)
            cache: Словарь для кэширования (обычно context.user_data)
            
        Returns:
            dict: {
                'intent_type': 'general'|'detail_request'|'consultation'|'casual',
                'confidence': 0-100,
                'reason': str
            }
        """
        # Проверяем кэш (избегаем двойных вызовов GigaChat за один turn)
        if cache is not None:
            cached = cache.get('_last_intent')
            cached_msg = cache.get('_last_intent_msg')
            if cached and cached_msg == message:
                logger.debug("[STATE MACHINE] Использован кэш intent")
                return cached
        
        # Быстрая проверка через паттерны (без обращения к GigaChat)
        quick_result = self._quick_detect(message, current_state)
        if quick_result:
            if cache is not None:
                cache['_last_intent'] = quick_result
                cache['_last_intent_msg'] = message
            return quick_result

        # Полный анализ через GigaChat
        state_name = ScenarioState.get_name(current_state)

        prompt = f"""Проанализируй сообщение пользователя и определи его намерение.

Текущее состояние бота: {state_name}
Сообщение: "{message}"

НАМЕРЕНИЯ:
1. "general" - Общий вопрос о пенсиях (НЕ требует личных данных)
   Примеры: "Что такое пенсионные баллы?", "Как рассчитывается пенсия?", "В каком возрасте выходят на пенсию?"

2. "detail_request" - Запрос детального разбора СВОЕЙ ситуации
   Признаки:
   - Использует "я", "мне", "моя пенсия", "мой стаж"
   - Просит "разобрать", "рассчитать для меня", "в моем случае"
   - Упоминает свои личные данные (возраст, место работы, стаж)
   Примеры: "Когда МНЕ на пенсию?", "Разберите МОЮ ситуацию", "Я работал 30 лет, когда могу выйти?"

3. "casual" - Просто общение, не связанное с пенсией
   Примеры: "Привет", "Спасибо", "Понятно", "Хорошо"

Верни ТОЛЬКО JSON без пояснений:
{{"intent_type": "general или detail_request или casual", "confidence": число от 0 до 100, "reason": "краткое объяснение"}}"""

        try:
            response = self.gigachat.generate_response(
                prompt=prompt,
                temperature=0.1,
                max_tokens=150
            )

            # Парсим JSON из ответа
            json_match = re.search(r'\{.*?\}', response, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                logger.debug(f"[STATE MACHINE] GigaChat intent: {result}")
                if cache is not None:
                    cache['_last_intent'] = result
                    cache['_last_intent_msg'] = message
                return result

        except Exception as e:
            logger.error(f"[STATE MACHINE] Ошибка анализа intent: {e}")

        # Fallback: остаемся в текущем состоянии
        fallback = {'intent_type': 'casual', 'confidence': 0, 'reason': 'parse error'}
        if cache is not None:
            cache['_last_intent'] = fallback
            cache['_last_intent_msg'] = message
        return fallback

    def _quick_detect(self, message: str, current_state: int) -> dict | None:
        """
        Быстрая детекция намерения через паттерны (без GigaChat).
        Возвращает результат только при высокой уверенности, иначе None.
        
        Args:
            message: Сообщение пользователя
            current_state: Текущее состояние
            
        Returns:
            dict | None: Результат или None если нужен GigaChat
        """
        msg = message.lower().strip()

        # --- Casual: очень короткие фразы ---
        casual_exact = {
            'привет', 'здравствуйте', 'хай', 'спасибо', 'благодарю',
            'понятно', 'ясно', 'хорошо', 'ок', 'да', 'нет', 'ага',
            'пока', 'до свидания'
        }
        if msg in casual_exact:
            return {'intent_type': 'casual', 'confidence': 95, 'reason': 'casual phrase'}

        # --- Detail request: личные местоимения + пенсионный контекст ---
        personal_markers = [
            r'\bмне\b', r'\bмоя\b', r'\bмой\b', r'\bмоего\b', r'\bмоей\b',
            r'\bмоём\b', r'\bмоем\b', r'\bу меня\b', r'\bя работал', r'\bя работаю',
            r'\bмогу ли я\b', r'\bкогда мне\b', r'\bсколько я\b',
            r'\bв моем случае\b', r'\bдля меня\b', r'\bмой стаж\b',
            r'\bмоя пенсия\b', r'\bмне на пенсию\b', r'\bмне положен\b'
        ]
        has_personal = any(re.search(p, msg) for p in personal_markers)

        if has_personal and current_state == ScenarioState.GENERAL:
            return {
                'intent_type': 'detail_request',
                'confidence': 85,
                'reason': 'personal pronouns detected'
            }

        # --- General: типичные общие вопросы ---
        general_markers = [
            r'^что такое\b', r'^как работает\b', r'^что значит\b',
            r'^объясни\b', r'^расскажи о\b', r'^в целом\b',
            r'^по закону\b', r'^какой закон\b', r'^что говорит закон\b'
        ]
        has_general = any(re.search(p, msg) for p in general_markers)

        if has_general and current_state == ScenarioState.PERSONAL:
            return {
                'intent_type': 'general',
                'confidence': 80,
                'reason': 'general question pattern'
            }

        # Нет уверенности - пусть GigaChat решает
        return None

    async def should_transition(
        self,
        message: str,
        current_state: int,
        profile: dict = None,
        cache: dict = None
    ) -> tuple:
        """
        Определить нужен ли переход между состояниями
        
        Args:
            message: Сообщение пользователя
            current_state: Текущее состояние (1, 2, 3)
            profile: Профиль пользователя (опционально)
            cache: Словарь для кэширования intent (обычно context.user_data)
            
        Returns:
            tuple: (should_transition: bool, target_state: int, reason: str)
        """
        # Сценарий 3 - выход только вручную
        if current_state == ScenarioState.CONSULTATION:
            return False, current_state, "Из консультации выход только вручную"

        # Анализируем намерение (с кэшированием)
        intent = await self.analyze_intent(message, current_state, cache=cache)
        intent_type = intent.get('intent_type', 'casual')
        confidence = intent.get('confidence', 0)
        reason = intent.get('reason', '')

        # --- ПЕРЕХОД 1→2: Запрос детального разбора ---
        if current_state == ScenarioState.GENERAL:
            if intent_type == 'detail_request' and confidence >= 70:
                return (
                    True,
                    ScenarioState.PERSONAL,
                    f"Запрос детального разбора ({confidence}%): {reason}"
                )
            return False, current_state, f"Остаемся в общем ({intent_type}, {confidence}%)"

        # --- ВОЗВРАТ 2→1: Общий вопрос без персонализации ---
        if current_state == ScenarioState.PERSONAL:
            if intent_type == 'general' and confidence >= 75:
                return (
                    True,
                    ScenarioState.GENERAL,
                    f"Общий вопрос без персонализации ({confidence}%): {reason}"
                )
            return False, current_state, f"Остаемся в личном ({intent_type}, {confidence}%)"

        return False, current_state, "Нет условий для перехода"
