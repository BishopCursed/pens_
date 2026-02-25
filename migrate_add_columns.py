"""Скрипт для добавления новых колонок в существующую БД"""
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
    
    # Проверяем и добавляем work_history
    try:
        cursor.execute("ALTER TABLE user_profiles ADD COLUMN work_history JSON")
        print("[OK] Добавлена колонка: work_history")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e).lower():
            print("[SKIP] Колонка work_history уже существует")
        else:
            print(f"[ERROR] Ошибка при добавлении work_history: {e}")
    
    # Проверяем и добавляем ipk_current
    try:
        cursor.execute("ALTER TABLE user_profiles ADD COLUMN ipk_current REAL")
        print("[OK] Добавлена колонка: ipk_current")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e).lower():
            print("[SKIP] Колонка ipk_current уже существует")
        else:
            print(f"[ERROR] Ошибка при добавлении ipk_current: {e}")
    
    # Проверяем и добавляем special_experience_details
    try:
        cursor.execute("ALTER TABLE user_profiles ADD COLUMN special_experience_details TEXT")
        print("[OK] Добавлена колонка: special_experience_details")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e).lower():
            print("[SKIP] Колонка special_experience_details уже существует")
        else:
            print(f"[ERROR] Ошибка при добавлении special_experience_details: {e}")
    
    # Проверяем и добавляем special_experience_years
    try:
        cursor.execute("ALTER TABLE user_profiles ADD COLUMN special_experience_years TEXT")
        print("[OK] Добавлена колонка: special_experience_years")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e).lower():
            print("[SKIP] Колонка special_experience_years уже существует")
        else:
            print(f"[ERROR] Ошибка при добавлении special_experience_years: {e}")
    
    conn.commit()
    conn.close()
    
    print("\n[SUCCESS] Миграция завершена успешно!")
    print("[INFO] Теперь можете запустить бота: python -m bot.main")
    
except Exception as e:
    print(f"[ERROR] Критическая ошибка: {e}")
    exit(1)
