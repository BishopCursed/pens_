"""
Миграция БД: Добавление полей для детальной информации о службе в армии и декретах
"""
import sqlite3
import os
import sys

# Установка кодировки UTF-8 для Windows
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

db_path = 'data/users.db'

if not os.path.exists(db_path):
    print("[ERROR] База данных не найдена. Запустите бота для создания новой БД.")
    exit(1)

try:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    print("[INFO] Добавление новых колонок в таблицу user_profiles...")
    
    # Добавляем army_service_details
    try:
        cursor.execute("ALTER TABLE user_profiles ADD COLUMN army_service_details TEXT")
        print("[OK] Добавлена колонка: army_service_details")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e).lower():
            print("[SKIP] Колонка army_service_details уже существует")
        else:
            print(f"[ERROR] Ошибка при добавлении army_service_details: {e}")
    
    # Добавляем maternity_details
    try:
        cursor.execute("ALTER TABLE user_profiles ADD COLUMN maternity_details TEXT")
        print("[OK] Добавлена колонка: maternity_details")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e).lower():
            print("[SKIP] Колонка maternity_details уже существует")
        else:
            print(f"[ERROR] Ошибка при добавлении maternity_details: {e}")
    
    conn.commit()
    conn.close()
    
    print("\n[SUCCESS] Миграция завершена успешно!")
    print("[INFO] Теперь можете запустить бота: python -m bot.main")
    
except Exception as e:
    print(f"[ERROR] Критическая ошибка: {e}")
    exit(1)
