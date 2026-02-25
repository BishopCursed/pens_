"""Анализатор выписки СФР через GigaChat"""
import json
from datetime import datetime
from typing import Dict, Optional
from loguru import logger
import fitz  # PyMuPDF


class SFRGigaChatAnalyzer:
    """Анализатор выписки СФР используя GigaChat для извлечения данных"""
    
    def __init__(self, pdf_path: str, gigachat_client):
        """
        Инициализация анализатора
        
        Args:
            pdf_path: Путь к PDF файлу выписки
            gigachat_client: Клиент GigaChat для обработки
        """
        self.pdf_path = pdf_path
        self.gigachat = gigachat_client
        self.text = self._extract_text_from_pdf()
    
    def _extract_text_from_pdf(self) -> str:
        """Извлечь текст из PDF файла"""
        try:
            doc = fitz.open(self.pdf_path)
            text = ""
            for page in doc:
                text += page.get_text() + "\n"
            doc.close()
            logger.info(f"Извлечено {len(text)} символов из PDF")
            return text
        except Exception as e:
            logger.error(f"Ошибка при чтении PDF: {e}")
            return ""
    
    def analyze(self) -> Dict:
        """
        Анализирует выписку через GigaChat
        
        Returns:
            dict: Структурированные данные выписки
        """
        if not self.text:
            return {'success': False, 'error': 'Не удалось извлечь текст из PDF'}
        
        logger.info("Отправка выписки в GigaChat для анализа...")
        
        # Промпт для GigaChat
        extraction_prompt = self._create_extraction_prompt()
        
        try:
            # Отправляем в GigaChat
            response_text = self.gigachat.generate_response(
                messages=[
                    {"role": "system", "content": "Ты эксперт по анализу пенсионных выписок СФР. Извлекай данные точно и структурированно."},
                    {"role": "user", "content": extraction_prompt}
                ],
                temperature=0.3,
                max_tokens=4000
            )
            
            # Извлекаем JSON из ответа (может быть обернут в ```json```)
            json_str = self._extract_json_from_response(response_text)
            data = json.loads(json_str)
            
            # Добавляем метаинформацию
            data['success'] = True
            data['upload_date'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            data['raw_text_length'] = len(self.text)
            
            logger.info("✅ Анализ через GigaChat завершен успешно")
            return data
            
        except Exception as e:
            logger.error(f"Ошибка при анализе через GigaChat: {e}")
            return {
                'success': False,
                'error': str(e),
                'upload_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
    
    def _create_extraction_prompt(self) -> str:
        """Создать промпт для извлечения данных"""
        
        prompt = f"""
Проанализируй выписку из СФР (Социальный фонд России) и извлеки ВСЕ данные в структурированном виде.

ТЕКСТ ВЫПИСКИ:
{self.text[:15000]}

ЗАДАЧА:
Извлеки следующие данные и верни их в формате JSON:

{{
    "personal_info": {{
        "surname": "Фамилия",
        "name": "Имя",
        "patronymic": "Отчество",
        "full_name": "Полное ФИО",
        "birth_date": "Дата рождения (ДД месяц ГГГГ)",
        "birth_year": год (число),
        "age": возраст (число),
        "snils": "СНИЛС (XXX-XXX-XXX XX)"
    }},
    "pension_info": {{
        "ipk_total": пенсионные баллы (число с точкой),
        "stazh_years": стаж лет (число),
        "stazh_months": стаж месяцев (число),
        "stazh_days": стаж дней (число),
        "stazh_total": "Х лет Х месяцев Х дней",
        "pension_savings": сумма накоплений (число)
    }},
    "work_history": [
        {{
            "employer": "Название работодателя",
            "start_date": "ДД.ММ.ГГГГ",
            "end_date": "ДД.ММ.ГГГГ",
            "salary": сумма выплат (число или null),
            "contributions": сумма взносов (число или null)
        }}
    ],
    "warnings": [
        "список проблем: периоды без взносов, ошибки, спорные моменты"
    ],
    "summary": "Краткое резюме выписки в 2-3 предложениях"
}}

ВАЖНЫЕ ПРАВИЛА:
1. Извлекай ТОЛЬКО данные, которые есть в выписке
2. Если данных нет - ставь null
3. Числа без кавычек, строки в кавычках
4. Пенсионные баллы (ИПК) - это "Величина индивидуального пенсионного коэффициента"
5. Стаж - это данные в формате "ХХ лет Х мес. Х дн."
6. Проверь наличие периодов с нулевыми взносами (0.00 0.00)
7. work_history - максимум 10 последних записей

ВЕРНИ ТОЛЬКО JSON БЕЗ ДОПОЛНИТЕЛЬНОГО ТЕКСТА!
"""
        
        return prompt
    
    def _extract_json_from_response(self, response: str) -> str:
        """Извлечь JSON из ответа GigaChat (может быть обернут в markdown)"""
        
        # Убираем markdown обертку если есть
        if "```json" in response:
            start = response.find("```json") + 7
            end = response.find("```", start)
            json_str = response[start:end].strip()
        elif "```" in response:
            start = response.find("```") + 3
            end = response.find("```", start)
            json_str = response[start:end].strip()
        else:
            json_str = response.strip()
        
        return json_str
    
    def get_profile_data_for_db(self, analyzed_data: Dict) -> Dict:
        """
        Подготовить данные для сохранения в user_profiles
        
        Args:
            analyzed_data: Результат analyze()
            
        Returns:
            dict: Данные для user_profiles
        """
        if not analyzed_data.get('success'):
            return {}
        
        personal = analyzed_data.get('personal_info', {})
        pension = analyzed_data.get('pension_info', {})
        
        profile_data = {}
        
        # Личные данные
        if personal.get('full_name'):
            # Разбиваем ФИО если нужно
            name_parts = personal['full_name'].split()
            if len(name_parts) >= 2:
                profile_data['name'] = name_parts[1]  # Имя
        
        if personal.get('age'):
            profile_data['age'] = personal['age']
        
        if personal.get('birth_year'):
            profile_data['birth_year'] = personal['birth_year']
        
        # Автоопределение пола (по отчеству)
        if personal.get('patronymic'):
            patronymic = personal['patronymic'].lower()
            if patronymic.endswith('вич') or patronymic.endswith('ьевич'):
                profile_data['gender'] = 'М'
            elif patronymic.endswith('вна') or patronymic.endswith('чна'):
                profile_data['gender'] = 'Ж'
        
        return profile_data
    
    def get_user_data_for_db(self, analyzed_data: Dict) -> Dict:
        """
        Подготовить данные для сохранения в user_data.sfr_analysis
        
        Args:
            analyzed_data: Результат analyze()
            
        Returns:
            dict: Данные для user_data.sfr_analysis
        """
        if not analyzed_data.get('success'):
            return analyzed_data
        
        personal = analyzed_data.get('personal_info', {})
        pension = analyzed_data.get('pension_info', {})
        
        return {
            'upload_date': analyzed_data['upload_date'],
            'full_name': personal.get('full_name'),
            'birth_year': personal.get('birth_year'),
            'age': personal.get('age'),
            'snils': personal.get('snils'),
            'ipk_total': pension.get('ipk_total'),
            'stazh_years': pension.get('stazh_years'),
            'stazh_months': pension.get('stazh_months'),
            'stazh_days': pension.get('stazh_days'),
            'stazh_total': pension.get('stazh_total'),
            'pension_savings': pension.get('pension_savings'),
            'employers_count': len(analyzed_data.get('work_history', [])),
            'has_warnings': len(analyzed_data.get('warnings', [])) > 0,
            'warnings': analyzed_data.get('warnings', []),
            'summary': analyzed_data.get('summary'),
            'work_history': analyzed_data.get('work_history', [])[:10]  # Топ-10
        }
    
    def format_for_user(self, analyzed_data: Dict) -> str:
        """
        Форматировать результат для отправки пользователю
        
        Args:
            analyzed_data: Результат analyze()
            
        Returns:
            str: Форматированный текст для Telegram
        """
        if not analyzed_data.get('success'):
            return f"❌ Ошибка при анализе выписки: {analyzed_data.get('error', 'Неизвестная ошибка')}"
        
        personal = analyzed_data.get('personal_info', {})
        pension = analyzed_data.get('pension_info', {})
        warnings = analyzed_data.get('warnings', [])
        summary = analyzed_data.get('summary', '')
        
        text = f"""
📄 **АНАЛИЗ ВЫПИСКИ СФР**

{summary}

👤 **Личные данные:**
• ФИО: {personal.get('full_name', 'Не указано')}
• Дата рождения: {personal.get('birth_date', 'Не указано')}
• Возраст: {personal.get('age', 'Не указан')} лет
• СНИЛС: {personal.get('snils', 'Не указан')}

📊 **Пенсионные показатели:**
• Пенсионные баллы (ИПК): {pension.get('ipk_total', 'Не указано')}
• Трудовой стаж: {pension.get('stazh_total', 'Не указано')}
"""
        
        if pension.get('pension_savings'):
            text += f"• Пенсионные накопления: {pension['pension_savings']:,.2f} ₽\n"
        
        if warnings:
            text += "\n⚠️ **Важная информация:**\n"
            for warn in warnings[:3]:  # Топ-3 предупреждения
                text += f"• {warn}\n"
        
        text += "\n✅ Данные из выписки автоматически сохранены в вашем профиле!"
        
        return text
