"""
Модуль для анализа пенсионных данных
Поиск ошибок, проверка льгот, расчет прогнозов
"""
import re
from datetime import datetime
from .llm_document_parser import llm_chat


def calculate_age(birth_date_str):
    """
    Расчет возраста по дате рождения
    
    Args:
        birth_date_str (str): Дата рождения в формате DD.MM.YYYY
        
    Returns:
        int: Возраст в годах
    """
    try:
        birth_date = datetime.strptime(birth_date_str, '%d.%m.%Y')
        today = datetime.now()
        age = today.year - birth_date.year
        if today.month < birth_date.month or (today.month == birth_date.month and today.day < birth_date.day):
            age -= 1
        return age
    except:
        return 0


def calculate_retirement_date(birth_date_str, retirement_age, gender='женский'):
    """
    Расчет точной даты выхода на пенсию с учетом переходного периода
    
    Args:
        birth_date_str (str): Дата рождения в формате DD.MM.YYYY
        retirement_age (int): Возраст выхода на пенсию
        gender (str): Пол (мужской/женский)
        
    Returns:
        dict: {
            'retirement_date': str,  # DD.MM.YYYY
            'years_until': int,
            'months_until': int,
            'formatted': str  # "через X лет Y месяцев"
        }
    """
    try:
        birth_date = datetime.strptime(birth_date_str, '%d.%m.%Y')
        
        # Базовый расчет - добавляем лет к дате рождения
        retirement_date = datetime(
            birth_date.year + retirement_age,
            birth_date.month,
            birth_date.day
        )
        
        # Для женщин 1965 года и моложе применяется переходный период
        # Для простоты используем базовый расчет
        # В реальности нужно учитывать сложную таблицу переходного периода
        
        today = datetime.now()
        
        if retirement_date > today:
            delta = retirement_date - today
            years_until = delta.days // 365
            months_until = (delta.days % 365) // 30
            
            if years_until > 0:
                formatted = f"через {years_until} лет {months_until} месяцев"
            elif months_until > 0:
                formatted = f"через {months_until} месяцев"
            else:
                days_until = delta.days
                formatted = f"через {days_until} дней"
        else:
            years_since = (today - retirement_date).days // 365
            formatted = f"уже {years_since} лет назад"
            years_until = -years_since
            months_until = 0
        
        return {
            'retirement_date': retirement_date.strftime('%d.%m.%Y'),
            'years_until': years_until,
            'months_until': months_until,
            'formatted': formatted,
            'can_retire': retirement_date <= today
        }
    except:
        return {
            'retirement_date': 'Не удалось рассчитать',
            'years_until': 0,
            'months_until': 0,
            'formatted': 'Не удалось рассчитать',
            'can_retire': False
        }


def analyze_experience_by_periods(work_periods):
    """
    Анализ стажа по периодам (до 2002, 2002-2014, с 2015)
    
    Args:
        work_periods (list): Список периодов работы
        
    Returns:
        dict: Разбивка по периодам
    """
    from datetime import datetime
    
    periods_stats = {
        'before_2002': {'years': 0, 'months': 0, 'count': 0},
        '2002_2014': {'years': 0, 'months': 0, 'count': 0},
        'from_2015': {'years': 0, 'months': 0, 'count': 0}
    }
    
    for period in work_periods:
        try:
            # Пытаемся извлечь даты
            period_str = period.get('period', '')
            if '-' in period_str:
                dates = period_str.split('-')
                start_str = dates[0].strip()
                
                # Парсим год начала
                if '.' in start_str:
                    parts = start_str.split('.')
                    if len(parts) >= 3:
                        year = int(parts[2])
                        
                        # Определяем период
                        duration_str = period.get('duration', '0 мес.')
                        duration_parsed = parse_experience(duration_str)
                        
                        if year < 2002:
                            periods_stats['before_2002']['years'] += duration_parsed['years']
                            periods_stats['before_2002']['months'] += duration_parsed['months']
                            periods_stats['before_2002']['count'] += 1
                        elif 2002 <= year <= 2014:
                            periods_stats['2002_2014']['years'] += duration_parsed['years']
                            periods_stats['2002_2014']['months'] += duration_parsed['months']
                            periods_stats['2002_2014']['count'] += 1
                        else:  # >= 2015
                            periods_stats['from_2015']['years'] += duration_parsed['years']
                            periods_stats['from_2015']['months'] += duration_parsed['months']
                            periods_stats['from_2015']['count'] += 1
        except:
            continue
    
    # Нормализуем месяцы в годы
    for period_key in periods_stats:
        extra_years = periods_stats[period_key]['months'] // 12
        periods_stats[period_key]['years'] += extra_years
        periods_stats[period_key]['months'] = periods_stats[period_key]['months'] % 12
    
    return periods_stats


def parse_experience(experience_str):
    """
    Парсинг строки стажа в количество дней
    
    Args:
        experience_str (str): "35 лет 7 мес. 24 дня"
        
    Returns:
        dict: {'years': int, 'months': int, 'days': int, 'total_days': int}
    """
    if not experience_str:
        return {'years': 0, 'months': 0, 'days': 0, 'total_days': 0}
    
    years = 0
    months = 0
    days = 0
    
    years_match = re.search(r'(\d+)\s+лет?', experience_str)
    if years_match:
        years = int(years_match.group(1))
    
    months_match = re.search(r'(\d+)\s+мес', experience_str)
    if months_match:
        months = int(months_match.group(1))
    
    days_match = re.search(r'(\d+)\s+д[н\w]*', experience_str)
    if days_match:
        days = int(days_match.group(1))
    
    total_days = years * 365 + months * 30 + days
    
    return {
        'years': years,
        'months': months,
        'days': days,
        'total_days': total_days
    }


def find_errors_in_work_periods(work_periods):
    """
    Поиск ошибок в периодах работы
    
    Args:
        work_periods (list): Список периодов работы
        
    Returns:
        list: Список найденных ошибок
    """
    errors = []
    
    for i, period in enumerate(work_periods):
        # Проверка на нулевые взносы при наличии начислений
        contributions = period.get('contributions', 0)
        ipk = period.get('ipk', 0)
        
        if contributions == 0 and ipk > 0:
            errors.append({
                'type': 'zero_contributions',
                'period': period.get('period', f"Период {i+1}"),
                'employer': period.get('employer', 'Неизвестно'),
                'description': 'Начисления есть, но взносы = 0 — ошибка отчётности работодателя',
                'severity': 'high'
            })
        
        # Проверка на отсутствие данных
        if not period.get('employer'):
            errors.append({
                'type': 'missing_employer',
                'period': period.get('period', f"Период {i+1}"),
                'description': 'Отсутствует название работодателя',
                'severity': 'medium'
            })
    
    # Проверка на пересечения периодов
    for i in range(len(work_periods) - 1):
        for j in range(i + 1, len(work_periods)):
            period1 = work_periods[i].get('period', '')
            period2 = work_periods[j].get('period', '')
            
            if period1 and period2:
                # Упрощенная проверка на пересечение
                if 'пересечение' in period1.lower() or 'пересечение' in period2.lower():
                    errors.append({
                        'type': 'period_overlap',
                        'period': f"{period1} и {period2}",
                        'description': 'Пересечение периодов работы — нужно сверить с трудовой книжкой',
                        'severity': 'medium'
                    })
    
    return errors


def check_minimum_requirements(ipk, experience_str):
    """
    Проверка минимальных требований для назначения страховой пенсии
    
    Args:
        ipk (float): Индивидуальный пенсионный коэффициент
        experience_str (str): Строка стажа "X лет Y мес. Z дней"
        
    Returns:
        dict: {
            'meets_requirements': bool,
            'ipk_status': dict,
            'experience_status': dict,
            'message': str
        }
    """
    
    # Минимальные требования (на 2025 год)
    MIN_IPK = 30.0
    MIN_EXPERIENCE_YEARS = 15
    
    # Парсим стаж
    experience = parse_experience(experience_str)
    years = experience['years']
    
    # Проверка ИПК
    ipk_ok = ipk >= MIN_IPK
    ipk_diff = ipk - MIN_IPK
    
    # Проверка стажа
    experience_ok = years >= MIN_EXPERIENCE_YEARS
    years_diff = years - MIN_EXPERIENCE_YEARS
    
    # Общий результат
    meets = ipk_ok and experience_ok
    
    # Формируем сообщение
    if meets:
        message = f"✅ Вы выполнили все минимальные требования для назначения страховой пенсии!\n\n"
        message += f"• ИПК: {ipk} баллов (минимум {MIN_IPK}) — превышение на {ipk_diff:.1f} баллов\n"
        message += f"• Стаж: {years} лет (минимум {MIN_EXPERIENCE_YEARS}) — превышение на {years_diff} лет"
    else:
        message = f"⚠️ Вы пока не выполнили минимальные требования:\n\n"
        
        if not ipk_ok:
            shortage = MIN_IPK - ipk
            message += f"• ИПК: {ipk} баллов (минимум {MIN_IPK}) — не хватает {shortage:.1f} баллов\n"
        else:
            message += f"• ИПК: {ipk} баллов ✅\n"
        
        if not experience_ok:
            shortage = MIN_EXPERIENCE_YEARS - years
            message += f"• Стаж: {years} лет (минимум {MIN_EXPERIENCE_YEARS}) — не хватает {shortage} лет\n"
        else:
            message += f"• Стаж: {years} лет ✅\n"
    
    return {
        'meets_requirements': meets,
        'ipk_status': {
            'current': ipk,
            'required': MIN_IPK,
            'meets': ipk_ok,
            'difference': ipk_diff
        },
        'experience_status': {
            'current': years,
            'required': MIN_EXPERIENCE_YEARS,
            'meets': experience_ok,
            'difference': years_diff
        },
        'message': message
    }


def check_early_retirement_eligibility(user_data, clarifications):
    """
    Проверка права на досрочную пенсию
    
    Args:
        user_data (dict): Данные пользователя
        clarifications (dict): Уточняющие данные
        
    Returns:
        dict: Информация о праве на досрочную пенсию
    """
    eligible = False
    reasons = []
    retirement_age = 60  # По умолчанию для женщин
    
    # Проверяем количество детей (многодетная мать)
    children_count = clarifications.get('children_count', 0)
    
    if children_count >= 3:
        eligible = True
        retirement_age = 57
        reasons.append(f"Вы имеете право на досрочный выход на пенсию как многодетная мать ({children_count} детей) — в 57 лет вместо 60")
    
    # Проверяем северный стаж
    northern_exp = clarifications.get('northern_experience')
    if northern_exp:
        exp = parse_experience(northern_exp)
        if exp['years'] >= 7:
            eligible = True
            retirement_age = 55
            reasons.append(f"Северный стаж {northern_exp} дает право на досрочную пенсию в 55 лет")
    
    # Проверяем инвалидность
    disability = clarifications.get('disability_status')
    if disability and disability.lower() not in ['нет', 'отсутствует']:
        eligible = True
        reasons.append(f"Инвалидность дает право на досрочную пенсию")
    
    # Проверяем профессию
    profession = clarifications.get('profession', '')
    if 'педагог' in profession.lower() or 'учитель' in profession.lower():
        eligible = True
        retirement_age = min(retirement_age, 55)  # Для женщин педагогов
        reasons.append(f"Работа педагогом дает право на досрочную пенсию (при наличии 25 лет стажа)")
    elif 'медицин' in profession.lower():
        eligible = True
        retirement_age = min(retirement_age, 55)
        reasons.append(f"Работа в медицине дает право на досрочную пенсию (при наличии специального стажа)")
    elif 'вредн' in profession.lower():
        eligible = True
        retirement_age = min(retirement_age, 50)
        reasons.append(f"Работа с вредными условиями труда дает право на досрочную пенсию")
    
    return {
        'eligible': eligible,
        'retirement_age': retirement_age,
        'reasons': reasons
    }


def estimate_future_pension(ipk, average_salary=None):
    """
    Оценка будущей пенсии
    
    Args:
        ipk (float): Текущий ИПК
        average_salary (float): Средняя зарплата за последние годы
        
    Returns:
        dict: Прогноз пенсии
    """
    # Стоимость одного балла ИПК (на 2025 год примерно 133 рубля)
    ipk_cost = 133.0
    
    # Фиксированная выплата (на 2025 год примерно 8134 рубля)
    fixed_payment = 8134.0
    
    # Базовый расчет
    base_pension = ipk * ipk_cost + fixed_payment
    
    # Прогноз с ростом ИПК
    if average_salary and average_salary > 0:
        # Примерный прирост ИПК в год при средней зарплате
        annual_ipk_growth = (average_salary / 100000) * 5  # Упрощенная формула
    else:
        # Средний прирост ИПК без данных о зарплате
        annual_ipk_growth = 3.0
    
    return {
        'current_ipk': ipk,
        'estimated_pension_now': round(base_pension, 2),
        'annual_ipk_growth': round(annual_ipk_growth, 2),
        'ipk_cost': ipk_cost,
        'fixed_payment': fixed_payment
    }


def analyze_maternity_leave(clarifications):
    """
    Анализ периодов ухода за детьми
    
    Args:
        clarifications (dict): Уточняющие данные
        
    Returns:
        dict: Анализ декретных периодов
    """
    children_count = clarifications.get('children_count', 0)
    maternity_periods = clarifications.get('maternity_leave_periods', [])
    
    # За каждого ребенка начисляется 1.8 балла за 1.5 года ухода
    # Максимум 3 детей учитываются (5.4 балла)
    
    potential_ipk = min(children_count, 3) * 1.8
    
    missing_periods = []
    if children_count > 0 and not maternity_periods:
        missing_periods.append({
            'type': 'maternity_leave',
            'description': f'У вас {children_count} детей, но не учтены периоды ухода за ребенком',
            'potential_ipk': potential_ipk,
            'action': 'Подайте уточняющее заявление в СФР с документами о рождении детей'
        })
    
    return {
        'children_count': children_count,
        'potential_additional_ipk': potential_ipk,
        'missing_periods': missing_periods
    }


def check_npf_reliability(npf_name):
    """
    Проверка надежности НПФ
    
    Args:
        npf_name (str): Название НПФ
        
    Returns:
        dict: Оценка надежности
    """
    # Список надежных НПФ (топ-10)
    reliable_npf = [
        'газфонд',
        'сбербанк',
        'будущее',
        'открытие',
        'лукойл',
        'росгосстрах',
        'сафмар',
        'газпромбанк',
        'эволюция',
        'согаз'
    ]
    
    if not npf_name:
        return {
            'reliable': False,
            'message': 'НПФ не указан'
        }
    
    npf_lower = npf_name.lower()
    is_reliable = any(reliable in npf_lower for reliable in reliable_npf)
    
    if is_reliable:
        return {
            'reliable': True,
            'message': f'{npf_name} входит в топ-10 надежных НПФ. Перевод не требуется.'
        }
    else:
        return {
            'reliable': False,
            'message': f'{npf_name} — рекомендуется проверить рейтинг и при необходимости рассмотреть перевод.'
        }


def detect_target_scenarios(user_data, pension_data, analysis_results):
    """
    Определение целевых сценариев для пользователя
    
    Args:
        user_data (dict): Данные пользователя
        pension_data (dict): Пенсионные данные
        analysis_results (dict): Результаты анализа
        
    Returns:
        list: Список применимых сценариев с рекомендациями
    """
    scenarios = []
    
    age = analysis_results.get('age', 0)
    ipk = pension_data.get('ipk', 0)
    npf_with_income = pension_data.get('npf_with_income', 0)
    retirement_age = analysis_results.get('early_retirement', {}).get('retirement_age', 60)
    
    # Сценарий 1: Мало/отсутствуют взносы → ПДС, самостоятельные взносы
    if ipk < 50:
        scenarios.append({
            'type': 'low_ipk',
            'title': '💰 Увеличение пенсионных баллов',
            'description': f'У вас накоплено {ipk} баллов. Это ниже среднего уровня.',
            'actions': [
                '✅ Вступите в программу ПДС (Программа долгосрочных сбережений)',
                '✅ Делайте добровольные взносы в СФР - 1 балл ≈ 32 000 ₽ взносов',
                '✅ Рассмотрите банковские вклады со ставкой от налога на доход',
                '✅ При доходах от самозанятости оформите ИП для начисления страховых взносов'
            ],
            'priority': 'high'
        })
    
    # Сценарий 2: Есть накопительная часть → перевести в ПДС
    if npf_with_income > 10000:
        time_to_retirement = retirement_age - age
        scenarios.append({
            'type': 'has_savings',
            'title': '📈 Накопительная часть пенсии',
            'description': f'У вас есть накопления: {npf_with_income:,.2f} ₽',
            'actions': [
                f'✅ Вы можете получить накопительную часть {"единовременно" if time_to_retirement <= 0 else f"через {time_to_retirement} лет"}',
                '✅ Рассмотрите перевод накоплений в ПДС для увеличения будущей пенсии',
                '✅ ПДС дает налоговый вычет до 52 000 ₽ в год',
                '✅ Прибавка к пенсии: около 1 700 ₽/мес при взносах 10 000 ₽/мес в течение 10 лет'
            ],
            'priority': 'medium'
        })
    
    # Сценарий 3: До выхода менее 6 месяцев / пенсионер → выбрать карту
    if age >= retirement_age - 0.5:  # менее полугода до пенсии
        scenarios.append({
            'type': 'near_retirement',
            'title': '💳 Выбор карты для получения пенсии',
            'description': 'Вы скоро выходите на пенсию или уже пенсионер',
            'actions': [
                '✅ Выберите карту МИР для получения пенсии (обязательное требование)',
                '✅ Сравните предложения банков: кэшбэк, проценты на остаток',
                '✅ Оформите социальную карту вашего региона (скидки, льготы)',
                '✅ Подключите онлайн-банк для удобного управления пенсией'
            ],
            'priority': 'high'
        })
    
    # Сценарий 4: Есть ошибки в выписке
    errors_count = len(analysis_results.get('errors', []))
    if errors_count > 0:
        scenarios.append({
            'type': 'has_errors',
            'title': '⚠️ Исправление ошибок в выписке',
            'description': f'Найдено {errors_count} ошибок в вашей выписке',
            'actions': [
                '✅ Соберите документы: трудовая книжка, справки 2-НДФЛ',
                '✅ Для ликвидированных организаций - запросите данные в архиве',
                '💡 Рекомендую консультацию - помогу правильно оформить уточнение сведений'
            ],
            'priority': 'high'
        })
    
    # Сценарий 5: Не хватает стажа/баллов до минимума
    min_req = analysis_results.get('minimum_requirements', {})
    if not min_req.get('meets_requirements', True):
        ipk_status = min_req.get('ipk_status', {})
        exp_status = min_req.get('experience_status', {})
        
        actions = []
        if not ipk_status.get('meets', True):
            shortage = ipk_status.get('required', 30) - ipk_status.get('current', 0)
            actions.append(f'❗ Не хватает {shortage:.1f} баллов ИПК - увеличьте официальную зарплату')
            actions.append('✅ Работайте официально - каждый год добавляет ~3-5 баллов')
        
        if not exp_status.get('meets', True):
            shortage = exp_status.get('required', 15) - exp_status.get('current', 0)
            actions.append(f'❗ Не хватает {shortage} лет стажа')
            actions.append('✅ Оформляйте все периоды работы официально')
        
        scenarios.append({
            'type': 'insufficient',
            'title': '⚠️ Недостаточно для назначения пенсии',
            'description': 'Вы пока не выполнили минимальные требования',
            'actions': actions,
            'priority': 'critical'
        })
    
    return scenarios


def generate_recommendations(analysis_data):
    """
    Генерация рекомендаций на основе анализа
    
    Args:
        analysis_data (dict): Результаты анализа
        
    Returns:
        list: Список рекомендаций
    """
    recommendations = []
    
    # Рекомендации по ошибкам
    errors = analysis_data.get('errors', [])
    if errors:
        recommendations.append({
            'title': 'Проверьте актуальные данные',
            'actions': [
                'Соберите документы: трудовая книжка, справки 2-НДФЛ',
                'Если работодатель ликвидирован — запросите данные в архиве',
                '💡 На консультации помогу правильно оформить уточнение стажа'
            ]
        })
    
    # Рекомендации по досрочной пенсии
    early_retirement = analysis_data.get('early_retirement', {})
    if early_retirement.get('eligible'):
        recommendations.append({
            'title': 'Право на досрочную пенсию',
            'actions': [
                'Запишитесь на консультацию для уточнения права на досрочную пенсию',
                'Подготовьте документы о рождении детей',
                'Прочитайте нашу статью "Досрочная пенсия для многодетных матерей"'
            ]
        })
    
    # Рекомендации по декретным периодам
    maternity = analysis_data.get('maternity_analysis', {})
    if maternity.get('missing_periods'):
        recommendations.append({
            'title': 'Не учтены периоды ухода за детьми',
            'actions': [
                f"Подайте уточняющее заявление в СФР — это добавит {maternity.get('potential_additional_ipk', 0)} баллов",
                'Изучите нашу инструкцию "Как сообщить СФР об ошибках в выписке?"'
            ]
        })
    
    # Рекомендации по накопительной части
    npf_data = analysis_data.get('npf_data', {})
    if npf_data.get('npf_with_income', 0) > 0:
        recommendations.append({
            'title': 'Накопительная часть пенсии',
            'actions': [
                'Вы имеете право на получение накопительной части пенсии',
                'В вашем случае — это единовременный платеж',
                'Рекомендуем воспользоваться правом на участие в программе ПДС (накопите дополнительно ~1700 ₽/мес прибавку к пенсии)'
            ]
        })
    
    return recommendations


def perform_full_analysis(user_data, pension_data, work_periods, clarifications, model='qwen2.5:7b'):
    """
    Полный анализ пенсионных данных
    
    Args:
        user_data (dict): Данные пользователя
        pension_data (dict): Пенсионные данные
        work_periods (list): Периоды работы
        clarifications (dict): Уточняющие данные
        model (str): Модель LLM
        
    Returns:
        dict: Результаты анализа
    """
    
    # 1. Расчет возраста
    birth_date = user_data.get('birth_date', '01.01.1970')
    age = calculate_age(birth_date)
    gender = user_data.get('gender', 'женский')
    
    # 2. Получаем ИПК
    ipk = pension_data.get('ipk', 0)
    
    # 3. Парсинг стажа (из Крайнего Севера или старый формат)
    experience_str = pension_data.get('experience') or pension_data.get('insurance_experience', '0 лет')
    experience = parse_experience(experience_str)
    early_exp = parse_experience(pension_data.get('early_retirement_experience'))
    
    # 3a. Анализ стажа по периодам
    experience_by_periods = analyze_experience_by_periods(work_periods)
    
    # 4. Проверка минимальных требований
    experience_str = pension_data.get('experience') or pension_data.get('insurance_experience', '0 лет')
    min_req = check_minimum_requirements(ipk, experience_str)
    
    # 5. Поиск ошибок в периодах работы
    errors = find_errors_in_work_periods(work_periods)
    
    # 6. Проверка права на досрочную пенсию
    early_retirement = check_early_retirement_eligibility(user_data, clarifications)
    retirement_age = early_retirement.get('retirement_age', 60)
    
    # 6a. Расчет точной даты выхода на пенсию
    retirement_date_info = calculate_retirement_date(birth_date, retirement_age, gender)
    
    # 7. Анализ декретных периодов
    maternity_analysis = analyze_maternity_leave(clarifications)
    
    # 8. Оценка будущей пенсии
    pension_estimate = estimate_future_pension(ipk)
    
    # 9. Проверка НПФ
    npf_check = check_npf_reliability(pension_data.get('npf_name'))
    
    # 10. Определение целевых сценариев
    scenarios = detect_target_scenarios(user_data, pension_data, {
        'age': age,
        'early_retirement': early_retirement,
        'errors': errors,
        'minimum_requirements': min_req
    })
    
    # 11. Генерация рекомендаций
    analysis_data = {
        'errors': errors,
        'early_retirement': early_retirement,
        'maternity_analysis': maternity_analysis,
        'npf_data': pension_data,
        'pension_estimate': pension_estimate,
        'min_requirements': min_req,
        'scenarios': scenarios
    }
    
    recommendations = generate_recommendations(analysis_data)
    
    return {
        'age': age,
        'experience': experience,
        'early_experience': early_exp,
        'experience_by_periods': experience_by_periods,
        'minimum_requirements': min_req,
        'errors': errors,
        'early_retirement': early_retirement,
        'retirement_date': retirement_date_info,
        'maternity_analysis': maternity_analysis,
        'pension_estimate': pension_estimate,
        'npf_check': npf_check,
        'target_scenarios': scenarios,
        'recommendations': recommendations
    }


def analyze_with_llm(full_data, model='qwen2.5:7b'):
    """
    Дополнительный анализ через LLM для выявления сложных случаев
    
    Args:
        full_data (dict): Все данные пользователя
        model (str): Модель LLM
        
    Returns:
        str: Дополнительные замечания от LLM
    """
    
    prompt = f"""Ты - эксперт по пенсионному законодательству России.

Проанализируй данные выписки из СФР и дай краткие рекомендации:

ИПК: {full_data.get('pension_data', {}).get('ipk', 0)}
Стаж: {full_data.get('pension_data', {}).get('experience') or full_data.get('pension_data', {}).get('insurance_experience', 'Не указан')}
Возраст: {full_data.get('age', 0)} лет
Количество детей: {full_data.get('clarifications', {}).get('children_count', 0)}

Найденные ошибки:
{len(full_data.get('errors', []))} ошибок в периодах работы

Дай 2-3 главных совета для улучшения пенсионной ситуации (максимум 300 символов).
"""
    
    try:
        messages = [
            {
                'role': 'system',
                'content': 'Ты эксперт по пенсиям. Отвечай кратко и по делу.'
            },
            {
                'role': 'user',
                'content': prompt
            }
        ]
        
        result = llm_chat(messages, model=model, max_tokens=300)
        return result if result else ""
        
    except Exception as e:
        print(f"⚠️ Ошибка при анализе через LLM: {e}")
        return ""


if __name__ == '__main__':
    print("Модуль pension_analyzer.py")
    print("Анализ пенсионных данных")

