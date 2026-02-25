"""
Инициализация базы данных - создание всех таблиц из schema.sql
"""
import sqlite3
import sys
import io

# Настройка вывода UTF-8 для Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

DB_PATH = 'db/users.db'
SCHEMA_PATH = 'db/schema.sql'


def main():
    print("Инициализация базы данных")
    print("=" * 60)
    
    try:
        # Читаем схему
        with open(SCHEMA_PATH, 'r', encoding='utf-8') as f:
            schema_sql = f.read()
        
        print(f"Схема загружена из {SCHEMA_PATH}")
        
        # Подключаемся к БД
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Выполняем SQL скрипт
        cursor.executescript(schema_sql)
        conn.commit()
        
        print("Таблицы успешно созданы!")
        
        # Проверяем созданные таблицы
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        
        print("\nСозданные таблицы:")
        for table in tables:
            print(f"  - {table[0]}")
            
            # Показываем количество колонок в каждой таблице
            cursor.execute(f"PRAGMA table_info({table[0]})")
            columns = cursor.fetchall()
            print(f"    Колонок: {len(columns)}")
        
        conn.close()
        
        print("=" * 60)
        print("Инициализация завершена успешно!")
        
    except Exception as e:
        print(f"Ошибка при инициализации: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
