"""Скрипт для исправления имени в БД"""
import sqlite3
import sys

if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

db_path = 'data/users.db'
telegram_id = 419764308
new_name = "Егор"

try:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Обновляем имя
    cursor.execute("""
        UPDATE user_profiles 
        SET name = ? 
        WHERE telegram_id = ?
    """, (new_name, telegram_id))
    
    conn.commit()
    
    print(f"\n[SUCCESS] Имя обновлено на: {new_name}")
    
    # Проверяем
    cursor.execute("SELECT name FROM user_profiles WHERE telegram_id = ?", (telegram_id,))
    row = cursor.fetchone()
    
    if row:
        print(f"[INFO] Текущее имя в БД: {row[0]}")
    
    conn.close()
    
except Exception as e:
    print(f"[ERROR] Ошибка: {e}")
