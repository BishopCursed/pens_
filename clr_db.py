"""Скрипт для очистки базы данных"""
import sys
import os
import sqlite3
from loguru import logger
from datetime import datetime, timedelta


def clear_all_database(db_path: str = 'data/users.db'):
    """
    Полная очистка базы данных
    
    Args:
        db_path: Путь к файлу БД
    """
    logger.warning("⚠️ ПОЛНАЯ ОЧИСТКА БАЗЫ ДАННЫХ!")
    
    # Запрос подтверждения
    confirm = input("Вы уверены? Все данные будут удалены! (yes/no): ").strip().lower()
    
    if confirm != 'yes':
        logger.info("❌ Отменено пользователем")
        return
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Очищаем все таблицы
        cursor.execute('DELETE FROM message_history')
        deleted_messages = cursor.rowcount
        
        cursor.execute('DELETE FROM user_data')
        deleted_data = cursor.rowcount
        
        cursor.execute('DELETE FROM user_profiles')
        deleted_profiles = cursor.rowcount
        
        conn.commit()
        conn.close()
        
        logger.success("✅ База данных очищена!")
        logger.info(f"   Удалено профилей: {deleted_profiles}")
        logger.info(f"   Удалено данных: {deleted_data}")
        logger.info(f"   Удалено сообщений: {deleted_messages}")
        
    except Exception as e:
        logger.error(f"❌ Ошибка при очистке БД: {e}")


def delete_user_by_telegram_id(telegram_id: int, db_path: str = 'data/users.db'):
    """
    Удалить пользователя по telegram_id
    
    Args:
        telegram_id: Telegram ID пользователя
        db_path: Путь к файлу БД
    """
    logger.warning(f"⚠️ Удаление пользователя с telegram_id = {telegram_id}")
    
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Проверяем существует ли пользователь
        cursor.execute('SELECT name FROM user_profiles WHERE telegram_id = ?', (telegram_id,))
        user = cursor.fetchone()
        
        if not user:
            logger.warning(f"⚠️ Пользователь с telegram_id = {telegram_id} не найден")
            conn.close()
            return
        
        user_name = user['name'] or 'Без имени'
        
        # Запрос подтверждения
        confirm = input(f"Удалить пользователя '{user_name}' (ID: {telegram_id})? (yes/no): ").strip().lower()
        
        if confirm != 'yes':
            logger.info("❌ Отменено пользователем")
            conn.close()
            return
        
        # Удаляем (CASCADE автоматически удалит связанные данные)
        cursor.execute('DELETE FROM user_profiles WHERE telegram_id = ?', (telegram_id,))
        
        conn.commit()
        conn.close()
        
        logger.success(f"✅ Пользователь '{user_name}' (ID: {telegram_id}) удален")
        logger.info("   Связанные данные (user_data, message_history) также удалены (CASCADE)")
        
    except Exception as e:
        logger.error(f"❌ Ошибка при удалении пользователя: {e}")


def delete_old_users(months: int, db_path: str = 'data/users.db'):
    """
    Удалить пользователей, не активных более N месяцев
    
    Args:
        months: Количество месяцев неактивности
        db_path: Путь к файлу БД
    """
    logger.warning(f"⚠️ Удаление пользователей неактивных более {months} месяцев")
    logger.info(f"   БД: {db_path}")
    
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Находим пользователей для удаления
        # Используем created_at вместо last_active (как в требовании - "дата появления в базе")
        query = f'''
            SELECT telegram_id, name, created_at 
            FROM user_profiles 
            WHERE created_at <= datetime('now', '-{months} months')
        '''
        
        cursor.execute(query)
        old_users = cursor.fetchall()
        
        if not old_users:
            logger.info(f"ℹ️ Нет пользователей старше {months} месяцев")
            conn.close()
            return
        
        # Показываем список для удаления
        logger.info(f"\n📋 Найдено пользователей для удаления: {len(old_users)}")
        for i, user in enumerate(old_users, 1):
            logger.info(f"   {i}. {user['name']} (ID: {user['telegram_id']}) - создан: {user['created_at']}")
        
        # Запрос подтверждения
        confirm = input(f"\nУдалить {len(old_users)} пользователей? (yes/no): ").strip().lower()
        
        if confirm != 'yes':
            logger.info("❌ Отменено пользователем")
            conn.close()
            return
        
        # Удаляем
        deleted_count = 0
        for user in old_users:
            cursor.execute('DELETE FROM user_profiles WHERE telegram_id = ?', (user['telegram_id'],))
            deleted_count += 1
        
        conn.commit()
        conn.close()
        
        logger.success(f"✅ Удалено пользователей: {deleted_count}")
        logger.info("   Связанные данные также удалены (CASCADE)")
        
    except Exception as e:
        logger.error(f"❌ Ошибка при удалении старых пользователей: {e}")


def print_usage():
    """Вывести справку по использованию"""
    logger.info("=" * 70)
    logger.info("СКРИПТ ОЧИСТКИ БАЗЫ ДАННЫХ")
    logger.info("=" * 70)
    logger.info("")
    logger.info("Использование:")
    logger.info("")
    logger.info("1. Полная очистка БД:")
    logger.info("   python clr_db.py")
    logger.info("   Удаляет ВСЕ данные из базы данных")
    logger.info("")
    logger.info("2. Удаление конкретного пользователя:")
    logger.info("   python clr_db.py <telegram_id>")
    logger.info("")
    logger.info("   Примеры:")
    logger.info("   python clr_db.py 123456789")
    logger.info("   python clr_db.py 987654321")
    logger.info("")
    logger.info("3. Удаление старых пользователей:")
    logger.info("   python clr_db.py <n>")
    logger.info("   Удаляет пользователей, созданных более N месяцев назад")
    logger.info("")
    logger.info("   Примеры:")
    logger.info("   python clr_db.py 6   # Старше 6 месяцев")
    logger.info("   python clr_db.py 12  # Старше 1 года")
    logger.info("")
    logger.info("=" * 70)
    logger.warning("ВНИМАНИЕ: Все операции удаления необратимы!")
    logger.warning("          Перед удалением запрашивается подтверждение.")
    logger.info("=" * 70)


def main():
    """Главная функция"""
    
    # Проверяем какая БД существует
    if os.path.exists('data/users.db'):
        db_path = 'data/users.db'
    elif os.path.exists('data/test_users.db'):
        db_path = 'data/test_users.db'
        logger.info(f"ℹ️ Используется тестовая БД: {db_path}")
    else:
        logger.error("❌ База данных не найдена!")
        logger.info("   Создайте БД с помощью: python test_database.py")
        return
    
    # Если нет аргументов - полная очистка
    if len(sys.argv) == 1:
        clear_all_database(db_path)
        return
    
    # Если есть аргумент
    arg = sys.argv[1]
    
    # Проверяем что это - число или справка
    if arg in ['-h', '--help', 'help']:
        print_usage()
        return
    
    try:
        value = int(arg)
        
        # Определяем что это - telegram_id или количество месяцев
        # telegram_id обычно большое число (9+ цифр)
        # месяцы - маленькое число (1-12 обычно, но до 100 разумно)
        
        if value > 1000:
            # Это telegram_id
            delete_user_by_telegram_id(value, db_path)
        else:
            # Это количество месяцев
            delete_old_users(value, db_path)
            
    except ValueError:
        logger.error(f"❌ Неверный аргумент: '{arg}'")
        logger.info("ℹ️ Используйте: python clr_db.py --help")


if __name__ == '__main__':
    main()
