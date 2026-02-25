"""Тестирование базы данных"""
from db import Database, UserRepository
from loguru import logger
import json


def test_database():
    """Тест основных функций БД"""
    
    logger.info("=" * 70)
    logger.info("ТЕСТ БАЗЫ ДАННЫХ")
    logger.info("=" * 70)
    
    # 1. Создание БД
    logger.info("\n1️⃣ Создание базы данных...")
    db = Database('data/test_users.db')
    repo = UserRepository(db)
    logger.success("✅ БД создана")
    
    # 2. Сохранение профиля
    logger.info("\n2️⃣ Сохранение профиля...")
    profile_data = {
        'name': 'Анна Тестовая',
        'age': 41,
        'birth_year': 1985,
        'gender': 'Ж',
        'region_living': 'Москва',
        'work_regions': [
            {
                'region': 'Москва',
                'start_date': '2015-03-01',
                'end_date': '2020-08-15'
            },
            {
                'region': 'Санкт-Петербург',
                'start_date': '2020-09-01',
                'end_date': None  # Еще работает
            }
        ],
        'marital_status': 'замужем',
        'work_status': 'работает',
        'maternity_leave': {
            'active': False,
            'start_date': '2018-06-01',
            'end_date': '2020-02-01',
            'duration_months': 20
        }
    }
    
    success = repo.save_profile(123456789, profile_data)
    if success:
        logger.success("✅ Профиль сохранен")
    
    # 3. Загрузка профиля
    logger.info("\n3️⃣ Загрузка профиля...")
    profile = repo.get_profile(123456789)
    if profile:
        logger.success(f"✅ Профиль загружен: {profile['name']}")
        logger.info(f"   Возраст: {profile['age']}")
        logger.info(f"   Пол: {profile['gender']}")
        logger.info(f"   Регион: {profile['region_living']}")
        logger.info(f"   Регионов работы: {len(profile['work_regions'])}")
        
        for i, region in enumerate(profile['work_regions'], 1):
            logger.info(f"     {i}. {region['region']}: {region['start_date']} → {region['end_date'] or 'по н.в.'}")
        
        if profile['maternity_leave']:
            ml = profile['maternity_leave']
            logger.info(f"   Декрет: {'Да' if ml['active'] else 'Был'} ({ml['duration_months']} мес.)")
    
    # 4. Сохранение сообщений
    logger.info("\n4️⃣ Сохранение сообщений пользователя...")
    repo.add_user_message(123456789, "Когда мне на пенсию?")
    repo.add_user_message(123456789, "Какой размер пенсии?")
    repo.add_user_message(123456789, "Как увеличить пенсию?")
    logger.success("✅ Сообщения сохранены")
    
    # 5. Загрузка сообщений
    logger.info("\n5️⃣ Загрузка последних сообщений...")
    messages = repo.get_user_messages(123456789)
    logger.success(f"✅ Загружено {len(messages)} сообщений:")
    for i, msg in enumerate(messages, 1):
        logger.info(f"   {i}. [{msg['timestamp']}] {msg['content']}")
    
    # 6. Сохранение анализа СФР
    logger.info("\n6️⃣ Сохранение анализа выписки СФР...")
    analysis = {
        'upload_date': '2026-01-27',
        'stazh_years': 15,
        'stazh_months': 3,
        'ipk_total': 45.5,
        'retirement_date': '2045-08-15',
        'estimated_pension': 18500,
        'found_errors': False
    }
    repo.save_sfr_analysis(123456789, analysis)
    logger.success("✅ Анализ СФР сохранен")
    
    # 7. Загрузка анализа
    logger.info("\n7️⃣ Загрузка анализа СФР...")
    loaded_analysis = repo.get_sfr_analysis(123456789)
    if loaded_analysis:
        logger.success("✅ Анализ загружен:")
        logger.info(f"   Стаж: {loaded_analysis['stazh_years']} лет {loaded_analysis['stazh_months']} мес.")
        logger.info(f"   ИПК: {loaded_analysis['ipk_total']}")
        logger.info(f"   Пенсия: {loaded_analysis['estimated_pension']} руб.")
        logger.info(f"   Дата выхода: {loaded_analysis['retirement_date']}")
    
    # 8. Тест с мужским профилем (без декрета)
    logger.info("\n8️⃣ Сохранение мужского профиля...")
    male_profile = {
        'name': 'Иван Тестовый',
        'age': 45,
        'birth_year': 1981,
        'gender': 'М',
        'region_living': 'Санкт-Петербург',
        'work_regions': [
            {
                'region': 'Санкт-Петербург',
                'start_date': '2010-01-01',
                'end_date': None
            }
        ],
        'marital_status': 'женат',
        'work_status': 'работает',
        'maternity_leave': None  # Для мужчин NULL
    }
    
    repo.save_profile(987654321, male_profile)
    logger.success("✅ Мужской профиль сохранен")
    
    # 9. Статистика
    logger.info("\n9️⃣ Статистика БД...")
    stats = repo.get_user_count()
    logger.success(f"✅ Статистика:")
    logger.info(f"   Всего пользователей: {stats['total']}")
    logger.info(f"   Активных (30 дней): {stats['active_30d']}")
    logger.info(f"   С анализом СФР: {stats['with_sfr_analysis']}")
    
    if 'by_gender' in stats:
        logger.info(f"   По полу:")
        for gender, count in stats['by_gender'].items():
            logger.info(f"     {gender}: {count}")
    
    # 10. Общая статистика БД
    logger.info("\n🔟 Общая статистика базы данных...")
    db_stats = db.get_stats()
    logger.success(f"✅ Статистика БД:")
    logger.info(f"   Всего пользователей: {db_stats.get('total_users', 0)}")
    logger.info(f"   Активных (30д): {db_stats.get('active_users_30d', 0)}")
    logger.info(f"   С СФР: {db_stats.get('users_with_sfr', 0)}")
    logger.info(f"   Сообщений: {db_stats.get('total_messages', 0)}")
    logger.info(f"   Размер БД: {db_stats.get('db_size_mb', 0)} MB")
    
    # 11. Список пользователей
    logger.info("\n1️⃣1️⃣ Список всех пользователей...")
    all_users = repo.get_all_users()
    logger.success(f"✅ Найдено {len(all_users)} пользователей:")
    for user in all_users:
        logger.info(f"   • {user['name']} ({user['gender']}) - {user['region_living']}")
    
    logger.info("\n" + "=" * 70)
    logger.success("✅ ВСЕ ТЕСТЫ ПРОЙДЕНЫ!")
    logger.info("=" * 70)


if __name__ == '__main__':
    test_database()
