"""Анализатор выписки СФР (PDF)"""
import re
from datetime import datetime
from typing import Dict, Optional, List
from loguru import logger
import fitz  # PyMuPDF


class SFRAnalyzer:
    """Анализатор выписки из СФР"""
    
    def __init__(self, pdf_path: str):
        """
        Инициализация анализатора
        
        Args:
            pdf_path: Путь к PDF файлу выписки
        """
        self.pdf_path = pdf_path
        self.text = self._extract_text_from_pdf()
    
    def _extract_text_from_pdf(self) -> str:
        """Извлечь текст из PDF файла"""
        try:
            doc = fitz.open(self.pdf_path)
            text = ""
            for page in doc:
                text += page.get_text() + "\n"
            doc.close()
            return text
        except Exception as e:
            logger.error(f"Ошибка при чтении PDF: {e}")
            return ""
    
    def analyze(self) -> Dict:
        """
        Анализирует выписку и извлекает ключевые данные
        
        Returns:
            dict: Структурированные данные выписки
        """
        result = {
            'success': True,
            'upload_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'personal_info': self._extract_personal_info(),
            'pension_info': self._extract_pension_info(),
            'work_history': self._extract_work_history(),
            'recommendations': self._generate_recommendations(),
            'warnings': self._check_for_issues()
        }
        
        return result
    
    def _extract_personal_info(self) -> Dict:
        """Извлечь личную информацию"""
        info = {}
        
        # ФИО
        fio_match = re.search(r'фамилия\s+([А-ЯЁ]+)\s+имя\s+([А-ЯЁ]+)\s+отчество.*?\s+([А-ЯЁ]+)', self.text, re.IGNORECASE)
        if fio_match:
            info['surname'] = fio_match.group(1)
            info['name'] = fio_match.group(2)
            info['patronymic'] = fio_match.group(3)
            info['full_name'] = f"{fio_match.group(1)} {fio_match.group(2)} {fio_match.group(3)}"
        
        # Дата рождения
        birth_match = re.search(r'дата рождения\s+"(\d+)"\s+(\w+)\s+(\d+)', self.text, re.IGNORECASE)
        if birth_match:
            day = birth_match.group(1)
            month_name = birth_match.group(2)
            year = birth_match.group(3)
            info['birth_date'] = f"{day} {month_name} {year}"
            info['birth_year'] = int(year)
            
            # Вычисляем возраст
            current_year = datetime.now().year
            info['age'] = current_year - int(year)
        
        # СНИЛС
        snils_match = re.search(r'страховой номер.*?(\d{3}-\d{3}-\d{3}\s+\d{2})', self.text, re.IGNORECASE | re.DOTALL)
        if snils_match:
            info['snils'] = snils_match.group(1)
        
        return info
    
    def _extract_pension_info(self) -> Dict:
        """Извлечь пенсионную информацию"""
        info = {}
        
        # ИПК (пенсионные баллы)
        ipk_match = re.search(r'индивидуального пенсионного коэффициента.*?(\d+\.\d+)', self.text, re.IGNORECASE | re.DOTALL)
        if ipk_match:
            info['ipk_total'] = float(ipk_match.group(1))
        
        # Стаж
        stazh_match = re.search(r'(\d+)\s+(\d+)\s+(\d+)\s+\(районный коэффициент\)', self.text, re.IGNORECASE)
        if stazh_match:
            years = int(stazh_match.group(1))
            months = int(stazh_match.group(2))
            days = int(stazh_match.group(3))
            info['stazh_years'] = years
            info['stazh_months'] = months
            info['stazh_days'] = days
            info['stazh_total'] = f"{years} лет {months} месяцев {days} дней"
        
        # Пенсионные накопления
        nakopleniya_match = re.search(r'сумма средств пенсионных накоплений.*?(\d+\s+\d+)\s+руб', self.text, re.IGNORECASE | re.DOTALL)
        if nakopleniya_match:
            amount_str = nakopleniya_match.group(1).replace(' ', '')
            info['pension_savings'] = float(amount_str)
        
        return info
    
    def _extract_work_history(self) -> List[Dict]:
        """Извлечь историю работодателей"""
        employers = []
        
        # Ищем упоминания работодателей с периодами
        # Паттерн для периодов работы
        period_pattern = r'(\d{2}\.\d{2}\.\d{4})\s*-\s*(\d{2}\.\d{2}\.\d{4}).*?([А-ЯЁ\s"]+(?:ОБЩЕСТВО|БАНК|ФОНД|ЦЕНТР|ДЕПАРТАМЕНТ)[А-ЯЁ\s"]*)'
        
        matches = re.finditer(period_pattern, self.text, re.IGNORECASE)
        
        for match in matches:
            employer = {
                'start_date': match.group(1),
                'end_date': match.group(2),
                'name': match.group(3).strip()
            }
            employers.append(employer)
        
        # Уникализируем по имени работодателя
        seen = set()
        unique_employers = []
        for emp in employers:
            if emp['name'] not in seen:
                seen.add(emp['name'])
                unique_employers.append(emp)
        
        return unique_employers[:10]  # Топ-10 последних
    
    def _generate_recommendations(self) -> List[str]:
        """Генерировать рекомендации на основе анализа"""
        recommendations = []
        
        pension_info = self._extract_pension_info()
        personal_info = self._extract_personal_info()
        
        # Проверка ИПК
        ipk = pension_info.get('ipk_total', 0)
        if ipk < 30:
            recommendations.append(
                f"⚠️ У вас {ipk} пенсионных баллов. Для назначения пенсии нужно минимум 30 баллов. "
                f"Не хватает {30 - ipk:.1f} баллов."
            )
        elif ipk >= 30 and ipk < 50:
            recommendations.append(
                f"✅ У вас {ipk} баллов — достаточно для пенсии. "
                f"Чем больше баллов, тем выше пенсия!"
            )
        else:
            recommendations.append(
                f"🎉 Отлично! У вас {ipk} баллов — это хороший показатель!"
            )
        
        # Проверка стажа
        stazh_years = pension_info.get('stazh_years', 0)
        if stazh_years < 15:
            recommendations.append(
                f"⚠️ Ваш стаж {stazh_years} лет. Для пенсии нужно минимум 15 лет. "
                f"Осталось {15 - stazh_years} лет."
            )
        else:
            recommendations.append(
                f"✅ Ваш стаж {stazh_years} лет — достаточно для пенсии!"
            )
        
        # Проверка возраста
        if 'age' in personal_info:
            age = personal_info['age']
            if age >= 60:  # Предположим женщина
                recommendations.append(
                    "✅ Вы достигли пенсионного возраста и можете подать заявление на пенсию!"
                )
            else:
                years_left = 60 - age
                recommendations.append(
                    f"📅 До пенсионного возраста осталось примерно {years_left} лет."
                )
        
        return recommendations
    
    def _check_for_issues(self) -> List[str]:
        """Проверить наличие проблем в выписке"""
        warnings = []
        
        # Проверка на нулевые периоды (когда взносы не платились)
        zero_periods = re.findall(r'(\d{2}\.\d{2}\.\d{4})\s*-\s*(\d{2}\.\d{2}\.\d{4}).*?0\.00\s+0\.00', self.text)
        
        if zero_periods:
            warnings.append(
                f"⚠️ Обнаружено {len(zero_periods)} периодов без страховых взносов. "
                f"Это может быть ошибкой работодателя или периодом неофициальной работы."
            )
        
        # Проверка на пересекающиеся периоды работы (признак совместительства или ошибки)
        # Упрощенная проверка
        if 'совместител' in self.text.lower() or re.search(r'одновременно.*работа', self.text, re.IGNORECASE):
            warnings.append(
                "ℹ️ Обнаружены периоды совместительства. Это нормально, все периоды учитываются."
            )
        
        return warnings
    
    def get_summary_text(self) -> str:
        """Получить текстовое резюме анализа"""
        data = self.analyze()
        
        personal = data['personal_info']
        pension = data['pension_info']
        
        summary = f"""
📄 **АНАЛИЗ ВЫПИСКИ СФР**

👤 **Личные данные:**
• ФИО: {personal.get('full_name', 'Не указано')}
• Дата рождения: {personal.get('birth_date', 'Не указано')}
• Возраст: {personal.get('age', 'Не указан')} лет
• СНИЛС: {personal.get('snils', 'Не указан')}

📊 **Пенсионные показатели:**
• Пенсионные баллы (ИПК): {pension.get('ipk_total', 'Не указано')}
• Трудовой стаж: {pension.get('stazh_total', 'Не указано')}
• Пенсионные накопления: {pension.get('pension_savings', 0):,.2f} ₽

💡 **Рекомендации:**
"""
        
        for rec in data['recommendations']:
            summary += f"{rec}\n"
        
        if data['warnings']:
            summary += "\n⚠️ **Важная информация:**\n"
            for warn in data['warnings']:
                summary += f"{warn}\n"
        
        return summary
