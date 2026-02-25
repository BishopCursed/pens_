"""Генератор HTML файлов для заявок на консультацию"""
from datetime import datetime
import json


def generate_consultation_html(profile: dict, message_history: list) -> str:
    """
    Сгенерировать HTML файл заявки на консультацию
    
    Args:
        profile: Профиль пользователя
        message_history: История сообщений
        
    Returns:
        str: HTML содержимое
    """
    # Форматируем дату
    now = datetime.now().strftime('%d.%m.%Y %H:%M')
    
    # Извлекаем данные
    telegram_id = profile.get('telegram_id', 'Не указан')
    name = profile.get('name', 'Не указано')
    age = profile.get('age', 'Не указан')
    gender = profile.get('gender', 'Не указан')
    region_living = profile.get('region_living', 'Не указан')
    phone_number = profile.get('phone_number', 'Не указан')
    
    # Семейный и рабочий статус
    marital_status = profile.get('marital_status', 'Не указан')
    work_status = profile.get('work_status', 'Не указан')
    
    # Регионы работы
    work_regions = profile.get('work_regions', [])
    work_regions_html = ""
    if work_regions:
        work_regions_html = "<ul>"
        for wr in work_regions:
            region = wr.get('region', '?')
            start = wr.get('start_date', '?')
            end = wr.get('end_date', '?')
            work_regions_html += f"<li>{region} ({start} - {end})</li>"
        work_regions_html += "</ul>"
    else:
        work_regions_html = "<p>Не указаны</p>"
    
    # Стаж
    work_started_age = profile.get('work_started_age', 'Не указан')
    insurance_experience = profile.get('insurance_experience_years', 'Не указан')
    
    # Специальный стаж
    has_special_experience = "Да" if profile.get('has_special_experience') else "Нет"
    special_details = profile.get('special_experience_details', '')
    
    # Декрет (для женщин)
    maternity_html = ""
    if gender == 'Ж':
        maternity_leave = profile.get('maternity_leave')
        if maternity_leave:
            if isinstance(maternity_leave, str):
                try:
                    maternity_leave = json.loads(maternity_leave)
                except:
                    pass
            
            if isinstance(maternity_leave, dict):
                active = "Да" if maternity_leave.get('active') else "Нет"
                start = maternity_leave.get('start_date', 'Не указано')
                end = maternity_leave.get('end_date', 'Не указано')
                duration = maternity_leave.get('duration_months', 'Не указано')
                
                maternity_html = f"""
                <p><strong>В декрете:</strong> {active}</p>
                <p><strong>Даты:</strong> {start} - {end}</p>
                <p><strong>Длительность:</strong> {duration} месяцев</p>
                """
        else:
            maternity_html = "<p>Не указано</p>"
    
    # Нестраховые периоды
    non_insurance_periods = profile.get('non_insurance_periods', [])
    non_insurance_html = ""
    if non_insurance_periods:
        non_insurance_html = "<ul>"
        for period in non_insurance_periods:
            if isinstance(period, str):
                try:
                    period = json.loads(period)
                except:
                    continue
            
            period_type = period.get('type', '?')
            start = period.get('start_date', '?')
            end = period.get('end_date', '?')
            duration = period.get('duration_months', '?')
            
            type_names = {
                'army': 'Служба в армии',
                'childcare': 'Уход за ребенком',
                'maternity': 'Декрет'
            }
            type_name = type_names.get(period_type, period_type)
            
            non_insurance_html += f"<li>{type_name}: {start} - {end} ({duration} мес.)</li>"
        non_insurance_html += "</ul>"
    else:
        non_insurance_html = "<p>Не указаны</p>"
    
    # Инвалидность
    disability_status = profile.get('disability_status', 'Нет')
    
    # ИПК
    ipk_current = profile.get('ipk_current', 'Не указан')
    
    # История вопросов (только вопросы пользователя)
    questions_html = ""
    if message_history:
        questions_html = "<ol>"
        for msg in message_history:
            if msg.get('role') == 'user':
                content = msg.get('content', '')
                timestamp = msg.get('timestamp', '')
                
                # Форматируем timestamp
                if timestamp:
                    try:
                        dt = datetime.fromisoformat(timestamp)
                        timestamp_str = dt.strftime('%d.%m.%Y %H:%M')
                    except:
                        timestamp_str = timestamp
                else:
                    timestamp_str = ''
                
                questions_html += f"<li>[{timestamp_str}] {content}</li>"
        questions_html += "</ol>"
    else:
        questions_html = "<p>Нет истории вопросов</p>"
    
    # Генерируем HTML
    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Заявка на консультацию - {name}</title>
    <style>
        body {{
            font-family: Arial, sans-serif;
            max-width: 900px;
            margin: 20px auto;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            background-color: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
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
        .info-row {{
            margin: 15px 0;
        }}
        .info-row strong {{
            display: inline-block;
            width: 250px;
            color: #7f8c8d;
        }}
        ul, ol {{
            margin-left: 20px;
        }}
        .timestamp {{
            color: #95a5a6;
            font-size: 0.9em;
        }}
        .footer {{
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #ecf0f1;
            text-align: center;
            color: #95a5a6;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>📋 Заявка на консультацию</h1>
        <p class="timestamp">Дата создания: {now}</p>
        
        <h2>👤 Личные данные</h2>
        <div class="info-row"><strong>Telegram ID:</strong> {telegram_id}</div>
        <div class="info-row"><strong>Имя:</strong> {name}</div>
        <div class="info-row"><strong>Возраст:</strong> {age} лет</div>
        <div class="info-row"><strong>Пол:</strong> {gender}</div>
        <div class="info-row"><strong>Регион проживания:</strong> {region_living}</div>
        <div class="info-row"><strong>Телефон:</strong> {phone_number}</div>
        
        <h2>💼 Семья и работа</h2>
        <div class="info-row"><strong>Семейный статус:</strong> {marital_status}</div>
        <div class="info-row"><strong>Рабочий статус:</strong> {work_status}</div>
        
        <h2>🏢 Трудовая деятельность</h2>
        <div class="info-row">
            <strong>Регионы работы:</strong>
            {work_regions_html}
        </div>
        <div class="info-row"><strong>Начал работать с:</strong> {work_started_age} лет</div>
        <div class="info-row"><strong>Страховой стаж:</strong> {insurance_experience} лет</div>
        <div class="info-row"><strong>Специальный стаж:</strong> {has_special_experience}</div>
        {f'<div class="info-row"><strong>Детали спецстажа:</strong> {special_details}</div>' if special_details else ''}
        
        {f'<h2>👶 Декрет</h2>{maternity_html}' if gender == 'Ж' else ''}
        
        <h2>📅 Нестраховые периоды</h2>
        {non_insurance_html}
        
        <h2>🏥 Здоровье</h2>
        <div class="info-row"><strong>Инвалидность:</strong> {disability_status}</div>
        
        <h2>💰 Пенсионные баллы</h2>
        <div class="info-row"><strong>ИПК (текущий):</strong> {ipk_current}</div>
        
        <h2>❓ История вопросов</h2>
        {questions_html}
        
        <div class="footer">
            <p>Пенсионный бот • {now}</p>
        </div>
    </div>
</body>
</html>"""
    
    return html
