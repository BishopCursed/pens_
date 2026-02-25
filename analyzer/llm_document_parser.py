"""
Модуль для парсинга выписки из СФР (Социальный фонд России)
Извлекает пенсионные данные через GigaChat с RAG
"""
import os
import re
import json
import logging
import traceback
import sys
from dotenv import load_dotenv

# Установка кодировки UTF-8 для Windows
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

load_dotenv()

# Настройка логирования
logger = logging.getLogger(__name__)

# Инициализация GigaChat клиента
gigachat_client = None

GIGACHAT_CREDENTIALS = os.getenv('GIGACHAT_CREDENTIALS')
GIGACHAT_SCOPE = os.getenv('GIGACHAT_SCOPE', 'GIGACHAT_API_PERS')
GIGACHAT_CA_BUNDLE = os.getenv('GIGACHAT_CA_BUNDLE')

if GIGACHAT_CREDENTIALS:
    sys.path.append(os.path.dirname(os.path.dirname(__file__)))
    from llm.gigachat_client import GigaChatClient
    
    try:
        gigachat_client = GigaChatClient(
            credentials=GIGACHAT_CREDENTIALS,
            scope=GIGACHAT_SCOPE,
            ca_bundle=GIGACHAT_CA_BUNDLE
        )
        print(f"✅ LLM Provider: GigaChat")
        if GIGACHAT_CA_BUNDLE:
            print(f"✅ Используются сертификаты: {GIGACHAT_CA_BUNDLE}")
    except Exception as e:
        print(f"❌ Ошибка инициализации GigaChat: {e}")
        raise
else:
    print("❌ GIGACHAT_CREDENTIALS не указаны в .env")
    raise ValueError("GigaChat credentials обязательны для работы")

# Импорт RAG базы знаний
try:
    import rag_knowledge
    RAG_AVAILABLE = True
except ImportError:
    RAG_AVAILABLE = False


def llm_chat(messages, model='GigaChat', max_tokens=2000):
    """
    Функция для вызова GigaChat LLM
    
    Args:
        messages: список сообщений [{"role": "system/user/assistant", "content": "..."}]
        model: модель GigaChat (не используется, оставлен для совместимости)
        max_tokens: максимум токенов в ответе
    
    Returns:
        str: ответ модели
    """
    # Определяем, откуда вызвана функция
    stack = traceback.extract_stack()
    caller = stack[-2] if len(stack) > 1 else None
    caller_name = caller.name if caller else "unknown"
    
    if not gigachat_client:
        logger.error("❌ GigaChat клиент не инициализирован")
        return None
    
    try:
        logger.info(f"🔵 LLM Request: {caller_name} -> GigaChat")
        response = gigachat_client.generate_response(
            messages=messages,
            temperature=0,
            max_tokens=max_tokens
        )
        logger.info(f"✅ LLM Response: {caller_name} <- GigaChat")
        return response
    except Exception as e:
        logger.error(f"❌ GigaChat error in {caller_name}: {e}")
        print(f"❌ GigaChat error: {e}")
        return None


def extract_fio_from_pfr(text, model='GigaChat'):
    """
    Извлечение базовых данных (ФИО, дата рождения, СНИЛС) из выписки СФР
    С использованием RAG для улучшения качества
    
    Args:
        text (str): Текст выписки из PDF
        model (str): Модель (не используется, оставлен для совместимости)
        
    Returns:
        dict: {
            'valid': bool,
            'surname': str,
            'name': str,
            'patronymic': str,
            'birth_date': str,
            'gender': str,
            'snils': str,
            'reason': str
        }
    """
    
    # Получаем примеры из RAG
    examples = ""
    if RAG_AVAILABLE:
        examples = rag_knowledge.get_fio_examples(2)
    
    prompt = f"""Ты - эксперт по анализу документов Социального фонда России (СФР).

Из текста выписки извлеки следующие данные:
1. Фамилия (с заглавной буквы)
2. Имя (с заглавной буквы)
3. Отчество (с заглавной буквы, если есть)
4. Дата рождения (формат DD.MM.YYYY)
5. Пол (мужской/женский - определи по отчеству)
6. СНИЛС (формат XXX-XXX-XXX XX)

ВАЖНО: 
- Фамилия, имя, отчество пиши с заглавной буквы (Иванов, а не ИВАНОВ)
- Дату рождения всегда в формате DD.MM.YYYY
- СНИЛС в формате XXX-XXX-XXX XX
{examples}

Ответь СТРОГО в формате JSON:
{{
    "valid": true,
    "surname": "Фамилия",
    "name": "Имя",
    "patronymic": "Отчество",
    "birth_date": "DD.MM.YYYY",
    "gender": "мужской" или "женский",
    "snils": "XXX-XXX-XXX XX",
    "reason": null
}}

Текст выписки:
{text[:2500]}
"""
    
    try:
        messages = [
            {
                'role': 'system',
                'content': 'Ты точно извлекаешь данные из документов СФР. Отвечай только в формате JSON. Следуй примерам.'
            },
            {
                'role': 'user',
                'content': prompt
            }
        ]
        
        answer = llm_chat(messages, model=model, max_tokens=300)
        
        if not answer:
            return extract_fio_fallback(text)
        
        # Извлекаем JSON из ответа
        json_match = re.search(r'\{.*\}', answer, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            # Нормализуем данные
            result = normalize_fio_result(result)
            return result
        else:
            return extract_fio_fallback(text)
            
    except Exception as e:
        return extract_fio_fallback(text)


def normalize_fio_result(result):
    """Нормализация результата извлечения ФИО"""
    
    # Приводим ФИО к правильному регистру
    for field in ['surname', 'name', 'patronymic']:
        if result.get(field):
            # Убираем лишние пробелы и приводим к Title Case
            value = result[field].strip()
            if value.isupper():
                # ИВАНОВ -> Иванов
                result[field] = value.capitalize()
            elif '-' in value:
                # Двойные фамилии: ИВАНОВ-ПЕТРОВ -> Иванов-Петров
                parts = value.split('-')
                result[field] = '-'.join(p.capitalize() for p in parts)
    
    # Нормализуем СНИЛС
    if result.get('snils'):
        snils = re.sub(r'[\s\-]', '', result['snils'])
        if len(snils) == 11:
            result['snils'] = f"{snils[:3]}-{snils[3:6]}-{snils[6:9]} {snils[9:]}"
    
    # Определяем пол по отчеству если не указан
    if not result.get('gender') and result.get('patronymic'):
        patronymic = result['patronymic'].lower()
        if patronymic.endswith(('ович', 'евич', 'ич')):
            result['gender'] = 'мужской'
        elif patronymic.endswith(('овна', 'евна', 'ична', 'инична')):
            result['gender'] = 'женский'
    
    return result


def extract_fio_fallback(text):
    """Фоллбэк метод извлечения ФИО без LLM"""
    result = {
        'valid': False,
        'surname': None,
        'name': None,
        'patronymic': None,
        'birth_date': None,
        'gender': None,
        'snils': None,
        'reason': 'Не удалось извлечь данные'
    }
    
    # Ищем фамилию, имя, отчество
    fio_pattern = r'фамилия\s+([А-ЯЁа-яё\-]+)\s+имя\s+([А-ЯЁа-яё]+)\s+отчество\s*([А-ЯЁа-яё]*)'
    match = re.search(fio_pattern, text, re.IGNORECASE | re.DOTALL)
    if match:
        result['surname'] = match.group(1).strip().capitalize()
        result['name'] = match.group(2).strip().capitalize()
        patronymic = match.group(3).strip()
        if patronymic:
            result['patronymic'] = patronymic.capitalize()
        result['valid'] = True
    
    # Ищем дату рождения
    birth_patterns = [
        r'дата\s+рождения\s*["""]?(\d{1,2})["""]?\s+(\w+)\s+(\d{4})',
        r'дата\s+рождения[:\s]+(\d{2})\.(\d{2})\.(\d{4})',
        r'(\d{2})\.(\d{2})\.(\d{4})\s*г\.?\s*р\.'
    ]
    
    months = {
        'января': '01', 'февраля': '02', 'марта': '03', 'апреля': '04',
        'мая': '05', 'июня': '06', 'июля': '07', 'августа': '08',
        'сентября': '09', 'октября': '10', 'ноября': '11', 'декабря': '12'
    }
    
    for pattern in birth_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            groups = match.groups()
            if len(groups) == 3:
                day = groups[0].zfill(2)
                month_or_num = groups[1]
                year = groups[2]
                
                # Если месяц словом
                if month_or_num.lower() in months:
                    month = months[month_or_num.lower()]
                else:
                    month = month_or_num.zfill(2)
                
                result['birth_date'] = f"{day}.{month}.{year}"
                break
    
    # Ищем СНИЛС
    snils_pattern = r'(\d{3})[\s\-]?(\d{3})[\s\-]?(\d{3})[\s\-]?(\d{2})'
    match = re.search(snils_pattern, text)
    if match:
        result['snils'] = f"{match.group(1)}-{match.group(2)}-{match.group(3)} {match.group(4)}"
    
    # Определяем пол по отчеству
    if result['patronymic']:
        patronymic_lower = result['patronymic'].lower()
        if patronymic_lower.endswith(('ович', 'евич', 'ич')):
            result['gender'] = 'мужской'
        elif patronymic_lower.endswith(('овна', 'евна', 'ична', 'инична')):
            result['gender'] = 'женский'
    
    return result


def extract_pension_data(text, model='GigaChat'):
    """
    Извлечение детальных пенсионных данных из выписки СФР
    С использованием RAG
    """
    
    # Получаем примеры из RAG
    examples = ""
    if RAG_AVAILABLE:
        examples = rag_knowledge.get_pension_examples(2)
    
    prompt = f"""Ты - эксперт по анализу выписок из СФР (Социальный фонд России).

Из текста выписки извлеки следующие данные:

1. **ИПК** (индивидуальный пенсионный коэффициент) - число с точкой
2. **Страховой стаж** - в формате "X лет Y мес. Z дней"
3. **Досрочный стаж** (если есть)
4. **Название НПФ** - полное название пенсионного фонда
5. **Гарантируемая сумма** - число в рублях
6. **Сумма с доходом** - число в рублях
7. **Взносы работодателя** - число в рублях (0 если нет)
8. **Софинансирование** - число в рублях (0 если нет)
{examples}

Ответь СТРОГО в формате JSON:
{{
    "ipk": 156.861,
    "insurance_experience": "35 лет 7 мес. 24 дня",
    "early_retirement_experience": null,
    "npf_name": "Название фонда",
    "npf_guaranteed": 200887.99,
    "npf_with_income": 479999.25,
    "employer_contributions": 0.0,
    "cofinancing": 0.0
}}

Текст выписки:
{text[:4000]}
"""
    
    try:
        messages = [
            {
                'role': 'system',
                'content': 'Ты точно извлекаешь пенсионные данные из выписок СФР. Отвечай только в формате JSON. Следуй примерам.'
            },
            {
                'role': 'user',
                'content': prompt
            }
        ]
        
        answer = llm_chat(messages, model=model, max_tokens=400)
        
        if not answer:
            return extract_pension_data_fallback(text)
        
        # Извлекаем JSON
        json_match = re.search(r'\{.*\}', answer, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            
            # Извлекаем стаж из раздела о Крайнем Севере
            northern_experience = extract_northern_experience(text)
            if northern_experience:
                result['experience'] = northern_experience
                # Сохраняем старый ключ для совместимости
                if 'insurance_experience' not in result or not result.get('insurance_experience'):
                    result['insurance_experience'] = northern_experience
            
            return normalize_pension_result(result)
        else:
            result = extract_pension_data_fallback(text)
            # Пробуем извлечь стаж из Крайнего Севера
            northern_experience = extract_northern_experience(text)
            if northern_experience:
                result['experience'] = northern_experience
                result['insurance_experience'] = northern_experience
            return result
            
    except Exception as e:
        result = extract_pension_data_fallback(text)
        # Пробуем извлечь стаж из Крайнего Севера
        northern_experience = extract_northern_experience(text)
        if northern_experience:
            result['experience'] = northern_experience
            result['insurance_experience'] = northern_experience
        return result


def normalize_pension_result(result):
    """Нормализация пенсионных данных"""
    
    # Убеждаемся что числовые поля - числа
    numeric_fields = ['ipk', 'npf_guaranteed', 'npf_with_income', 
                      'employer_contributions', 'cofinancing']
    
    for field in numeric_fields:
        if field in result and result[field] is not None:
            try:
                # Обрабатываем строки с запятой
                if isinstance(result[field], str):
                    result[field] = float(result[field].replace(',', '.').replace(' ', ''))
                else:
                    result[field] = float(result[field])
            except (ValueError, TypeError):
                result[field] = 0.0
        else:
            result[field] = 0.0
    
    return result


def extract_pension_data_fallback(text):
    """Фоллбэк метод извлечения пенсионных данных"""
    result = {
        'ipk': 0.0,
        'insurance_experience': None,
        'early_retirement_experience': None,
        'npf_name': None,
        'npf_guaranteed': 0.0,
        'npf_with_income': 0.0,
        'employer_contributions': 0.0,
        'cofinancing': 0.0
    }
    
    # Ищем ИПК
    ipk_patterns = [
        r'(?:ИПК|индивидуальный\s+пенсионный\s+коэффициент)[:\s=]+(\d+[.,]\d+)',
        r'(\d+[.,]\d+)\s*балл',
        r'коэффициент[:\s]+(\d+[.,]\d+)'
    ]
    
    for pattern in ipk_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            ipk_str = match.group(1).replace(',', '.')
            result['ipk'] = float(ipk_str)
            break
    
    # Ищем страховой стаж
    experience_patterns = [
        r'страхов\w*\s+стаж[:\s]+(\d+\s+лет?\s+\d+\s+мес\.?\s+\d+\s+д[нейя\.]*)',
        r'продолжительность\s+страхового\s+стажа[:\s]+(\d+\s+лет?\s+\d+\s+мес\.?\s+\d+\s+д[нейя\.]*)'
    ]
    
    for pattern in experience_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            result['insurance_experience'] = match.group(1)
            break
    
    # Ищем НПФ
    npf_patterns = [
        r'страховщик[:\s]+([^,\n]+(?:НПФ|фонд)[^,\n]*)',
        r'(?:НПФ|пенсионный\s+фонд)[:\s«"]+([^»"\n]+)',
        r'АО\s*[«"]([^»"]+)[»"]'
    ]
    
    for pattern in npf_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            result['npf_name'] = match.group(1).strip()
            break
    
    # Ищем суммы накоплений
    guaranteed_pattern = r'гарантир\w*\s+сумм\w*[:\s]+(\d[\d\s]*[.,]\d+)'
    match = re.search(guaranteed_pattern, text, re.IGNORECASE)
    if match:
        sum_str = match.group(1).replace(' ', '').replace(',', '.')
        result['npf_guaranteed'] = float(sum_str)
    
    with_income_pattern = r'(?:с\s+учетом|с\s+учётом)\s+(?:инвестиционного\s+)?дохода[:\s]+(\d[\d\s]*[.,]\d+)'
    match = re.search(with_income_pattern, text, re.IGNORECASE)
    if match:
        sum_str = match.group(1).replace(' ', '').replace(',', '.')
        result['npf_with_income'] = float(sum_str)
    
    return result


def extract_northern_experience(text):
    """
    Извлечение стажа из раздела "Сведения о проживании в районах Крайнего Севера"
    
    Формат в тексте:
    Сведения о проживании в районах Крайнего Севера...
    "01" октября 2025
    30
    9
    14
    
    Где: 30 = годы, 9 = месяцы, 14 = дни
    
    Returns:
        str: "30 лет 9 мес. 14 дн." или None
    """
    
    # Ищем раздел о Крайнем Севере
    northern_patterns = [
        r'Сведения о проживании в районах Крайнего Севера[^"]*"[^"]*"[^"]*\n\s*(\d+)\s*\n\s*(\d+)\s*\n\s*(\d+)',
        r'Крайнего Севера[^"]*"[^"]*"[^"]*\n\s*(\d+)\s*\n\s*(\d+)\s*\n\s*(\d+)',
        r'проживании в районах[^"]*"[^"]*"[^"]*\n\s*(\d+)\s*\n\s*(\d+)\s*\n\s*(\d+)',
    ]
    
    for pattern in northern_patterns:
        match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if match:
            years = int(match.group(1))
            months = int(match.group(2))
            days = int(match.group(3))
            
            # Форматируем в стандартный вид
            result = f"{years} лет {months} мес. {days} дн."
            return result
    
    # Альтернативный поиск - ищем три числа подряд после упоминания Крайнего Севера
    northern_section = re.search(
        r'Крайнего Севера[^"]*"[^"]*"[^"]*\s*\n\s*(\d+)\s*\n\s*(\d+)\s*\n\s*(\d+)',
        text,
        re.IGNORECASE | re.MULTILINE | re.DOTALL
    )
    
    if northern_section:
        years = int(northern_section.group(1))
        months = int(northern_section.group(2))
        days = int(northern_section.group(3))
        return f"{years} лет {months} мес. {days} дн."
    
    return None


def extract_work_periods(text, model='GigaChat'):
    """
    Извлечение периодов работы из таблицы "Сведения о величине ИПК" в выписке СФР
    С использованием RAG
    """
    
    # Ищем таблицу с периодами работы
    table_markers = [
        'Сведения о величине ИПК',
        'Сведения о периодах',
        'Период работы',
        'Наименование страхователя',
        'до 2015 года'
    ]
    
    table_start = -1
    for marker in table_markers:
        pos = text.find(marker)
        if pos != -1:
            table_start = pos
            break
    
    if table_start == -1:
        return {"before_2015": None, "periods": []}
    
    # Берем текст таблицы (увеличенный размер для больших таблиц)
    table_text = text[table_start:table_start + 15000]
    
    # Получаем примеры из RAG
    examples = ""
    if RAG_AVAILABLE:
        examples = rag_knowledge.get_work_periods_examples(1)
    
    prompt = f"""Ты эксперт по извлечению данных из таблицы "Сведения о величине ИПК" выписки СФР.

СТРУКТУРА ТАБЛИЦЫ:
- Период (даты в формате DD.MM.YYYY - DD.MM.YYYY)
- Сумма выплат (зарплата в рублях)
- Сумма страховых взносов (в рублях)
- Величина ИПК (число с точкой, например 7.390)
- Продолжительность (например "1 г. 0 мес. 0 дн.")
- Работодатель (название организации)

ОСОБЕННОСТИ:
1. Строка "до 2015 года" содержит ИТОГО ИПК и стаж за весь период до 2015
2. Названия работодателей могут быть разбиты на несколько строк
3. Если ИПК не указан для периода - ставь null
4. Сокращай длинные названия: ЦЕНТРАЛЬНЫЙ БАНК РОССИЙСКОЙ ФЕДЕРАЦИИ → ЦЕНТРАЛЬНЫЙ БАНК РФ
{examples}

Ответь СТРОГО в формате JSON:
{{
    "before_2015": {{
        "ipk": 118.459,
        "experience": "21 г. 1 мес. 12 дн."
    }},
    "periods": [
        {{
            "period": "01.01.2015 - 31.12.2015",
            "quarter": "I квартал",
            "payments": 3928753.34,
            "contributions": 113760.00,
            "ipk": 7.390,
            "duration": "0 лет 11 мес. 27 дн.",
            "employer": "АО НПФ ДОВЕРИЕ"
        }}
    ]
}}

Текст таблицы:
{table_text[:6000]}
"""
    
    try:
        messages = [
            {
                'role': 'system',
                'content': 'Ты точно извлекаешь данные из таблиц СФР. Отвечай только в формате JSON. Сокращай длинные названия организаций.'
            },
            {
                'role': 'user',
                'content': prompt
            }
        ]
        
        answer = llm_chat(messages, model=model, max_tokens=4000)
        
        if not answer:
            return {"before_2015": None, "periods": []}
        
        # Извлекаем JSON объект
        json_match = re.search(r'\{.*\}', answer, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            
            # Нормализуем названия работодателей
            if RAG_AVAILABLE and 'periods' in result:
                for period in result['periods']:
                    if period.get('employer'):
                        period['employer'] = rag_knowledge.normalize_employer_name(period['employer'])
            
            return result
        else:
            return {"before_2015": None, "periods": []}
            
    except Exception as e:
        return {"before_2015": None, "periods": []}


def extract_before_2015_data(text, model='GigaChat'):
    """
    Извлечение данных раздела 2 - Сведения до 2015 года
    Включает: 2.1-2.5 (заработок, стаж, периоды работы до 2002 и 2002-2014)
    """
    
    # Ищем раздел 2
    section_markers = [
        'Сведения, на основании которых рассчитана величина ИПК за периоды до 2015',
        'среднемесячный заработок за 2000-2001',
        '2.1 среднемесячный заработок',
        'общий стаж до 2002 года'
    ]
    
    section_start = -1
    for marker in section_markers:
        pos = text.find(marker)
        if pos != -1:
            section_start = max(0, pos - 100)  # Немного раньше для контекста
            break
    
    if section_start == -1:
        return None
    
    # Берем текст раздела (до следующего крупного раздела или конца)
    section_text = text[section_start:section_start + 12000]
    
    # Получаем примеры из RAG
    examples = ""
    if RAG_AVAILABLE:
        examples = rag_knowledge.get_before_2015_examples(1)
    
    prompt = f"""Ты эксперт по извлечению данных из раздела 2 выписки СФР "Сведения до 2015 года".

СТРУКТУРА РАЗДЕЛА 2:
- 2.1: Среднемесячный заработок за 2000-2001 годы (число руб. коп.)
- 2.2: Общий стаж до 2002 года (лет месяцев дней)
- 2.3: Таблица заработков (Работодатель, Год, Сумма)
- 2.4: Таблица периодов работы до 2002 (Работодатель, Период, Продолжительность)
- 2.5: Расчетный пенсионный капитал 2002-2014 (число руб. коп.)
- 2.5 таблица: Периоды 2002-2014 (Работодатель, Период, Взносы, Продолжительность)

ВАЖНО:
- Названия работодателей сокращай: АКЦИОНЕРНОЕ ОБЩЕСТВО "МОСКОВСКАЯ АКЦИОНЕРНАЯ СТРАХОВАЯ КОМПАНИЯ" → АО МАКС
- Числа с "руб. коп." преобразуй в одно число: 14 678 руб. 53 коп. → 14678.53
- Периоды в формате DD.MM.YYYY - DD.MM.YYYY
{examples}

Ответь СТРОГО в формате JSON:
{{
    "section_2_before_2015": {{
        "average_salary_2000_2001": 14678.53,
        "experience_before_2002": "8 лет 5 мес. 13 дн.",
        "pension_capital_2002_2014": 1420415.78,
        "earnings_2000_2001": [
            {{"employer": "АО МАКС", "year": 2000, "amount": 177992.12}}
        ],
        "periods_before_2002": [
            {{"employer": "МГУ им. Ломоносова (УЧЕБА)", "period": "01.09.1988 - 16.06.1993", "duration": "0 лет 0 мес. 0 дн."}}
        ],
        "periods_2002_2014": [
            {{"employer": "АО МАКС", "period": "01.01.2002 - 11.07.2003", "contributions": 35411.84, "duration": "1 г. 6 мес. 11 дн."}}
        ]
    }}
}}

Текст раздела 2:
{section_text[:5000]}
"""
    
    try:
        messages = [
            {
                'role': 'system',
                'content': 'Ты точно извлекаешь данные из раздела 2 выписки СФР. Отвечай только в формате JSON. Сокращай длинные названия организаций.'
            },
            {
                'role': 'user',
                'content': prompt
            }
        ]
        
        answer = llm_chat(messages, model=model, max_tokens=3000)
        
        if not answer:
            return None
        
        # Извлекаем JSON
        json_match = re.search(r'\{.*\}', answer, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            
            # Нормализуем названия работодателей
            if RAG_AVAILABLE and 'section_2_before_2015' in result:
                section = result['section_2_before_2015']
                
                # Нормализуем в earnings_2000_2001
                if section.get('earnings_2000_2001'):
                    for item in section['earnings_2000_2001']:
                        if item.get('employer'):
                            item['employer'] = rag_knowledge.normalize_employer_name(item['employer'])
                
                # Нормализуем в periods_before_2002
                if section.get('periods_before_2002'):
                    for item in section['periods_before_2002']:
                        if item.get('employer'):
                            item['employer'] = rag_knowledge.normalize_employer_name(item['employer'])
                
                # Нормализуем в periods_2002_2014
                if section.get('periods_2002_2014'):
                    for item in section['periods_2002_2014']:
                        if item.get('employer'):
                            item['employer'] = rag_knowledge.normalize_employer_name(item['employer'])
            
            return result
        else:
            return None
            
    except Exception as e:
        return None


def extract_npf_data(text, model='GigaChat'):
    """
    Извлечение данных раздела 3 - Накопительная пенсия в НПФ
    """
    
    # Ищем раздел о НПФ
    section_markers = [
        'Страховщиком с',
        'негосударственного пенсионного фонда',
        'средств пенсионных накоплений',
        'гарантируемая Агентством по страхованию вкладов'
    ]
    
    section_start = -1
    for marker in section_markers:
        pos = text.find(marker)
        if pos != -1:
            section_start = max(0, pos - 50)
            break
    
    if section_start == -1:
        return None
    
    # Берем текст раздела
    section_text = text[section_start:section_start + 8000]
    
    # Получаем примеры из RAG
    examples = ""
    if RAG_AVAILABLE:
        examples = rag_knowledge.get_npf_examples(1)
    
    prompt = f"""Ты эксперт по извлечению данных о накопительной пенсии из выписки СФР.

СТРУКТУРА РАЗДЕЛА 3 (Накопительная пенсия в НПФ):
- Дата, с которой НПФ является страховщиком (формат DD.MM.YYYY)
- Название НПФ
- Сумма гарантированных средств (руб. коп. → число)
- Страховые взносы на накопительную пенсию
- Материнский капитал
- Дополнительные взносы и софинансирование
- Суммы с учетом инвестирования
- Гарантийное восполнение/возмещение
- Удержание при передаче

ВАЖНО: Все суммы "X руб. Y коп." преобразуй в число: 334 807 руб. 88 коп. → 334807.88
{examples}

Ответь СТРОГО в формате JSON:
{{
    "section_3_npf": {{
        "insurer_since": "25.04.2016",
        "npf_name": "АО НПФ ДОСТОЙНОЕ БУДУЩЕЕ",
        "guaranteed_amount": 334807.88,
        "insurance_contributions": 334807.88,
        "maternity_capital": 0.00,
        "additional_contributions": 0.00,
        "amount_with_investment": 574243.58,
        "insurance_with_investment": 574243.58,
        "maternity_with_investment": 0.00,
        "additional_with_investment": 0.00,
        "guarantee_replenishment": 0.00,
        "guarantee_compensation": 0.00,
        "withheld_on_transfer": 0.00,
        "non_transferable_income": 0.00
    }}
}}

Текст раздела:
{section_text[:4000]}
"""
    
    try:
        messages = [
            {
                'role': 'system',
                'content': 'Ты точно извлекаешь данные о накопительной пенсии из выписки СФР. Отвечай только в формате JSON.'
            },
            {
                'role': 'user',
                'content': prompt
            }
        ]
        
        answer = llm_chat(messages, model=model, max_tokens=1500)
        
        if not answer:
            return None
        
        # Извлекаем JSON
        json_match = re.search(r'\{.*\}', answer, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            return result
        else:
            return None
            
    except Exception as e:
        return None


def parse_full_pfr_document(text, model='GigaChat'):
    """
    Полный парсинг выписки из СФР с RAG
    
    Args:
        text (str): Текст выписки
        model (str): Модель (не используется, оставлен для совместимости)
        
    Returns:
        dict: Все извлеченные данные
    """
    logger.info("Начало полного парсинга документа")
    
    # 1. Извлекаем ФИО
    logger.info("📝 Шаг 1/5: Извлечение ФИО")
    fio_data = extract_fio_from_pfr(text, model)
    
    if not fio_data.get('valid'):
        logger.warning(f" Не удалось извлечь ФИО: {fio_data.get('reason')}")
        return {
            'success': False,
            'reason': fio_data.get('reason', 'Не удалось извлечь ФИО'),
            'data': None
        }
    
    # 2. Извлекаем пенсионные данные
    logger.info("📝 Шаг 2/5: Извлечение пенсионных данных")
    pension_data = extract_pension_data(text, model)
    
    # 3. Извлекаем периоды работы (новый формат с before_2015) - с 2015 года
    logger.info("📝 Шаг 3/5: Извлечение периодов работы с 2015")
    work_periods_data = extract_work_periods(text, model)
    
    # 4. Извлекаем раздел 2 - данные до 2015 года (2.1-2.5)
    logger.info("📝 Шаг 4/5: Извлечение данных до 2015")
    before_2015_data = extract_before_2015_data(text, model)
    
    # 5. Извлекаем раздел 3 - накопительная пенсия в НПФ
    logger.info("📝 Шаг 5/5: Извлечение данных НПФ")
    npf_data = extract_npf_data(text, model)
    
    logger.info(" Полный парсинг документа завершен")
    
    # Добавляем ИПК до 2015 в pension_data если есть
    if work_periods_data.get('before_2015'):
        before_2015 = work_periods_data['before_2015']
        if before_2015.get('ipk') and not pension_data.get('ipk_before_2015'):
            pension_data['ipk_before_2015'] = before_2015['ipk']
        if before_2015.get('experience') and not pension_data.get('experience_before_2015'):
            pension_data['experience_before_2015'] = before_2015['experience']
    
    # Извлекаем только периоды для совместимости
    work_periods = work_periods_data.get('periods', [])
    
    return {
        'success': True,
        'data': {
            'personal': fio_data,
            'pension': pension_data,
            'work_periods': work_periods,
            'work_periods_full': work_periods_data,  # Полные данные включая before_2015
            'section_2_before_2015': before_2015_data,  # Раздел 2: заработок, стаж, периоды до 2015
            'section_3_npf': npf_data  # Раздел 3: накопительная пенсия в НПФ
        }
    }


if __name__ == '__main__':
    print("=" * 60)
    print("LLM DOCUMENT PARSER С RAG")
    print("=" * 60)
    
    print(f"\n RAG доступен: {RAG_AVAILABLE}")
    
    if RAG_AVAILABLE:
        print("\n📚 Примеры ФИО:")
        print(rag_knowledge.get_fio_examples(1))
