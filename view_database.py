"""Просмотр содержимого SQLite базы данных"""
import sqlite3
from loguru import logger
import json
from datetime import datetime


def view_database(db_path: str = 'data/test_users.db'):
    """
    Просмотр содержимого базы данных
    
    Args:
        db_path: Путь к файлу БД
    """
    
    logger.info("=" * 80)
    logger.info(f"📊 ПРОСМОТР БАЗЫ ДАННЫХ: {db_path}")
    logger.info("=" * 80)
    
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # 1. Список таблиц
        logger.info("\n📋 ТАБЛИЦЫ В БАЗЕ ДАННЫХ:")
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        tables = cursor.fetchall()
        
        for i, table in enumerate(tables, 1):
            logger.info(f"   {i}. {table['name']}")
        
        # 2. Просмотр каждой таблицы
        for table in tables:
            table_name = table['name']
            
            # Пропускаем системные таблицы
            if table_name.startswith('sqlite_'):
                continue
            
            logger.info("\n" + "=" * 80)
            logger.info(f"📊 ТАБЛИЦА: {table_name}")
            logger.info("=" * 80)
            
            # Получаем структуру таблицы
            cursor.execute(f"PRAGMA table_info({table_name})")
            columns = cursor.fetchall()
            
            logger.info("\n🔧 Структура:")
            for col in columns:
                pk_mark = " (PK)" if col['pk'] else ""
                logger.info(f"   • {col['name']}: {col['type']}{pk_mark}")
            
            # Получаем данные
            cursor.execute(f"SELECT * FROM {table_name}")
            rows = cursor.fetchall()
            
            logger.info(f"\n📦 Записей: {len(rows)}")
            
            if len(rows) > 0:
                logger.info("\n📄 ДАННЫЕ:")
                logger.info("-" * 80)
                
                for i, row in enumerate(rows, 1):
                    logger.info(f"\n   Запись #{i}:")
                    
                    for col_name in row.keys():
                        value = row[col_name]
                        
                        # Форматируем вывод
                        if value is None:
                            formatted_value = "NULL"
                        elif col_name in ['work_regions', 'maternity_leave', 'sfr_analysis', 'last_user_messages']:
                            # JSON поля - показываем красиво
                            if value:
                                try:
                                    parsed = json.loads(value)
                                    formatted_value = json.dumps(parsed, ensure_ascii=False, indent=6)
                                except:
                                    formatted_value = value
                            else:
                                formatted_value = "NULL"
                        elif isinstance(value, str) and len(value) > 100:
                            # Длинные строки обрезаем
                            formatted_value = value[:100] + "..."
                        else:
                            formatted_value = value
                        
                        logger.info(f"      {col_name}: {formatted_value}")
        
        # 3. Статистика
        logger.info("\n" + "=" * 80)
        logger.info("📊 СТАТИСТИКА")
        logger.info("=" * 80)
        
        # Общая информация
        cursor.execute("SELECT COUNT(*) as cnt FROM user_profiles")
        total_users = cursor.fetchone()['cnt']
        logger.info(f"   Всего пользователей: {total_users}")
        
        cursor.execute("SELECT COUNT(*) as cnt FROM user_profiles WHERE gender = 'Ж'")
        female_count = cursor.fetchone()['cnt']
        logger.info(f"   Женщин: {female_count}")
        
        cursor.execute("SELECT COUNT(*) as cnt FROM user_profiles WHERE gender = 'М'")
        male_count = cursor.fetchone()['cnt']
        logger.info(f"   Мужчин: {male_count}")
        
        cursor.execute("SELECT COUNT(*) as cnt FROM user_data WHERE sfr_analysis IS NOT NULL")
        with_sfr = cursor.fetchone()['cnt']
        logger.info(f"   С анализом СФР: {with_sfr}")
        
        cursor.execute("SELECT COUNT(*) as cnt FROM message_history")
        total_messages = cursor.fetchone()['cnt']
        logger.info(f"   Всего сообщений: {total_messages}")
        
        # Размер БД
        cursor.execute("SELECT page_count * page_size as size FROM pragma_page_count(), pragma_page_size()")
        size_bytes = cursor.fetchone()['size']
        size_mb = round(size_bytes / (1024 * 1024), 2)
        logger.info(f"   Размер БД: {size_mb} MB")
        
        conn.close()
        
        logger.info("\n" + "=" * 80)
        logger.success("✅ Просмотр завершен!")
        logger.info("=" * 80)
        
    except FileNotFoundError:
        logger.error(f"❌ Файл не найден: {db_path}")
    except Exception as e:
        logger.error(f"❌ Ошибка: {e}")


def interactive_query(db_path: str = 'data/test_users.db'):
    """
    Интерактивный режим для выполнения SQL запросов
    
    Args:
        db_path: Путь к файлу БД
    """
    logger.info("\n" + "=" * 80)
    logger.info("🔍 ИНТЕРАКТИВНЫЙ РЕЖИМ SQL")
    logger.info("=" * 80)
    logger.info("Введите SQL запрос (или 'exit' для выхода)\n")
    
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    while True:
        try:
            query = input("SQL> ").strip()
            
            if query.lower() in ['exit', 'quit', 'q']:
                break
            
            if not query:
                continue
            
            cursor.execute(query)
            
            if query.lower().startswith('select'):
                rows = cursor.fetchall()
                logger.info(f"\n📊 Результат ({len(rows)} строк):")
                
                for i, row in enumerate(rows, 1):
                    logger.info(f"\n   Строка {i}:")
                    for col in row.keys():
                        logger.info(f"      {col}: {row[col]}")
            else:
                conn.commit()
                logger.success(f"✅ Выполнено (затронуто строк: {cursor.rowcount})")
            
            print()
            
        except Exception as e:
            logger.error(f"❌ Ошибка: {e}")
    
    conn.close()
    logger.info("Выход из интерактивного режима")


if __name__ == '__main__':
    import sys
    
    # Путь к БД (можно передать как аргумент)
    db_path = sys.argv[1] if len(sys.argv) > 1 else 'data/test_users.db'
    
    # Просмотр БД
    view_database(db_path)
    
    # Интерактивный режим (опционально)
    # interactive_query(db_path)
