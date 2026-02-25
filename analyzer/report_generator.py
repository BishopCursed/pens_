"""
Модуль для генерации финального отчета пользователю
Формирует структурированный отчет по результатам анализа
"""

# Обязательный дисклеймер для всех отчетов
DISCLAIMER = """
⚠️ ВАЖНО: Информация носит справочный характер и не является юридической 
консультацией. Для точного расчета пенсии и официальных разъяснений 
обратитесь в территориальный орган Социального фонда России (СФР).
"""


def format_work_periods_table(work_periods):
    """
    Форматирование таблицы периодов работы
    
    Args:
        work_periods (list): Список периодов работы
        
    Returns:
        str: Форматированная таблица
    """
    if not work_periods:
        return "Периоды работы не найдены"
    
    table = ""
    for i, period in enumerate(work_periods[:5]):  # Показываем первые 5
        employer = period.get('employer', 'Не указан')
        period_str = period.get('period', f"{period.get('period_start', '')} - {period.get('period_end', '')}")
        contributions = period.get('contributions', 0)
        ipk = period.get('ipk', 0)
        
        table += f"{i+1}. {period_str}\n"
        table += f"   Работодатель: {employer}\n"
        table += f"   Взносы: {contributions:,.2f} ₽, ИПК: {ipk}\n\n"
    
    if len(work_periods) > 5:
        table += f"... и еще {len(work_periods) - 5} периодов\n"
    
    return table


def format_errors_section(errors):
    """
    Форматирование раздела с ошибками
    
    Args:
        errors (list): Список ошибок
        
    Returns:
        str: Форматированный раздел
    """
    if not errors:
        return "✅ Ошибок не обнаружено"
    
    section = f"Обнаружено ошибок: {len(errors)}\n\n"
    
    high_priority = [e for e in errors if e.get('severity') == 'high']
    medium_priority = [e for e in errors if e.get('severity') == 'medium']
    
    if high_priority:
        section += "🔴 Критические ошибки:\n\n"
        for error in high_priority:
            section += f"• {error.get('description')}\n"
            section += f"  Период: {error.get('period', 'Не указан')}\n"
            if error.get('employer'):
                section += f"  Работодатель: {error.get('employer')}\n"
            section += "\n"
    
    if medium_priority:
        section += "🟡 Требуют внимания:\n\n"
        for error in medium_priority:
            section += f"• {error.get('description')}\n"
            section += f"  Период: {error.get('period', 'Не указан')}\n\n"
    
    return section


def format_recommendations_section(recommendations):
    """
    Форматирование раздела рекомендаций
    
    Args:
        recommendations (list): Список рекомендаций
        
    Returns:
        str: Форматированный раздел
    """
    if not recommendations:
        return "Особых рекомендаций нет"
    
    section = ""
    
    for i, rec in enumerate(recommendations, 1):
        section += f"{i}. {rec.get('title', 'Рекомендация')}\n\n"
        
        actions = rec.get('actions', [])
        for action in actions:
            section += f"   • {action}\n"
        
        section += "\n"
    
    return section


def generate_final_report(user_data, pension_data, work_periods, clarifications, analysis_results):
    """
    Генерация финального отчета
    
    Args:
        user_data (dict): Данные пользователя
        pension_data (dict): Пенсионные данные
        work_periods (list): Периоды работы
        clarifications (dict): Уточняющие данные
        analysis_results (dict): Результаты анализа
        
    Returns:
        str: Финальный отчет
    """
    
    # Формируем ФИО
    full_name = f"{user_data.get('surname', '')} {user_data.get('name', '')}"
    if user_data.get('patronymic'):
        full_name += f" {user_data.get('patronymic')}"
    
    # Возраст
    age = analysis_results.get('age', 0)
    
    # ИПК
    ipk = pension_data.get('ipk', 0)
    
    # Стаж (из Крайнего Севера или старый формат)
    experience = pension_data.get('experience') or pension_data.get('insurance_experience', 'Не указан')
    early_exp = pension_data.get('early_retirement_experience', 'Не указан')
    
    # Накопительная часть
    npf_name = pension_data.get('npf_name', 'Не указан')
    npf_guaranteed = pension_data.get('npf_guaranteed', 0)
    npf_with_income = pension_data.get('npf_with_income', 0)
    employer_contrib = pension_data.get('employer_contributions', 0)
    cofinancing = pension_data.get('cofinancing', 0)
    
    # Оценка пенсии
    pension_estimate = analysis_results.get('pension_estimate', {})
    estimated_pension = pension_estimate.get('estimated_pension_now', 0)
    
    # Право на досрочную пенсию
    early_retirement = analysis_results.get('early_retirement', {})
    eligible = early_retirement.get('eligible', False)
    retirement_age = early_retirement.get('retirement_age', 60)
    
    # Количество детей
    children_count = clarifications.get('children_count', 0)
    
    # Формируем отчет
    # Проверка минимальных требований
    min_req = analysis_results.get('minimum_requirements', {})
    min_req_message = min_req.get('message', '')
    
    report = f"""📊 АНАЛИЗ ПЕНСИОННОЙ ВЫПИСКИ

{'='*60}
1️⃣ ОБЩИЕ ДАННЫЕ
{'='*60}

ФИО: {full_name}
Дата рождения: {user_data.get('birth_date', 'Не указана')}
Возраст: {age} лет
ИПК (индивидуальный пенсионный коэффициент): {ipk}
Учтённый стаж: {experience}
Досрочный стаж (по п.6 ч.1 ст.32 400-ФЗ): {early_exp}
Накопительная часть: ~{npf_with_income:,.0f} ₽
Пенсионный фонд: {npf_name}

{'='*60}
📋 ПРОВЕРКА МИНИМАЛЬНЫХ ТРЕБОВАНИЙ
{'='*60}

{min_req_message}

{'='*60}
2️⃣ АНАЛИЗ ПО РАЗДЕЛАМ
{'='*60}

📈 Стаж и периоды работы

Общий стаж: {experience}

📊 Разбивка по периодам:
• До 2002 года: {analysis_results.get('experience_by_periods', {}).get('before_2002', {}).get('years', 0)} лет {analysis_results.get('experience_by_periods', {}).get('before_2002', {}).get('months', 0)} мес.
• 2002-2014 годы: {analysis_results.get('experience_by_periods', {}).get('2002_2014', {}).get('years', 0)} лет {analysis_results.get('experience_by_periods', {}).get('2002_2014', {}).get('months', 0)} мес.
• С 2015 года: {analysis_results.get('experience_by_periods', {}).get('from_2015', {}).get('years', 0)} лет {analysis_results.get('experience_by_periods', {}).get('from_2015', {}).get('months', 0)} мес.

💡 Почему это важно?
• До 2002: учитывается по старым правилам (отношение зарплаты к средней)
• 2002-2014: переходный период (страховые взносы + расчетный пенсионный капитал)
• С 2015: новая система (пенсионные баллы/ИПК)

{format_work_periods_table(work_periods)}

Замечания:
{format_errors_section(analysis_results.get('errors', []))}

{'='*60}
3️⃣ ИПК И НАЧИСЛЕНИЯ (простым языком)
{'='*60}

💡 Что такое ИПК?
ИПК (индивидуальный пенсионный коэффициент) - это пенсионные баллы.
Чем больше баллов, тем выше будет ваша пенсия.

У вас накоплено: {ipk} {'балла' if ipk < 5 else 'баллов'}

Это {'отличный' if ipk > 150 else 'хороший' if ipk > 100 else 'средний' if ipk > 50 else 'низкий'} результат для {age} лет!
{'🎉 Вы значительно превысили минимум!' if ipk > 100 else '✅ Вы выполнили минимальное требование (30 баллов)' if ipk >= 30 else '⚠️ Пока не хватает до минимума (30 баллов)'}

💰 Сколько это в деньгах?
Каждый балл = примерно 133 ₽ к пенсии.
Ваши {ipk} баллов = примерно {ipk * 133:,.0f} ₽/месяц
+ фиксированная выплата ~8 134 ₽
= прогноз пенсии: ≈{estimated_pension:,.0f} ₽/месяц

📈 Что дальше?
При сохранении текущих темпов к {retirement_age} годам вы наберёте ещё больше баллов.
Каждый год работы добавляет примерно 3-5 баллов (зависит от зарплаты).

{'='*60}
4️⃣ НАКОПИТЕЛЬНАЯ ЧАСТЬ (ваши сбережения)
{'='*60}

💰 У вас есть накопления в НПФ!

Ваш пенсионный фонд: {npf_name}

📊 Сколько денег накоплено:
• Ваши взносы (гарантировано): {npf_guaranteed:,.2f} ₽
• С учетом инвестиционного дохода: {npf_with_income:,.2f} ₽
• Взносы от работодателей: {employer_contrib:,.2f} ₽
{"• Вы участвовали в программе софинансирования: " + f"{cofinancing:,.2f} ₽" if cofinancing > 0 else ""}

💡 Что это значит?
Это дополнительные деньги к вашей основной пенсии!
Вы можете получить их:
• Единовременно (если сумма небольшая)
• Ежемесячными выплатами в течение жизни
• Срочной пенсионной выплатой (от 10 лет)

{analysis_results.get('npf_check', {}).get('message', '')}

{'='*60}
5️⃣ ДОСРОЧНАЯ ПЕНСИЯ
{'='*60}

"""
    
    # Информация о дате выхода на пенсию
    retirement_date_info = analysis_results.get('retirement_date', {})
    retirement_date_str = retirement_date_info.get('retirement_date', 'Не указана')
    time_until = retirement_date_info.get('formatted', '')
    can_retire = retirement_date_info.get('can_retire', False)
    
    if eligible:
        report += f"✅ Вы имеете право на досрочный выход на пенсию!\n\n"
        report += f"Возраст выхода: {retirement_age} лет\n"
        report += f"Дата выхода: {retirement_date_str} ({time_until})\n\n"
        report += "Основания:\n"
        for reason in early_retirement.get('reasons', []):
            report += f"• {reason}\n"
        report += "\n"
    else:
        report += f"Стандартный возраст выхода на пенсию: {retirement_age} лет\n"
        report += f"Предполагаемая дата выхода: {retirement_date_str} ({time_until})\n"
        if children_count > 0:
            report += f"\n💡 У вас {children_count} детей. При наличии 3+ детей возможна досрочная пенсия в 57 лет.\n"
        report += "\n"
    
    if can_retire:
        report += f"🎉 Вы уже достигли пенсионного возраста и можете оформить пенсию!\n\n"
    
    # Проверка периодов ухода за детьми
    maternity_analysis = analysis_results.get('maternity_analysis', {})
    missing_periods = maternity_analysis.get('missing_periods', [])
    
    if missing_periods:
        report += "⚠️ ВАЖНО:\n"
        for period in missing_periods:
            report += f"• {period.get('description')}\n"
            report += f"  Это даст вам дополнительно {period.get('potential_ipk', 0)} балла.\n"
            report += f"  {period.get('action', '')}\n\n"
    
    # Целевые сценарии
    scenarios = analysis_results.get('target_scenarios', [])
    scenario_text = ""
    if scenarios:
        # Сортируем по приоритету
        priority_order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
        sorted_scenarios = sorted(scenarios, key=lambda x: priority_order.get(x.get('priority', 'low'), 999))
        
        for i, scenario in enumerate(sorted_scenarios, 1):
            priority_icon = {'critical': '🔴', 'high': '🟠', 'medium': '🟡', 'low': '🟢'}.get(scenario.get('priority', 'low'), '⚪')
            scenario_text += f"\n{priority_icon} {scenario.get('title', 'Рекомендация')}\n\n"
            scenario_text += f"{scenario.get('description', '')}\n\n"
            for action in scenario.get('actions', []):
                scenario_text += f"   {action}\n"
            scenario_text += "\n"
    
    report += f"""{'='*60}
6️⃣ ПЕРСОНАЛЬНЫЕ СЦЕНАРИИ И РЕКОМЕНДАЦИИ
{'='*60}
{scenario_text if scenario_text else 'Специальных рекомендаций не найдено'}

{'='*60}
7️⃣ ЧТО ДЕЛАТЬ ДАЛЬШЕ
{'='*60}

{format_recommendations_section(analysis_results.get('recommendations', []))}

{'='*60}
📞 ПОДДЕРЖКА
{'='*60}

Если у вас есть вопросы или нужна помощь в оформлении документов,
обратитесь в ближайшее отделение СФР или запишитесь на консультацию.

Телефон горячей линии СФР: 8-800-302-56-81 (бесплатно)

{'='*60}
{DISCLAIMER}
{'='*60}
"""
    
    return report


def generate_short_summary(user_data, pension_data, analysis_results):
    """
    Генерация краткой сводки для быстрого просмотра
    
    Args:
        user_data (dict): Данные пользователя
        pension_data (dict): Пенсионные данные
        analysis_results (dict): Результаты анализа
        
    Returns:
        str: Краткая сводка
    """
    
    full_name = f"{user_data.get('surname', '')} {user_data.get('name', '')}"
    if user_data.get('patronymic'):
        full_name += f" {user_data.get('patronymic')}"
    
    age = analysis_results.get('age', 0)
    ipk = pension_data.get('ipk', 0)
    experience = pension_data.get('experience') or pension_data.get('insurance_experience', 'Не указан')
    
    errors_count = len(analysis_results.get('errors', []))
    
    early_retirement = analysis_results.get('early_retirement', {})
    eligible = early_retirement.get('eligible', False)
    retirement_age = early_retirement.get('retirement_age', 60)
    
    pension_estimate = analysis_results.get('pension_estimate', {})
    estimated_pension = pension_estimate.get('estimated_pension_now', 0)
    
    summary = f"""📋 КРАТКАЯ СВОДКА

{full_name}, {age} лет

✅ ИПК: {ipk} баллов
✅ Стаж: {experience}
✅ Прогноз пенсии: ~{estimated_pension:,.0f} ₽

"""
    
    if eligible:
        summary += f"🎯 Право на досрочную пенсию: ДА (в {retirement_age} лет)\n"
    else:
        summary += f"🎯 Возраст выхода: {retirement_age} лет\n"
    
    if errors_count > 0:
        summary += f"⚠️ Обнаружено ошибок: {errors_count}\n"
    else:
        summary += "✅ Ошибок не обнаружено\n"
    
    summary += "\nДля подробного отчета используйте команду /report\n\n"
    summary += DISCLAIMER
    
    return summary


def generate_html_report(user_data, pension_data, work_periods, clarifications, analysis_results):
    """
    Генерация HTML отчета для веб-интерфейса
    
    Returns:
        str: HTML код отчета
    """
    
    full_name = f"{user_data.get('surname', '')} {user_data.get('name', '')}"
    if user_data.get('patronymic'):
        full_name += f" {user_data.get('patronymic')}"
    
    age = analysis_results.get('age', 0)
    ipk = pension_data.get('ipk', 0)
    experience = pension_data.get('experience') or pension_data.get('insurance_experience', 'Не указан')
    estimated_pension = analysis_results.get('pension_estimate', {}).get('estimated_pension_now', 0)
    
    errors = analysis_results.get('errors', [])
    recommendations = analysis_results.get('recommendations', [])
    
    html = f"""
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Анализ пенсионной выписки - {full_name}</title>
    <style>
        body {{ font-family: Arial, sans-serif; max-width: 900px; margin: 0 auto; padding: 20px; }}
        h1 {{ color: #2c3e50; border-bottom: 3px solid #3498db; padding-bottom: 10px; }}
        h2 {{ color: #34495e; margin-top: 30px; }}
        .section {{ background: #f8f9fa; padding: 20px; margin: 20px 0; border-radius: 8px; }}
        .highlight {{ background: #fff3cd; padding: 10px; border-left: 4px solid #ffc107; margin: 10px 0; }}
        .error {{ background: #f8d7da; padding: 10px; border-left: 4px solid #dc3545; margin: 10px 0; }}
        .success {{ background: #d4edda; padding: 10px; border-left: 4px solid #28a745; margin: 10px 0; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }}
        th {{ background-color: #3498db; color: white; }}
    </style>
</head>
<body>
    <h1>📊 Анализ пенсионной выписки</h1>
    
    <div class="section">
        <h2>Общие данные</h2>
        <p><strong>ФИО:</strong> {full_name}</p>
        <p><strong>Возраст:</strong> {age} лет</p>
        <p><strong>ИПК:</strong> {ipk} баллов</p>
        <p><strong>Стаж:</strong> {experience}</p>
        <p><strong>Прогноз пенсии:</strong> ~{estimated_pension:,.0f} ₽</p>
    </div>
    
    <div class="section">
        <h2>Найденные проблемы</h2>
"""
    
    if errors:
        for error in errors:
            html += f'<div class="error"><strong>{error.get("description")}</strong><br>Период: {error.get("period", "Не указан")}</div>'
    else:
        html += '<div class="success">✅ Ошибок не обнаружено</div>'
    
    html += """
    </div>
    
    <div class="section">
        <h2>Рекомендации</h2>
"""
    
    if recommendations:
        html += "<ul>"
        for rec in recommendations:
            html += f"<li><strong>{rec.get('title', '')}</strong><ul>"
            for action in rec.get('actions', []):
                html += f"<li>{action}</li>"
            html += "</ul></li>"
        html += "</ul>"
    
    html += """
    </div>
</body>
</html>
"""
    
    return html


if __name__ == '__main__':
    print("Модуль report_generator.py")
    print("Генерация отчетов о пенсии")

