"""Скрипт для проверки профиля в БД"""
import sqlite3
import sys

if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

db_path = 'data/users.db'
telegram_id = 419764308

try:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT telegram_id, name, age, gender, region_living, phone_number
        FROM user_profiles 
        WHERE telegram_id = ?
    """, (telegram_id,))
    
    row = cursor.fetchone()
    
    if row:
        print(f"\n[INFO] Профиль найден для telegram_id: {telegram_id}")
        print(f"  - Имя: {row[1]}")
        print(f"  - Возраст: {row[2]}")
        print(f"  - Пол: {row[3]}")
        print(f"  - Регион: {row[4]}")
        print(f"  - Телефон: {row[5]}")
    else:
        print(f"\n[WARN] Профиль НЕ найден для telegram_id: {telegram_id}")
    
    conn.close()
    
except Exception as e:
    print(f"[ERROR] Ошибка: {e}")
