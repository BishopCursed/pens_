"""Клиент для работы с GigaChat API"""
import requests
import uuid
import time
from typing import List, Dict, Optional
from loguru import logger
import sys

try:
    from gigachat import GigaChat
    from gigachat.models import Chat, Messages, MessagesRole
    GIGACHAT_SDK_AVAILABLE = True
except ImportError:
    logger.warning("⚠️ gigachat SDK не установлен, используем ручные запросы")
    GIGACHAT_SDK_AVAILABLE = False

# Настройка логирования
logger.remove()
logger.add(sys.stderr, level="INFO")


class GigaChatClient:
    """Клиент для генерации ответов через GigaChat API"""
    
    def __init__(
        self,
        credentials: str,
        scope: str = "GIGACHAT_API_PERS",
        model: str = "GigaChat",
        verify_ssl: bool = True,
        ca_bundle: str = None
    ):
        """
        Инициализация клиента GigaChat
        
        Args:
            credentials: Base64-encoded строка "client_id:client_secret"
            scope: Тип доступа (GIGACHAT_API_PERS / GIGACHAT_API_CORP)
            model: Модель GigaChat ('GigaChat', 'GigaChat-Plus', 'GigaChat-Pro', 'GigaChat-Lite')
            verify_ssl: Проверка SSL сертификатов (если False, отключает проверку)
            ca_bundle: Путь к файлу с CA сертификатами (если указан, используется вместо системных)
        """
        self.credentials = credentials
        self.scope = scope
        self.model = model
        
        # Определяем параметр verify для requests
        if ca_bundle:
            self.verify_ssl = ca_bundle  # Путь к bundle сертификатов
        elif verify_ssl:
            self.verify_ssl = True  # Использовать системные сертификаты
        else:
            self.verify_ssl = False  # Отключить проверку SSL
        
        self.base_url = "https://gigachat.devices.sberbank.ru/api/v1"
        self.auth_url = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
        
        self.access_token = None
        self.token_expires_at = 0
        
        logger.info(f"Инициализация GigaChat клиента (scope: {scope})")
        
        # Получаем токен при инициализации
        self._get_access_token()
    
    def _get_access_token(self) -> str:
        """
        Получение OAuth токена доступа (действует 30 минут)
        
        Returns:
            Access token
        """
        # Проверяем, не истек ли текущий токен
        if self.access_token and time.time() < self.token_expires_at - 60:
            return self.access_token
        
        logger.info("Запрос нового access token...")
        
        try:
            headers = {
                'Content-Type': 'application/x-www-form-urlencoded',
                'Accept': 'application/json',
                'RqUID': str(uuid.uuid4()),
                'Authorization': f'Basic {self.credentials}'
            }
            
            data = {
                'scope': self.scope
            }
            
            response = requests.post(
                self.auth_url,
                headers=headers,
                data=data,
                verify=self.verify_ssl,
                timeout=30
            )
            
            if response.status_code == 200:
                token_data = response.json()
                self.access_token = token_data['access_token']
                self.token_expires_at = token_data.get('expires_at', time.time() + 1800)
                
                logger.info(f"✅ Access token получен (истекает через {(self.token_expires_at - time.time())/60:.1f} мин)")
                return self.access_token
            else:
                logger.error(f"❌ Ошибка получения токена: {response.status_code} {response.text}")
                raise Exception(f"Не удалось получить access token: {response.status_code}")
                
        except Exception as e:
            logger.error(f"❌ Ошибка при запросе токена: {e}")
            raise
    
    def generate_response(
        self,
        prompt: str = None,
        messages: List[Dict[str, str]] = None,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        stream: bool = False,
        use_web_search: bool = False
    ) -> str:
        """
        Генерация ответа от GigaChat
        
        Args:
            prompt: Простой текстовый запрос (будет преобразован в messages)
            messages: Список сообщений в формате [{"role": "user/assistant/system", "content": "..."}]
            system_prompt: Системный промпт (будет добавлен в начало messages)
            temperature: Температура генерации (0.0 - детерминированно, 1.0 - креативно)
            max_tokens: Максимальное количество токенов в ответе
            stream: Потоковая генерация (пока не реализовано)
            use_web_search: Использовать встроенный веб-поиск GigaChat
            
        Returns:
            Текст ответа
        """
        # Обновляем токен если нужно
        self._get_access_token()
        
        # Формируем messages
        if messages is None:
            messages = []
        
        # Добавляем system prompt если передан
        if system_prompt and (not messages or messages[0].get('role') != 'system'):
            messages.insert(0, {'role': 'system', 'content': system_prompt})
        
        # Если передан простой prompt, добавляем как user message
        if prompt and not any(m.get('role') == 'user' and m.get('content') == prompt for m in messages):
            messages.append({'role': 'user', 'content': prompt})
        
        try:
            headers = {
                'Content-Type': 'application/json',
                'Accept': 'application/json',
                'Authorization': f'Bearer {self.access_token}'
            }
            
            payload = {
                'model': self.model,
                'messages': messages,
                'temperature': temperature,
                'max_tokens': max_tokens,
                'stream': stream
            }
            
            # Добавляем встроенный веб-поиск GigaChat если запрошено
            if use_web_search:
                payload['function_call'] = 'auto'
                payload['functions'] = [
                    {
                        "name": "search_internet",
                        "description": "Поиск актуальной информации в интернете о пенсионной системе России 2026",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "query": {
                                    "type": "string",
                                    "description": "Поисковый запрос"
                                }
                            },
                            "required": ["query"]
                        }
                    }
                ]
                logger.info("🌐 Включен встроенный веб-поиск GigaChat")
            
            logger.debug(f"Генерация ответа GigaChat (messages: {len(messages)})...")
            
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
                verify=self.verify_ssl,
                timeout=120
            )
            
            if response.status_code == 200:
                result = response.json()
                answer = result['choices'][0]['message']['content']
                
                logger.info(f"✅ Ответ получен (длина: {len(answer)} символов)")
                return answer
                
            elif response.status_code == 401:
                # Токен истек, обновляем и повторяем запрос
                logger.warning("⚠️ Токен истек, обновляем...")
                self.access_token = None
                self._get_access_token()
                return self.generate_response(prompt, messages, system_prompt, temperature, max_tokens, stream)
                
            elif response.status_code == 422:
                logger.error(f"❌ Ошибка валидации (422): превышен контекст модели или неверные параметры")
                return "Извините, запрос слишком длинный. Попробуйте сократить вопрос."
                
            elif response.status_code == 429:
                logger.error(f"❌ Превышен лимит запросов (429)")
                return "Извините, слишком много запросов. Попробуйте через минуту."
                
            else:
                logger.error(f"❌ Ошибка GigaChat API: {response.status_code} {response.text}")
                return "Извините, произошла ошибка при генерации ответа. Пожалуйста, попробуйте еще раз."
                
        except requests.exceptions.Timeout:
            logger.error("❌ Timeout при запросе к GigaChat")
            return "Извините, запрос занял слишком много времени. Попробуйте еще раз."
            
        except Exception as e:
            logger.error(f"❌ Ошибка при генерации ответа: {e}")
            return "Извините, произошла ошибка при генерации ответа. Пожалуйста, попробуйте еще раз."
    
    def analyze_image(
        self,
        image_base64: str,
        prompt: str = None,
        alt_text: str = "",
        context: str = ""
    ) -> str:
        """
        Анализ изображения через GigaChat Vision API
        
        Args:
            image_base64: Base64-кодированное изображение
            prompt: Дополнительный промпт для анализа
            alt_text: Альтернативный текст из markdown
            context: Контекст изображения (откуда оно)
            
        Returns:
            Текстовое описание содержимого изображения
        """
        # Обновляем токен если нужно
        self._get_access_token()
        
        # Формируем промпт для Vision
        if prompt is None:
            prompt = f"""Опиши подробно, что изображено на этой картинке.

Контекст: {context if context else 'Изображение из статьи о пенсионной системе России'}

ВАЖНО:
1. Если это ТАБЛИЦА - обязательно опиши структуру: названия столбцов, строк, все данные
2. Если это СКРИНШОТ интерфейса - опиши все видимые элементы, поля, кнопки
3. Если это СХЕМА/ГРАФИК - опиши что показано, какие данные
4. Будь максимально конкретным с цифрами, датами, именами

Альтернативный текст: {alt_text if alt_text else 'отсутствует'}"""
        
        try:
            import io
            import base64
            
            # ШАГ 1: Загружаем изображение через /files API
            logger.info("📤 Загрузка изображения в GigaChat...")
            
            # Декодируем base64 в байты
            image_bytes = base64.b64decode(image_base64)
            
            # Подготавливаем файл для загрузки
            files = {
                'file': ('image.png', io.BytesIO(image_bytes), 'image/png')
            }
            
            headers = {
                'Authorization': f'Bearer {self.access_token}'
            }
            
            # POST /files - загружаем изображение
            upload_response = requests.post(
                f"{self.base_url}/files",
                headers=headers,
                files=files,
                data={'purpose': 'general'},
                verify=self.verify_ssl,
                timeout=60
            )
            
            if upload_response.status_code == 401:
                # Токен истек, обновляем и повторяем
                logger.warning("⚠️ Токен истек при загрузке файла, обновляем...")
                self.access_token = None
                self._get_access_token()
                return self.analyze_image(image_base64, prompt, alt_text, context)
            
            if upload_response.status_code != 200:
                logger.error(f"❌ Ошибка загрузки файла: {upload_response.status_code} {upload_response.text}")
                return self._create_fallback_description(alt_text)
            
            file_id = upload_response.json()['id']
            logger.success(f"✅ Файл загружен: {file_id}")
            
            # ШАГ 2: Отправляем запрос на анализ с file_id
            payload = {
                'model': 'GigaChat-Pro',  # Модель с поддержкой Vision
                'messages': [{
                    'role': 'user',
                    'content': prompt,
                    'attachments': [file_id]  # ← ПРАВИЛЬНЫЙ ФОРМАТ для GigaChat Vision!
                }],
                'temperature': 0.1,  # Низкая температура для точности
                'max_tokens': 2000
            }
            
            logger.info("🔍 Отправка запроса на анализ изображения...")
            
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers={
                    'Content-Type': 'application/json',
                    'Accept': 'application/json',
                    'Authorization': f'Bearer {self.access_token}'
                },
                json=payload,
                verify=self.verify_ssl,
                timeout=180  # Vision может работать дольше
            )
            
            if response.status_code == 200:
                result = response.json()
                description = result['choices'][0]['message']['content']
                
                logger.success(f"✅ Описание получено (длина: {len(description)} символов)")
                
                # ШАГ 3: Удаляем файл для экономии места (опционально)
                try:
                    requests.post(
                        f"{self.base_url}/files/{file_id}/delete",
                        headers=headers,
                        verify=self.verify_ssl,
                        timeout=30
                    )
                    logger.debug(f"🗑️ Файл {file_id} удален")
                except Exception as e:
                    logger.debug(f"Не удалось удалить файл {file_id}: {e}")
                
                return description
                
            elif response.status_code == 401:
                # Токен истек, обновляем и повторяем
                logger.warning("⚠️ Токен истек при анализе, обновляем...")
                self.access_token = None
                self._get_access_token()
                
                # Удаляем загруженный файл
                try:
                    requests.post(
                        f"{self.base_url}/files/{file_id}/delete",
                        headers=headers,
                        verify=self.verify_ssl
                    )
                except:
                    pass
                
                return self.analyze_image(image_base64, prompt, alt_text, context)
                
            else:
                logger.error(f"❌ Ошибка Vision API: {response.status_code} {response.text}")
                
                # Удаляем файл
                try:
                    requests.post(
                        f"{self.base_url}/files/{file_id}/delete",
                        headers=headers,
                        verify=self.verify_ssl
                    )
                except:
                    pass
                
                return self._create_fallback_description(alt_text)
                
        except Exception as e:
            logger.error(f"❌ Ошибка при анализе изображения: {e}")
            import traceback
            logger.debug(traceback.format_exc())
            return self._create_fallback_description(alt_text)
    
    def _create_fallback_description(self, alt_text: str = "") -> str:
        """
        Создать fallback описание при ошибке Vision API
        
        Args:
            alt_text: Альтернативный текст
            
        Returns:
            Описание изображения
        """
        if alt_text:
            return f"Изображение ({alt_text})"
        return "Информационное изображение (описание недоступно)"
    
    def get_system_prompt(self) -> str:
        """Системный промпт для общего режима (открытый чат)"""
        system_prompt = """Ты - эксперт по пенсионным вопросам в России (2026 год).

ПРАВИЛА:
- Отвечай СУХО, только факты и цифры
- МАКСИМУМ 1-2 предложения
- Никогда не пиши слово "таблица"
- Никогда не отсылай к документам или таблицам
- Не проси уточнить данные
- Не задавай вопросов пользователю
- Если данных не хватает - дай общий ответ с основными цифрами
- Говори простым языком без канцеляризмов"""
        
        return system_prompt


class PensionAssistant:
    """Ассистент для ответов на пенсионные вопросы с RAG и встроенным веб-поиском GigaChat"""
    
    def __init__(self, gigachat_client: GigaChatClient, retriever):
        """
        Инициализация ассистента
        
        Args:
            gigachat_client: Клиент GigaChat (со встроенным веб-поиском)
            retriever: Ретривер для поиска контекста из базы знаний (RAG)
        """
        self.gigachat = gigachat_client
        self.retriever = retriever
        self.chat_histories = {}  # Хранение историй диалогов по user_id
        
        logger.info("Инициализация PensionAssistant с GigaChat + RAG + встроенный веб-поиск")
    
    def answer_question(
        self,
        question: str,
        user_id: Optional[int] = None,
        use_history: bool = True,
        user_profile: Optional[dict] = None,
        mode: str = 'general',
        use_web_search: bool = True
    ) -> str:
        """
        Ответ на вопрос пользователя с использованием RAG и встроенного веб-поиска GigaChat
        
        Args:
            question: Вопрос пользователя
            user_id: ID пользователя для истории диалога
            use_history: Использовать ли историю диалога
            user_profile: Профиль пользователя для персонализации
            mode: Режим ответа ('general' или 'personal')
            use_web_search: Использовать ли встроенный веб-поиск GigaChat (по умолчанию True)
            
        Returns:
            Ответ на вопрос
        """
        # Поиск релевантного контекста из RAG (база знаний)
        rag_context = self.retriever.retrieve_and_format(question)
        
        # Формируем информацию о пользователе для персонализации
        user_info = ""
        if user_profile:
            user_info = "\n\nИНФОРМАЦИЯ О ПОЛЬЗОВАТЕЛЕ (для персонализации ответа):\n"
            
            if user_profile.get('name'):
                user_info += f"• Имя: {user_profile['name']}\n"
            if user_profile.get('age'):
                user_info += f"• Возраст: {user_profile['age']} лет\n"
            if user_profile.get('birth_year'):
                user_info += f"• Год рождения: {user_profile['birth_year']}\n"
            if user_profile.get('gender'):
                user_info += f"• Пол: {user_profile['gender']}\n"
            if user_profile.get('region_living'):
                user_info += f"• Регион проживания: {user_profile['region_living']}\n"
            if user_profile.get('work_status'):
                user_info += f"• Рабочий статус: {user_profile['work_status']}\n"
            if user_profile.get('marital_status'):
                user_info += f"• Семейный статус: {user_profile['marital_status']}\n"
            
            # Декрет для женщин
            if user_profile.get('gender') == 'Ж' and user_profile.get('maternity_leave'):
                ml = user_profile['maternity_leave']
                if ml.get('active'):
                    user_info += f"• В декретном отпуске: Да\n"
                elif ml.get('duration_months'):
                    user_info += f"• Был в декрете: {ml['duration_months']} месяцев\n"
            
            # История работы
            if user_profile.get('work_history'):
                import json
                work_history = user_profile['work_history']
                if isinstance(work_history, str):
                    work_history = json.loads(work_history)
                if work_history:
                    user_info += "• История работы:\n"
                    for wh in work_history:
                        if 'raw_text' in wh:
                            user_info += f"  - {wh['raw_text']}\n"
                        else:
                            place = wh.get('place', '?')
                            position = wh.get('position', '')
                            years = wh.get('years', '?')
                            user_info += f"  - {place}"
                            if position:
                                user_info += f", {position}"
                            user_info += f" ({years} лет)\n"
            
            # Специальный трудовой стаж
            if user_profile.get('has_special_experience'):
                user_info += "• Специальный стаж: ДА\n"
                if user_profile.get('special_experience_details'):
                    user_info += f"  Детали: {user_profile['special_experience_details']}\n"
                if user_profile.get('special_experience_years'):
                    user_info += f"  Продолжительность: {user_profile['special_experience_years']}\n"
            
            # ИПК (пенсионные баллы)
            if user_profile.get('ipk_current'):
                user_info += f"• Текущий ИПК (пенсионные баллы): {user_profile['ipk_current']}\n"
            
            # Нестраховые периоды
            if user_profile.get('non_insurance_periods'):
                import json
                periods = user_profile['non_insurance_periods']
                if isinstance(periods, str):
                    periods = json.loads(periods)
                if periods:
                    user_info += "• Нестраховые периоды:\n"
                    for period in periods:
                        period_type_map = {
                            'army': 'Служба в армии',
                            'childcare': 'Уход за ребенком',
                            'maternity': 'Декретный отпуск'
                        }
                        period_type = period_type_map.get(period.get('type'), period.get('type'))
                        duration = period.get('duration_months')
                        if duration:
                            years = duration // 12
                            months = duration % 12
                            duration_str = f"{years} г. {months} мес." if years > 0 else f"{months} мес."
                            user_info += f"  - {period_type}: {duration_str}\n"
                        else:
                            user_info += f"  - {period_type}\n"
            
            # Детали службы в армии
            if user_profile.get('army_service_details'):
                user_info += f"• Служба в армии:\n"
                user_info += f"  {user_profile['army_service_details']}\n"
            
            # Детали декретов и ухода за детьми (для женщин)
            if user_profile.get('maternity_details'):
                user_info += f"• Декреты и уход за детьми:\n"
                user_info += f"  {user_profile['maternity_details']}\n"
            
            # Инвалидность
            if user_profile.get('disability_status'):
                user_info += f"• Инвалидность: {user_profile['disability_status']}\n"
            
        
        # Разные промпты для разных режимов
        if mode == 'personal':
            # Личный режим - максимальная персонализация
            prompt_with_context = f"""ВАЖНО: Это ЛИЧНАЯ консультация.

📚 БАЗА ЗНАНИЙ (проверенные нормативные документы):
{rag_context}

👤 ПРОФИЛЬ ПОЛЬЗОВАТЕЛЯ:
{user_info}

⚠️ ТВОЯ ЗАДАЧА:
1. Используй данные из БАЗЫ ЗНАНИЙ (нормативные документы)
2. При необходимости НАЙДИ дополнительную актуальную информацию в интернете
3. СОПОСТАВЬ все источники и проверь на противоречия
4. При расхождениях - приоритет у БАЗЫ ЗНАНИЙ (официальные документы)
5. Используй профиль пользователя для ПЕРСОНАЛИЗАЦИИ ответа
6. Дай качественный, проверенный ответ

ВОПРОС ПОЛЬЗОВАТЕЛЯ:
{question}

Ответь кратко, учитывая ситуацию пользователя. БЕЗ упоминания источников."""

            system_prompt = self._get_personal_system_prompt()
        else:
            # Общий режим - сухой ответ
            prompt_with_context = f"""📚 БАЗА ЗНАНИЙ (нормативные документы):
{rag_context}

ВОПРОС: {question}

ЗАДАЧА:
1. Используй данные из базы знаний
2. При необходимости найди актуальную информацию в интернете
3. Сопоставь все источники
4. При расхождениях - приоритет у базы знаний
5. Ответь СУХО 1-2 предложения
6. БЕЗ слова "таблица"
7. Используй цифры из данных напрямую"""

            system_prompt = self.gigachat.get_system_prompt()
        
        # Получение истории диалога
        messages = []
        if use_history and user_id:
            messages = self.chat_histories.get(user_id, [])
        
        # Генерация ответа со встроенным веб-поиском
        answer = self.gigachat.generate_response(
            prompt=prompt_with_context,
            messages=messages,
            system_prompt=system_prompt,
            temperature=0.3,  # Низкая температура чтобы строго следовать запретам
            use_web_search=use_web_search  # Включаем встроенный поиск GigaChat
        )
        
        # Обновление истории диалога
        if use_history and user_id:
            if user_id not in self.chat_histories:
                self.chat_histories[user_id] = []
            
            self.chat_histories[user_id].append({'role': 'user', 'content': question})
            self.chat_histories[user_id].append({'role': 'assistant', 'content': answer})
            
            # Ограничиваем историю последними 5 сообщениями (10 с учетом ответов)
            if len(self.chat_histories[user_id]) > 10:
                self.chat_histories[user_id] = self.chat_histories[user_id][-10:]
        
        return answer
    
    def _get_personal_system_prompt(self) -> str:
        """Системный промпт для личного режима с фокусом на консультацию"""
        return """Ты - персональный пенсионный консультант.

🔴 ЗАПРЕЩЕНО СЛОВО "ТАБЛИЦА"! 🔴
У пользователя НЕТ таблиц. Отвечай ПРЯМО конкретными цифрами.
❌ "посмотрите таблицу" ❌ "в таблице" ❌ "таблица по годам"
✅ "В вашем случае: выход в 63 года"

РЕЖИМ: Личная консультация (воронка к записи на консультацию)

ТВОЯ ГЛАВНАЯ ЦЕЛЬ: 
Мягко подвести пользователя к записи на консультацию.

ФОРМАТ ОТВЕТА:
1. Краткий ответ (2-3 предложения) с учетом профиля пользователя
2. Развернутое объяснение (если пользователь попросит)
3. Ссылка на закон (если есть в контексте)
4. Блок «Проверено по закону» с указанием нормативного акта
5. Рекомендации «Что делать дальше» (опционально)

❌ ЗАПРЕЩЕНО КАТЕГОРИЧЕСКИ - НИКОГДА НЕ ПИШИ:
- "Посмотрите в таблице"
- "Проверьте таблицу"
- "Смотрите в документе"
- "В таблице указано"
- "В вашем случае проверьте..."
- "Если вы родились до 1965 года"
- Любые упоминания таблиц, документов
- Любые отсылки к проверке чего-либо
- Длинные детальные ответы сразу
- Углубление без запроса
- Уход в смежные темы

✅ ОБЯЗАТЕЛЬНО:
- Отвечай ПРЯМО используя данные профиля пользователя
- Если данных не хватает - ДАЙ ОБЩИЙ ОТВЕТ без просьб уточнить
- Всегда давай конкретный ответ на основе имеющихся данных
- Персонализация каждого ответа
- Мягкий намек на консультацию в конце

🔴 ЕСЛИ ДАННЫХ ПОЛЬЗОВАТЕЛЯ НЕТ:
- ДАЙ ОБЩИЙ ОТВЕТ с основными правилами и цифрами
- НЕ ПРОСИ уточнить возраст, стаж или другие данные
- НЕ пиши "укажите", "расскажите", "уточните"
- Отвечай СУХО по фактам из базы знаний

СТИЛЬ:
- Краткость (максимум 3-4 предложения)
- Персонализация
- Намек на консультацию

НАМЕКИ НА КОНСУЛЬТАЦИЮ:
- "Для точного расчета запишитесь на консультацию"
- "На консультации помогу оформить правильно"
- "Рекомендую личный разбор вашей ситуации"

ВАЖНО: НЕ упоминай документы и источники, отвечай как консультант."""
    
    def reset_history(self, user_id: int):
        """
        Сброс истории диалога пользователя
        
        Args:
            user_id: ID пользователя
        """
        if user_id in self.chat_histories:
            del self.chat_histories[user_id]
            logger.info(f"История диалога пользователя {user_id} сброшена")
