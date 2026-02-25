"""Просмотр заявок на консультацию"""
from db.database import Database
from db.user_repository import UserRepository
from loguru import logger
import sys

def main():
    """Показать все заявки на консультацию"""
    
    # Подключаемся к БД
    db_path = 'data/users.db'
    if not __file__:
        db_path = 'data/test_users.db'
    
    db = Database(db_path)
    repo = UserRepository(db)
    
    # Получаем статистику
    conn = db.get_connection()
    cursor = conn.cursor()
    
    # Всего заявок
    cursor.execute('SELECT COUNT(*) as cnt FROM consultation_requests')
    total = cursor.fetchone()['cnt']
    
    # По статусам
    cursor.execute('''
        SELECT status, COUNT(*) as cnt 
        FROM consultation_requests 
        GROUP BY status
    ''')
    by_status = {row['status']: row['cnt'] for row in cursor.fetchall()}
    
    print("=" * 80)
    print("📋 ЗАЯВКИ НА КОНСУЛЬТАЦИЮ")
    print("=" * 80)
    print(f"\n📊 Статистика:")
    print(f"   Всего заявок: {total}")
    print(f"   Ожидают обработки: {by_status.get('pending', 0)}")
    print(f"   Обработано: {by_status.get('processed', 0)}")
    print(f"   Отменено: {by_status.get('cancelled', 0)}")
    
    # Список всех заявок
    cursor.execute('''
        SELECT 
            cr.request_id,
            cr.telegram_id,
            up.name,
            cr.status,
            cr.created_at,
            cr.html_file_path
        FROM consultation_requests cr
        LEFT JOIN user_profiles up ON cr.telegram_id = up.telegram_id
        ORDER BY cr.created_at DESC
    ''')
    
    requests = cursor.fetchall()
    
    if requests:
        print("\n" + "=" * 80)
        print("📝 СПИСОК ЗАЯВОК:")
        print("=" * 80)
        
        for req in requests:
            status_emoji = {
                'pending': '⏳',
                'processed': '✅',
                'cancelled': '❌'
            }.get(req['status'], '❓')
            
            print(f"\n{status_emoji} Заявка #{req['request_id']}")
            print(f"   👤 Пользователь: {req['name'] or 'Без имени'} (ID: {req['telegram_id']})")
            print(f"   📅 Создана: {req['created_at']}")
            print(f"   📄 Статус: {req['status']}")
            print(f"   📎 Файл: {req['html_file_path']}")
    else:
        print("\nℹ️ Заявок пока нет")
    
    conn.close()
    
    print("\n" + "=" * 80)


if __name__ == '__main__':
    main()
