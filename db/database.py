"""Инициализация и управление базой данных"""
import sqlite3
import os
from pathlib import Path
from loguru import logger


class Database:
    """Класс для инициализации и управления базой данных"""
    
    def __init__(self, db_path: str = 'data/users.db'):
        """
        Инициализация БД
        
        Args:
            db_path: Путь к файлу базы данных
        """
        self.db_path = db_path
        
        # Создаем директорию если её нет
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        # Инициализация схемы
        self._init_schema()
        
        logger.info(f"База данных инициализирована: {db_path}")
    
    def _init_schema(self):
        """Инициализация схемы базы данных"""
        schema_path = Path(__file__).parent / 'schema.sql'
        
        with open(schema_path, 'r', encoding='utf-8') as f:
            schema_sql = f.read()
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            # Включаем поддержку внешних ключей
            cursor.execute('PRAGMA foreign_keys = ON')
            
            # Выполняем SQL схему
            cursor.executescript(schema_sql)
            
            conn.commit()
            logger.info("Схема базы данных создана успешно")
            
        except Exception as e:
            logger.error(f"Ошибка при создании схемы БД: {e}")
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def get_connection(self) -> sqlite3.Connection:
        """
        Получить подключение к базе данных
        
        Returns:
            sqlite3.Connection: Подключение к БД
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Доступ к колонкам по именам
        conn.execute('PRAGMA foreign_keys = ON')  # Включаем внешние ключи
        return conn
    
    def execute_query(self, query: str, params: tuple = None) -> list:
        """
        Выполнить SELECT запрос
        
        Args:
            query: SQL запрос
            params: Параметры запроса
            
        Returns:
            list: Результаты запроса
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            results = cursor.fetchall()
            return results
            
        except Exception as e:
            logger.error(f"Ошибка при выполнении запроса: {e}")
            raise
        finally:
            conn.close()
    
    def execute_update(self, query: str, params: tuple = None) -> int:
        """
        Выполнить INSERT/UPDATE/DELETE запрос
        
        Args:
            query: SQL запрос
            params: Параметры запроса
            
        Returns:
            int: Количество затронутых строк
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            conn.commit()
            return cursor.rowcount
            
        except Exception as e:
            logger.error(f"Ошибка при выполнении UPDATE: {e}")
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def get_stats(self) -> dict:
        """
        Получить статистику по базе данных
        
        Returns:
            dict: Статистика (количество пользователей, сообщений и т.д.)
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            stats = {}
            
            # Количество пользователей
            cursor.execute('SELECT COUNT(*) FROM user_profiles')
            stats['total_users'] = cursor.fetchone()[0]
            
            # Активные пользователи (за последние 30 дней)
            cursor.execute('''
                SELECT COUNT(*) FROM user_profiles 
                WHERE last_active >= datetime('now', '-30 days')
            ''')
            stats['active_users_30d'] = cursor.fetchone()[0]
            
            # Пользователи с анализом выписки
            cursor.execute('SELECT COUNT(*) FROM user_data WHERE sfr_analysis IS NOT NULL')
            stats['users_with_sfr'] = cursor.fetchone()[0]
            
            # Общее количество сообщений
            cursor.execute('SELECT COUNT(*) FROM message_history')
            stats['total_messages'] = cursor.fetchone()[0]
            
            # Размер БД
            cursor.execute("SELECT page_count * page_size as size FROM pragma_page_count(), pragma_page_size()")
            size_bytes = cursor.fetchone()[0]
            stats['db_size_mb'] = round(size_bytes / (1024 * 1024), 2)
            
            return stats
            
        except Exception as e:
            logger.error(f"Ошибка при получении статистики: {e}")
            return {}
        finally:
            conn.close()
