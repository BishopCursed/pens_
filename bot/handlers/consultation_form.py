"""Генерация HTML формы для заявки на консультацию"""
import json
from datetime import datetime
from typing import Dict, Optional


def generate_html_form(profile: Dict, user_data: Dict, request_id: int) -> str:
    """
    Генерирует HTML форму с данными пользователя для заявки на консультацию
    
    Args:
        profile: Данные профиля из user_profiles
        user_data: Данные из user_data (анализ выписки, сообщения)
        request_id: Номер заявки
        
    Returns:
        str: HTML содержимое формы
    """
    
    # Извлечение данных
    name = profile.get('name', 'Не указано')
    telegram_id = profile.get('telegram_id', 'Неизвестно')
    age = profile.get('age', 'Не указан')
    birth_year = profile.get('birth_year', 'Не указан')
    gender = 'Мужской' if profile.get('gender') == 'М' else 'Женский' if profile.get('gender') == 'Ж' else 'Не указан'
    region_living = profile.get('region_living', 'Не указан')
    marital_status = profile.get('marital_status', 'Не указан')
    work_status = profile.get('work_status', 'Не указан')
    created_at = profile.get('created_at', 'Не указано')
    phone_number = profile.get('phone_number', 'Не указан')
    has_special_experience = 'Да' if profile.get('has_special_experience') else 'Нет'
    special_experience_details = profile.get('special_experience_details', 'Не указаны')
    special_experience_years = profile.get('special_experience_years', 'Не указаны')
    army_service_details = profile.get('army_service_details', 'Не указаны')
    maternity_details = profile.get('maternity_details', 'Не указаны')
    disability_status = profile.get('disability_status', 'Нет')
    ipk_current = profile.get('ipk_current', 'Не указан')
    
    # Регионы работы
    work_regions_raw = profile.get('work_regions')
    work_regions_html = ''
    if work_regions_raw:
        try:
            work_regions = json.loads(work_regions_raw) if isinstance(work_regions_raw, str) else work_regions_raw
            if work_regions:
                work_regions_html = '<ul>'
                for wr in work_regions:
                    work_regions_html += f"<li>{wr.get('region', 'Не указано')}: {wr.get('start_date', '?')} — {wr.get('end_date', '?')}</li>"
                work_regions_html += '</ul>'
            else:
                work_regions_html = '<p>Не указано</p>'
        except:
            work_regions_html = '<p>Ошибка формата</p>'
    else:
        work_regions_html = '<p>Не указано</p>'
    
    # История работы
    work_history_raw = profile.get('work_history')
    work_history_html = ''
    if work_history_raw:
        try:
            work_history = json.loads(work_history_raw) if isinstance(work_history_raw, str) else work_history_raw
            if work_history:
                work_history_html = '<ul>'
                for wh in work_history:
                    if 'raw_text' in wh:
                        # Если это необработанный текст
                        work_history_html += f"<li>{wh.get('raw_text', 'Не указано')}</li>"
                    else:
                        # Если это структурированные данные
                        place = wh.get('place', 'Не указано')
                        position = wh.get('position', '')
                        start_year = wh.get('start_year', '?')
                        end_year = wh.get('end_year', '?')
                        years = wh.get('years', '?')
                        work_history_html += f"<li>{place}"
                        if position:
                            work_history_html += f", {position}"
                        work_history_html += f" ({start_year}-{end_year}, {years} лет)</li>"
                work_history_html += '</ul>'
            else:
                work_history_html = '<p>Не указано</p>'
        except:
            work_history_html = '<p>Ошибка формата</p>'
    else:
        work_history_html = '<p>Не указано</p>'
    
    # Декрет (только для женщин)
    maternity_html = ''
    if profile.get('gender') == 'Ж':
        maternity_raw = profile.get('maternity_leave')
        if maternity_raw:
            try:
                maternity = json.loads(maternity_raw) if isinstance(maternity_raw, str) else maternity_raw
                if maternity.get('active'):
                    maternity_html = f"<p><strong>Активный:</strong> Да</p>"
                    maternity_html += f"<p>С {maternity.get('start_date', '?')} по {maternity.get('end_date', '?')}</p>"
                    maternity_html += f"<p>Продолжительность: {maternity.get('duration_months', '?')} месяцев</p>"
                else:
                    maternity_html = f"<p>Был в декрете: {maternity.get('duration_months', '?')} месяцев</p>"
            except:
                maternity_html = '<p>Ошибка формата</p>'
        else:
            maternity_html = '<p>Не было</p>'
    
    # Нестраховые периоды
    non_insurance_html = ''
    non_insurance_raw = profile.get('non_insurance_periods')
    if non_insurance_raw:
        try:
            periods = json.loads(non_insurance_raw) if isinstance(non_insurance_raw, str) else non_insurance_raw
            if periods:
                non_insurance_html = '<h3>📅 Нестраховые периоды:</h3><ul>'
                for period in periods:
                    period_type = {'army': '🎖️ Служба в армии', 'childcare': '👶 Уход за ребенком', 'maternity': '🤱 Декретный отпуск'}.get(period.get('type'), period.get('type', 'Неизвестно'))
                    non_insurance_html += f"<li>{period_type}: {period.get('start_date', '?')} — {period.get('end_date', '?')} ({period.get('duration_months', '?')} мес.)</li>"
                non_insurance_html += '</ul>'
        except:
            non_insurance_html = '<p>Ошибка формата</p>'
    
    # Анализ выписки СФР
    sfr_html = ''
    if user_data and user_data.get('sfr_analysis'):
        try:
            sfr = json.loads(user_data['sfr_analysis']) if isinstance(user_data['sfr_analysis'], str) else user_data['sfr_analysis']
            sfr_html = f"""
            <h3>📄 Анализ выписки СФР</h3>
            <p><strong>Дата загрузки:</strong> {sfr.get('upload_date', 'Не указано')}</p>
            <p><strong>Стаж (лет):</strong> {sfr.get('stazh_years', 'Не указано')}</p>
            <p><strong>Пенсионные баллы (ИПК):</strong> {sfr.get('ipk_total', 'Не указано')}</p>
            """
            if sfr.get('notes'):
                sfr_html += f"<p><strong>Примечания:</strong> {sfr['notes']}</p>"
        except:
            sfr_html = '<p>Ошибка при разборе данных выписки</p>'
    else:
        sfr_html = '<p>Выписка не загружена</p>'
    
    # Последние сообщения пользователя
    messages_html = ''
    if user_data and user_data.get('last_user_messages'):
        try:
            messages = json.loads(user_data['last_user_messages']) if isinstance(user_data['last_user_messages'], str) else user_data['last_user_messages']
            if messages:
                messages_html = '<h3>💬 Последние сообщения пользователя</h3><ul>'
                for msg in messages[-5:]:  # Последние 5 сообщений
                    messages_html += f"<li><strong>{msg.get('timestamp', '?')}:</strong> {msg.get('content', '?')}</li>"
                messages_html += '</ul>'
        except:
            messages_html = '<p>Ошибка при разборе сообщений</p>'
    
    # Генерация HTML
    html = f"""
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Заявка на консультацию #{request_id}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            max-width: 800px;
            margin: 40px auto;
            padding: 20px;
            background: #f5f5f5;
        }}
        .container {{
            background: white;
            padding: 30px;
            border-radius: 12px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #2c3e50;
            border-bottom: 3px solid #3498db;
            padding-bottom: 10px;
        }}
        h2 {{
            color: #34495e;
            margin-top: 30px;
            border-left: 4px solid #3498db;
            padding-left: 15px;
        }}
        h3 {{
            color: #7f8c8d;
            margin-top: 20px;
        }}
        .info-group {{
            background: #ecf0f1;
            padding: 15px;
            border-radius: 8px;
            margin: 10px 0;
        }}
        .info-group p {{
            margin: 5px 0;
        }}
        .info-group strong {{
            color: #2c3e50;
            display: inline-block;
            min-width: 200px;
        }}
        ul {{
            list-style-type: none;
            padding-left: 0;
        }}
        ul li {{
            background: #fff;
            margin: 5px 0;
            padding: 10px;
            border-left: 3px solid #3498db;
            border-radius: 4px;
        }}
        .header {{
            text-align: center;
            margin-bottom: 30px;
        }}
        .request-id {{
            font-size: 24px;
            color: #e74c3c;
            font-weight: bold;
        }}
        .footer {{
            margin-top: 40px;
            padding-top: 20px;
            border-top: 2px solid #ecf0f1;
            text-align: center;
            color: #7f8c8d;
            font-size: 12px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📋 Заявка на консультацию</h1>
            <p class="request-id">Заявка №{request_id}</p>
            <p>Дата создания: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}</p>
        </div>
        
        <h2>👤 Личные данные</h2>
        <div class="info-group">
            <p><strong>Имя:</strong> {name}</p>
            <p><strong>Telegram ID:</strong> {telegram_id}</p>
            <p><strong>📞 Номер телефона:</strong> {phone_number}</p>
            <p><strong>Возраст:</strong> {age} лет</p>
            <p><strong>Год рождения:</strong> {birth_year}</p>
            <p><strong>Пол:</strong> {gender}</p>
            <p><strong>Регион проживания:</strong> {region_living}</p>
            <p><strong>Семейный статус:</strong> {marital_status}</p>
            <p><strong>Рабочий статус:</strong> {work_status}</p>
            <p><strong>Регистрация в боте:</strong> {created_at}</p>
        </div>
        
        <h2>💼 Трудовая деятельность</h2>
        <div class="info-group">
            <p><strong>Наличие спецстажа:</strong> {has_special_experience}</p>
            {f'<p><strong>Детали спецстажа:</strong> {special_experience_details}</p>' if special_experience_details and special_experience_details != 'Не указаны' else ''}
            {f'<p><strong>Продолжительность спецстажа:</strong> {special_experience_years}</p>' if special_experience_years and special_experience_years != 'Не указаны' else ''}
            <p><strong>Инвалидность:</strong> {disability_status}</p>
            <p><strong>Текущий ИПК (баллы):</strong> {ipk_current}</p>
        </div>
        
        {f'<h3>🎖️ Служба в армии:</h3><div class="info-group"><p>{army_service_details}</p></div>' if army_service_details and army_service_details != 'Не указаны' else ''}
        
        {f'<h3>👶 Декреты и уход за детьми:</h3><div class="info-group"><p>{maternity_details}</p></div>' if maternity_details and maternity_details != 'Не указаны' else ''}
        
        <h3>История работы:</h3>
        {work_history_html}
        
        <h3>Регионы работы:</h3>
        {work_regions_html}
        
        {non_insurance_html if non_insurance_html else ''}
        
        {f'<h3>👶 Декретный отпуск:</h3>{maternity_html}' if maternity_html else ''}
        
        <h2>📊 Данные пенсионного фонда</h2>
        {sfr_html}
        
        {messages_html if messages_html else ''}
        
        <div class="footer">
            <p>Автоматически сгенерировано пенсионным ботом</p>
            <p>Конфиденциальная информация - для служебного пользования</p>
        </div>
    </div>
</body>
</html>
    """
    
    return html


def save_html_form(html_content: str, request_id: int) -> str:
    """
    Сохраняет HTML форму в файл
    
    Args:
        html_content: HTML содержимое
        request_id: Номер заявки
        
    Returns:
        str: Путь к сохраненному файлу
    """
    import os
    
    # Создаем директорию для заявок
    consultation_dir = 'data/consultations'
    os.makedirs(consultation_dir, exist_ok=True)
    
    # Генерируем имя файла
    filename = f"consultation_request_{request_id}.html"
    filepath = os.path.join(consultation_dir, filename)
    
    # Сохраняем файл
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    return filepath
