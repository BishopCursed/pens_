"""
Умный анализ истории сообщений для извлечения данных профиля
"""
from loguru import logger
from typing import Dict, List, Optional
import json
import re


class SmartProfileAnalyzer:
    """Анализирует историю сообщений и извлекает данные профиля"""
    
    # Список всех полей профиля для минимального сбора
    MINIMAL_REQUIRED_FIELDS = [
        'name',                      # Имя
        'age',                       # Возраст
        'gender',                    # Пол
        'region_living',             # Регион
        'work_status',               # Работает ли
        'insurance_experience_years', # Стаж (лет)
        'ipk_current',               # ИПК (опционально)
        'phone_number'               # Телефон
    ]
    
    # Все параметры из базы данных для полного сбора
    ALL_PROFILE_FIELDS = [
        # Базовые
        'name', 'age', 'birth_year', 'gender', 'region_living',
        
        # Работа и стаж
        'work_status', 'insurance_experience_years', 'total_work_months',
        'current_position', 'current_employer', 'work_started_age',
        'contract_type', 'self_employed',
        
        # Тип пенсии
        'pension_type', 'retirement_age_expected', 'early_retirement_reason',
        
        # Финансы и ИПК
        'ipk_current', 'ipk_accumulated', 'ipk_per_year_avg',
        'salary_current', 'salary_avg_for_calculation',
        
        # Вредные условия
        'harmful_conditions_list1', 'harmful_conditions_list2', 
        'harmful_years', 'north_experience', 'north_years', 'far_north_years',
        
        # Нестраховые периоды
        'army_service_details', 'maternity_details',
        'number_of_children', 'childcare_total_months',
        'disabled_care_periods', 'unemployed_periods',
        
        # Особые категории
        'working_pensioner', 'medical_worker', 'teacher',
        
        # Инвалидность
        'disability_status',
        
        # Документы
        'sfr_statement_uploaded', 'calculation_errors_found',
        
        # Контакт
        'phone_number'
    ]
    
    def __init__(self, gigachat_client):
        self.gigachat = gigachat_client
        
    async def analyze_messages_for_profile(
        self, 
        messages: List[dict]
    ) -> Dict[str, any]:
        """
        Анализирует сообщения пользователя и извлекает данные профиля
        
        Args:
            messages: Список сообщений пользователя
                [{'content': 'текст', 'timestamp': '...'}, ...]
        
        Returns:
            dict: Извлеченные данные профиля
                {
                    'name': 'Егор',
                    'age': 28,
                    'gender': 'М',
                    'region_living': 'Москва',
                    ...
                }
        """
        if not messages:
            return {}
        
        # Объединяем все сообщения в один текст
        all_messages_text = "\n".join([
            f"- {msg['content']}" 
            for msg in messages
        ])
        
        # Промпт для GigaChat
        prompt = self._build_extraction_prompt(all_messages_text)
        
        try:
            # Запрашиваем анализ у GigaChat
            response = self.gigachat.generate_response(
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,  # Низкая температура для точности
                max_tokens=2000  # Увеличено для всех параметров
            )
            
            # Парсим JSON из ответа
            extracted_data = self._parse_extracted_data(response)
            
            logger.info(f"Извлечено полей из истории: {len(extracted_data)}")
            return extracted_data
            
        except Exception as e:
            logger.error(f"Ошибка анализа сообщений: {e}")
            return {}
    
    def _build_extraction_prompt(self, messages_text: str) -> str:
        """Создает расширенный промпт для извлечения ВСЕХ параметров"""
        prompt = f"""Проанализируй сообщения пользователя о его пенсионной ситуации.
Извлеки ВСЕ упомянутые параметры для расчета пенсии.

СООБЩЕНИЯ ПОЛЬЗОВАТЕЛЯ:
{messages_text}

ЗАДАЧА: Извлечь максимум данных по категориям:

**1. БАЗОВЫЕ ДАННЫЕ:**
- Имя, возраст/год рождения, пол, регион проживания

**2. РАБОТА И СТАЖ:**
- Страховой стаж (лет), общий стаж (месяцев)
- Текущая работа: должность, работодатель, тип занятости (наемный/ИП/самозанятый)
- С какого возраста работает

**3. ТИП ПЕНСИИ:**
- Какую пенсию хочет/ожидает (страховая/досрочная/социальная)
- В каком возрасте планирует выйти
- Причина досрочного выхода (если есть)

**4. ФИНАНСЫ И ИПК:**
- Текущий ИПК (пенсионные баллы)
- Накопленный ИПК за все годы
- Средний ИПК в год
- Зарплата (текущая, средняя)

**5. ВРЕДНЫЕ УСЛОВИЯ И ЛЬГОТЫ:**
- Работа во вредных условиях (Список 1 особо вредные / Список 2 вредные)
- Сколько лет во вредных условиях
- Работа на Крайнем Севере / приравненных местностях
- Сколько лет на Севере

**6. НЕСТРАХОВЫЕ ПЕРИОДЫ:**
- Служба в армии (где, когда, сколько)
- Декреты и уход за детьми (количество детей, периоды ухода)
- Уход за инвалидами / пожилыми 80+
- Периоды безработицы

**7. ОСОБЫЕ КАТЕГОРИИ:**
- Работающий пенсионер (да/нет)
- Медицинский работник
- Педагогический работник

**8. ИНВАЛИДНОСТЬ:**
- Группа инвалидности (1, 2, 3)

**9. ДОКУМЕНТЫ:**
- Загружал ли выписку СФР
- Есть ли ошибки в расчете СФР

**10. КОНТАКТ:**
- Номер телефона

ВАЖНО:
- Если параметр НЕ упоминался явно - оставь null
- Не придумывай данные
- Извлекай только то, что пользователь ПРЯМО сказал или однозначно подразумевается
- Для числовых значений используй приблизительные оценки если точные не указаны

Верни ТОЛЬКО JSON без комментариев:
{{
  "name": "строка или null",
  "age": число или null,
  "birth_year": число или null,
  "gender": "М"/"Ж" или null,
  "region_living": "строка" или null,
  
  "work_status": "работает"/"не работает"/"пенсионер" или null,
  "insurance_experience_years": число или null,
  "total_work_months": число или null,
  "current_position": "строка" или null,
  "current_employer": "строка" или null,
  "work_started_age": число или null,
  "contract_type": "наемный"/"ИП"/"самозанятый" или null,
  "self_employed": true/false или null,
  
  "pension_type": "страховая"/"досрочная"/"социальная" или null,
  "retirement_age_expected": число или null,
  "early_retirement_reason": "строка" или null,
  
  "ipk_current": число или null,
  "ipk_accumulated": число или null,
  "ipk_per_year_avg": число или null,
  "salary_current": число или null,
  "salary_avg_for_calculation": число или null,
  
  "harmful_conditions_list1": true/false или null,
  "harmful_conditions_list2": true/false или null,
  "harmful_years": число или null,
  "north_experience": true/false или null,
  "north_years": число или null,
  "far_north_years": число или null,
  
  "army_service_details": "строка с деталями" или null,
  "maternity_details": "строка с деталями" или null,
  "number_of_children": число или null,
  "childcare_total_months": число или null,
  
  "working_pensioner": true/false или null,
  "medical_worker": true/false или null,
  "teacher": true/false или null,
  
  "disability_status": "группа 1"/"группа 2"/"группа 3" или null,
  
  "sfr_statement_uploaded": true/false или null,
  "calculation_errors_found": true/false или null,
  
  "phone_number": "строка" или null
}}"""
        return prompt
    
    def _parse_extracted_data(self, response: str) -> dict:
        """Парсит JSON из ответа GigaChat"""
        try:
            # Ищем JSON в ответе
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
                
                # Фильтруем null значения
                filtered_data = {
                    k: v for k, v in data.items() 
                    if v is not None and k != 'special_notes'
                }
                
                return filtered_data
            
            return {}
            
        except Exception as e:
            logger.error(f"Ошибка парсинга извлеченных данных: {e}")
            return {}
    
    def get_missing_fields(
        self, 
        extracted_data: dict, 
        required_fields: List[str] = None
    ) -> List[str]:
        """
        Определяет недостающие поля профиля
        
        Args:
            extracted_data: Извлеченные из сообщений данные
            required_fields: Список обязательных полей (по умолчанию MINIMAL_REQUIRED_FIELDS)
        
        Returns:
            list: Список недостающих полей
        """
        if required_fields is None:
            required_fields = self.MINIMAL_REQUIRED_FIELDS
        
        missing = [
            field for field in required_fields 
            if field not in extracted_data or not extracted_data[field]
        ]
        
        return missing
