"""
Модуль для работы с базами данных SQLite
name.db - информация о пользователях
info.db - пенсионные показатели
reports.db - автоматически пополняемая база данных после обработки выписки
"""
import sqlite3
from datetime import datetime
import os


NAME_DB = 'name.db'
INFO_DB = 'info.db'
REPORTS_DB = 'reports.db'


def init_name_db():
    """Инициализация базы данных name.db"""
    conn = sqlite3.connect(NAME_DB)
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            username TEXT,
            birth_date TEXT,
            registration_date TEXT NOT NULL
        )
    ''')
    
    # Миграция: добавляем колонку username если её нет
    try:
        cursor.execute('ALTER TABLE users ADD COLUMN username TEXT')
        conn.commit()
    except sqlite3.OperationalError:
        # Колонка уже существует, это нормально
        pass
    
    conn.commit()
    conn.close()


def init_info_db():
    """Инициализация базы данных info.db"""
    conn = sqlite3.connect(INFO_DB)
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS pension_indicators (
            user_id INTEGER PRIMARY KEY,
            total_ipk REAL,
            experience TEXT,
            insurance_contributions REAL,
            updated_at TEXT NOT NULL
        )
    ''')
    
    conn.commit()
    conn.close()


def init_reports_db():
    """Инициализация базы данных reports.db для автоматического сохранения данных"""
    conn = sqlite3.connect(REPORTS_DB)
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            fio TEXT NOT NULL,
            ipk REAL,
            experience TEXT,
            npf_name TEXT,
            accumulated_pension REAL,
            created_at TEXT NOT NULL
        )
    ''')
    
    conn.commit()
    conn.close()


def init_db():
    """Инициализация всех баз данных"""
    init_name_db()
    init_info_db()
    init_reports_db()


# ========== ФУНКЦИИ ДЛЯ name.db ==========

def create_user_in_name_db(name, username=None, birth_date=None):
    """
    Создание нового пользователя в name.db
    
    Args:
        name: Имя пользователя (ФИО)
        username: Telegram username (начинается с @)
        birth_date: Дата рождения (опционально)
    
    Returns:
        int: user_id (порядковый номер) или None при ошибке
    """
    conn = sqlite3.connect(NAME_DB)
    cursor = conn.cursor()
    
    try:
        registration_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # Если username передан без @, добавляем его
        if username and not username.startswith('@'):
            username = '@' + username
        
        cursor.execute('''
            INSERT INTO users (name, username, birth_date, registration_date)
            VALUES (?, ?, ?, ?)
        ''', (name, username, birth_date, registration_date))
        
        user_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return user_id
        
    except Exception as e:
        conn.close()
        print(f"Ошибка при создании пользователя: {e}")
        return None


def update_user_birth_date(user_id, birth_date):
    """
    Обновление даты рождения пользователя
    
    Args:
        user_id: Порядковый номер пользователя
        birth_date: Дата рождения
    
    Returns:
        bool: True если успешно обновлено
    """
    conn = sqlite3.connect(NAME_DB)
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            UPDATE users SET birth_date = ? WHERE user_id = ?
        ''', (birth_date, user_id))
        
        conn.commit()
        conn.close()
        return True
        
    except Exception as e:
        conn.close()
        print(f"Ошибка при обновлении даты рождения: {e}")
        return False


def update_user_name(user_id, name):
    """
    Обновление имени пользователя
    
    Args:
        user_id: Порядковый номер пользователя
        name: Имя пользователя (ФИО)
    
    Returns:
        bool: True если успешно обновлено
    """
    conn = sqlite3.connect(NAME_DB)
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            UPDATE users SET name = ? WHERE user_id = ?
        ''', (name, user_id))
        
        conn.commit()
        conn.close()
        return True
        
    except Exception as e:
        conn.close()
        print(f"Ошибка при обновлении имени: {e}")
        return False


def get_user_from_name_db(user_id):
    """
    Получение информации о пользователе
    
    Args:
        user_id: Порядковый номер пользователя
    
    Returns:
        dict: Информация о пользователе или None
    """
    conn = sqlite3.connect(NAME_DB)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT user_id, name, birth_date, registration_date
        FROM users WHERE user_id = ?
    ''', (user_id,))
    
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        return None
    
    return {
        'user_id': row[0],
        'name': row[1],
        'birth_date': row[2],
        'registration_date': row[3]
    }


def get_user_by_name(name):
    """
    Получение пользователя по имени
    
    Args:
        name: Имя пользователя
    
    Returns:
        dict: Информация о пользователе или None
    """
    conn = sqlite3.connect(NAME_DB)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT user_id, name, birth_date, registration_date
        FROM users WHERE name = ?
        ORDER BY registration_date DESC
        LIMIT 1
    ''', (name,))
    
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        return None
    
    return {
        'user_id': row[0],
        'name': row[1],
        'birth_date': row[2],
        'registration_date': row[3]
    }


def get_all_users_from_name_db():
    """Получение списка всех пользователей"""
    conn = sqlite3.connect(NAME_DB)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT user_id, name, birth_date, registration_date
        FROM users
        ORDER BY registration_date DESC
    ''')
    
    rows = cursor.fetchall()
    conn.close()
    
    users = []
    for row in rows:
        users.append({
            'user_id': row[0],
            'name': row[1],
            'birth_date': row[2],
            'registration_date': row[3]
        })
    
    return users


# ========== ФУНКЦИИ ДЛЯ info.db ==========

def save_pension_info(user_id, total_ipk=None, experience=None, insurance_contributions=None):
    """
    Сохранение пенсионных показателей в info.db
    
    Args:
        user_id: Порядковый номер пользователя
        total_ipk: Суммарное ИПК
        experience: Стаж
        insurance_contributions: Страховые взносы на накопительную пенсию
    
    Returns:
        bool: True если успешно сохранено
    """
    conn = sqlite3.connect(INFO_DB)
    cursor = conn.cursor()
    
    try:
        updated_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # Проверяем, есть ли уже запись для этого пользователя
        cursor.execute('SELECT user_id FROM pension_indicators WHERE user_id = ?', (user_id,))
        existing = cursor.fetchone()
        
        if existing:
            # Обновляем существующую запись
            updates = []
            values = []
            
            if total_ipk is not None:
                updates.append('total_ipk = ?')
                values.append(total_ipk)
            if experience is not None:
                updates.append('experience = ?')
                values.append(experience)
            if insurance_contributions is not None:
                updates.append('insurance_contributions = ?')
                values.append(insurance_contributions)
            
            if updates:
                updates.append('updated_at = ?')
                values.append(updated_at)
                values.append(user_id)
                
                query = f'UPDATE pension_indicators SET {", ".join(updates)} WHERE user_id = ?'
                cursor.execute(query, values)
        else:
            # Создаем новую запись
            cursor.execute('''
                INSERT INTO pension_indicators (user_id, total_ipk, experience, insurance_contributions, updated_at)
                VALUES (?, ?, ?, ?, ?)
            ''', (user_id, total_ipk, experience, insurance_contributions, updated_at))
        
        conn.commit()
        conn.close()
        return True
        
    except Exception as e:
        conn.close()
        print(f"Ошибка при сохранении пенсионных показателей: {e}")
        return False


def get_pension_info(user_id):
    """
    Получение пенсионных показателей пользователя
    
    Args:
        user_id: Порядковый номер пользователя
    
    Returns:
        dict: Пенсионные показатели или None
    """
    conn = sqlite3.connect(INFO_DB)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT user_id, total_ipk, experience, insurance_contributions, updated_at
        FROM pension_indicators WHERE user_id = ?
    ''', (user_id,))
    
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        return None
    
    return {
        'user_id': row[0],
        'total_ipk': row[1],
        'experience': row[2],
        'insurance_contributions': row[3],
        'updated_at': row[4]
    }


def get_all_pension_info():
    """Получение всех пенсионных показателей"""
    conn = sqlite3.connect(INFO_DB)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT user_id, total_ipk, experience, insurance_contributions, updated_at
        FROM pension_indicators
        ORDER BY updated_at DESC
    ''')
    
    rows = cursor.fetchall()
    conn.close()
    
    indicators = []
    for row in rows:
        indicators.append({
            'user_id': row[0],
            'total_ipk': row[1],
            'experience': row[2],
            'insurance_contributions': row[3],
            'updated_at': row[4]
        })
    
    return indicators


def clear_info_db():
    """
    Очистка базы данных info.db (удаление всех записей из таблицы pension_indicators)
    
    Returns:
        bool: True если успешно, False при ошибке
    """
    conn = sqlite3.connect(INFO_DB)
    cursor = conn.cursor()
    
    try:
        cursor.execute('DELETE FROM pension_indicators')
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        conn.close()
        print(f"Ошибка при очистке info.db: {e}")
        return False


# ========== ОБРАТНАЯ СОВМЕСТИМОСТЬ (для существующего кода) ==========

def user_exists(telegram_id):
    """Заглушка для обратной совместимости"""
    # В новой структуре нет telegram_id, всегда возвращаем False
    return False


def create_user(telegram_id, username=None, surname=None, name=None, patronymic=None, 
                birth_date=None, gender=None, snils=None):
    """
    Создание пользователя (обратная совместимость)
    Объединяет имя, фамилию, отчество в одно поле name
    """
    full_name = ""
    if surname:
        full_name += surname
    if name:
        if full_name:
            full_name += " "
        full_name += name
    if patronymic:
        if full_name:
            full_name += " "
        full_name += patronymic
    
    if not full_name:
        full_name = username or f"User_{telegram_id}"
    
    return create_user_in_name_db(full_name, birth_date)


def get_user(telegram_id):
    """Заглушка для обратной совместимости"""
    # В новой структуре нет telegram_id
    return None


def update_user_data(telegram_id, surname=None, name=None, patronymic=None, 
                     birth_date=None, gender=None, snils=None):
    """Заглушка для обратной совместимости"""
    # В новой структуре нужно использовать user_id напрямую
    return False


def save_pension_indicators(user_id, ipk=None, experience=None, insurance_contributions=None):
    """Сохранение пенсионных показателей (обратная совместимость)"""
    return save_pension_info(user_id, ipk, experience, insurance_contributions)


def get_pension_indicators(user_id):
    """Получение пенсионных показателей (обратная совместимость)"""
    return get_pension_info(user_id)


# ========== ФУНКЦИИ ДЛЯ reports.db ==========

def save_report_data(user_id, fio, ipk=None, experience=None, npf_name=None, accumulated_pension=None):
    """
    Сохранение данных в reports.db после обработки выписки
    
    Args:
        user_id: Порядковый номер пользователя
        fio: ФИО пользователя
        ipk: ИПК (индивидуальный пенсионный коэффициент)
        experience: Стаж
        npf_name: Название НПФ
        accumulated_pension: Накопительная пенсия в рублях (гарантированная сумма)
    
    Returns:
        bool: True если успешно сохранено
    """
    conn = sqlite3.connect(REPORTS_DB)
    cursor = conn.cursor()
    
    try:
        created_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        cursor.execute('''
            INSERT INTO reports (user_id, fio, ipk, experience, npf_name, accumulated_pension, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, fio, ipk, experience, npf_name, accumulated_pension, created_at))
        
        conn.commit()
        conn.close()
        return True
        
    except Exception as e:
        conn.close()
        print(f"Ошибка при сохранении данных в reports.db: {e}")
        return False


def get_all_reports():
    """Получение всех отчетов из reports.db"""
    conn = sqlite3.connect(REPORTS_DB)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT id, user_id, fio, ipk, experience, npf_name, accumulated_pension, created_at
        FROM reports
        ORDER BY created_at DESC
    ''')
    
    rows = cursor.fetchall()
    conn.close()
    
    reports = []
    for row in rows:
        reports.append({
            'id': row[0],
            'user_id': row[1],
            'fio': row[2],
            'ipk': row[3],
            'experience': row[4],
            'npf_name': row[5],
            'accumulated_pension': row[6],
            'created_at': row[7]
        })
    
    return reports


def get_report_by_user_id(user_id):
    """Получение последнего отчета пользователя"""
    conn = sqlite3.connect(REPORTS_DB)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT id, user_id, fio, ipk, experience, npf_name, accumulated_pension, created_at
        FROM reports
        WHERE user_id = ?
        ORDER BY created_at DESC
        LIMIT 1
    ''', (user_id,))
    
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        return None
    
    return {
        'id': row[0],
        'user_id': row[1],
        'fio': row[2],
        'ipk': row[3],
        'experience': row[4],
        'npf_name': row[5],
        'accumulated_pension': row[6],
        'created_at': row[7]
    }


# Инициализация БД при импорте модуля
init_db()
