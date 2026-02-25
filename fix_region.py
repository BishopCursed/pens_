"""Скрипт для исправления региона в БД"""
import sqlite3
import sys

if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

db_path = 'data/users.db'
telegram_id = 419764308
new_region = "Москва"

try:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Обновляем регион
    cursor.execute("""
        UPDATE user_profiles 
        SET region_living = ? 
        WHERE telegram_id = ?
    """, (new_region, telegram_id))
    
    conn.commit()
    
    print(f"\n[SUCCESS] Регион обновлен на: {new_region}")
    
    # Проверяем
    cursor.execute("SELECT name, region_living FROM user_profiles WHERE telegram_id = ?", (telegram_id,))
    row = cursor.fetchone()
    
    if row:
        print(f"[INFO] Имя: {row[0]}")
        print(f"[INFO] Регион: {row[1]}")
    
    conn.close()
    
except Exception as e:
    print(f"[ERROR] Ошибка: {e}")
