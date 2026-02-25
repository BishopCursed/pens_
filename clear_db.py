"""Скрипт для очистки базы данных пользователей"""
import sqlite3
import os

db_path = 'data/users.db'

if not os.path.exists(db_path):
    print("ERROR: База данных не найдена")
    exit(1)

try:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Отключаем проверку внешних ключей временно
    cursor.execute('PRAGMA foreign_keys = OFF')
    
    # Очищаем все таблицы
    tables = ['message_history', 'consultation_requests', 'user_data', 'user_profiles']
    
    for table in tables:
        try:
            cursor.execute(f'DELETE FROM {table}')
            count = cursor.rowcount
            print(f"OK Таблица {table}: удалено {count} записей")
        except sqlite3.OperationalError as e:
            print(f"WARNING Таблица {table}: {e}")
    
    # Включаем проверку внешних ключей обратно
    cursor.execute('PRAGMA foreign_keys = ON')
    
    conn.commit()
    conn.close()
    
    print("\nSUCCESS: База данных успешно очищена!")
    print("Все данные пользователей удалены.")
    
except Exception as e:
    print(f"ERROR: {e}")
    exit(1)
