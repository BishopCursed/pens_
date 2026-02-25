"""
Демонстрация полного FLOW работы с выпиской СФР в боте

Показывает:
1. Что увидит пользователь когда загрузит выписку
2. Как бот анализирует выписку
3. Какие данные сохраняются в БД
4. Какие рекомендации получает пользователь
"""
from bot.handlers.sfr_analyzer import SFRAnalyzer
from db.database import Database
from db.user_repository import UserRepository
from loguru import logger
import json
import sys

# Настройка логирования
logger.remove()
logger.add(sys.stderr, level="INFO")


def print_section(title: str):
    """Печать заголовка секции"""
    print("\n" + "=" * 80)
    print(f"  {title}")
    print("=" * 80 + "\n")


def simulate_user_flow():
    """Симуляция взаимодействия пользователя с ботом"""
    
    print_section("🤖 ДЕМОНСТРАЦИЯ: АНАЛИЗ ВЫПИСКИ СФР В TELEGRAM БОТЕ")
    
    # Шаг 1: Пользователь отправляет PDF файл
    print("👤 ПОЛЬЗОВАТЕЛЬ:")
    print("   [Отправил PDF файл выписки СФР в чат]")
    print()
    
    input("Нажмите Enter чтобы увидеть что происходит в боте... ")
    
    # Шаг 2: Бот получает файл и начинает анализ
    print_section("🔄 ШАГ 1: БОТ ПОЛУЧАЕТ ФАЙЛ")
    
    print("🤖 БОТ:")
    print("   ⏳ Получил файл выписки...")
    print("   📄 Начинаю анализ...")
    print()
    
    pdf_path = r"C:\Users\BishopCursed\Downloads\Telegram Desktop\Извещение_о_состоянии_индивидуального_лицевого_счета_застрахованного.pdf"
    
    try:
        analyzer = SFRAnalyzer(pdf_path)
        data = analyzer.analyze()
        
        print("   ✅ Анализ завершен!")
        print()
        
        input("Нажмите Enter чтобы увидеть что получил пользователь... ")
        
        # Шаг 3: Бот отправляет результат пользователю
        print_section("📱 ШАГ 2: СООБЩЕНИЕ ПОЛЬЗОВАТЕЛЮ")
        
        print("🤖 БОТ отправляет:")
        print("-" * 80)
        summary = analyzer.get_summary_text()
        print(summary)
        print("-" * 80)
        print()
        
        # Кнопки для дальнейших действий
        print("Кнопки:")
        print("  [📊 Рассчитать будущую пенсию]")
        print("  [💡 Получить рекомендации]")
        print("  [📞 Записаться на консультацию]")
        print("  [✅ Понятно, спасибо]")
        print()
        
        input("Нажмите Enter чтобы увидеть что сохраняется в БД... ")
        
        # Шаг 4: Сохранение в БД
        print_section("💾 ШАГ 3: СОХРАНЕНИЕ В БАЗУ ДАННЫХ")
        
        print("🤖 БОТ сохраняет в таблицу user_data (столбец sfr_analysis):")
        print("-" * 80)
        
        personal = data['personal_info']
        pension = data['pension_info']
        
        db_data = {
            'upload_date': data['upload_date'],
            'full_name': personal.get('full_name'),
            'birth_year': personal.get('birth_year'),
            'age': personal.get('age'),
            'snils': personal.get('snils'),
            'ipk_total': pension.get('ipk_total'),
            'stazh_years': pension.get('stazh_years'),
            'stazh_months': pension.get('stazh_months'),
            'stazh_days': pension.get('stazh_days'),
            'pension_savings': pension.get('pension_savings'),
            'employers_count': len(data['work_history']),
            'has_warnings': len(data['warnings']) > 0,
            'warnings': data['warnings'],
            'recommendations': data['recommendations']
        }
        
        print(json.dumps(db_data, indent=2, ensure_ascii=False))
        print()
        
        input("Нажмите Enter чтобы увидеть интеграцию с профилем... ")
        
        # Шаг 5: Автозаполнение профиля
        print_section("🔄 ШАГ 4: АВТОЗАПОЛНЕНИЕ ПРОФИЛЯ ПОЛЬЗОВАТЕЛЯ")
        
        print("🤖 БОТ обновляет профиль пользователя:")
        print("-" * 80)
        print(f"  • Год рождения: {personal.get('birth_year')} (из выписки)")
        print(f"  • Возраст: {personal.get('age')} лет")
        
        if pension.get('stazh_years'):
            print(f"  • Трудовой стаж: {pension.get('stazh_years')} лет")
        
        print()
        print("✅ Теперь бот может давать персонализированные ответы!")
        print()
        
        input("Нажмите Enter чтобы увидеть пример персонализированного ответа... ")
        
        # Шаг 6: Персонализированный ответ
        print_section("💬 ШАГ 5: ПЕРСОНАЛИЗИРОВАННЫЙ ОТВЕТ")
        
        print("👤 ПОЛЬЗОВАТЕЛЬ:")
        print("   Когда мне на пенсию?")
        print()
        
        print("🤖 БОТ (с учетом данных выписки):")
        print("-" * 80)
        
        age = personal.get('age', 0)
        stazh = pension.get('stazh_years', 0)
        ipk = pension.get('ipk_total', 0)
        
        if age >= 60:
            print(f"✅ {personal.get('full_name', 'Вы')}, вы уже достигли пенсионного возраста!")
            print(f"   Ваш возраст: {age} лет")
            print(f"   Трудовой стаж: {stazh} лет (минимум 15 лет ✅)")
            print(f"   Пенсионные баллы: {ipk} (минимум 30 баллов ✅)")
            print()
            print("💡 Вы можете подать заявление на назначение пенсии прямо сейчас!")
            print()
            print("Кнопки:")
            print("  [📋 Инструкция по оформлению]")
            print("  [📞 Записаться на консультацию]")
        else:
            years_left = 60 - age
            print(f"📅 {personal.get('full_name', 'Вам')}, до пенсионного возраста осталось {years_left} лет")
            print(f"   Ваш возраст: {age} лет")
            print(f"   Выход на пенсию: в {2025 + years_left} году")
            print()
            print(f"✅ Ваш текущий стаж: {stazh} лет")
            print(f"✅ Пенсионные баллы: {ipk}")
            print()
            print("💡 Продолжайте работать официально, чтобы накапливать баллы!")
        
        print("-" * 80)
        print()
        
        input("Нажмите Enter чтобы увидеть сценарий проблемы... ")
        
        # Шаг 7: Сценарий с проблемой
        if data['warnings']:
            print_section("⚠️ ШАГ 6: ОБНАРУЖЕНА ПРОБЛЕМА")
            
            print("🤖 БОТ обнаружил проблему в выписке:")
            print("-" * 80)
            for warn in data['warnings']:
                print(f"  {warn}")
            print()
            print("💡 Рекомендую:")
            print("  • Проверить данные у работодателей")
            print("  • Запросить справку 2-НДФЛ за спорные периоды")
            print("  • Записаться на консультацию для разъяснения")
            print()
            print("Кнопки:")
            print("  [📞 Записаться на консультацию]")
            print("  [📋 Что делать?]")
            print("  [✅ Понятно]")
            print("-" * 80)
            print()
        
        # Итоговая статистика
        print_section("📊 ИТОГОВАЯ СТАТИСТИКА")
        
        print("Что было сделано:")
        print(f"  ✅ Проанализирован PDF файл выписки СФР")
        print(f"  ✅ Извлечено {len(data['personal_info'])} параметров личных данных")
        print(f"  ✅ Извлечено {len(data['pension_info'])} пенсионных показателей")
        print(f"  ✅ Найдено {len(data['work_history'])} записей о работодателях")
        print(f"  ✅ Сгенерировано {len(data['recommendations'])} рекомендаций")
        print(f"  ✅ Обнаружено {len(data['warnings'])} предупреждений")
        print(f"  ✅ Данные сохранены в БД")
        print(f"  ✅ Профиль пользователя обновлен")
        print()
        
        print("=" * 80)
        print("🎉 ДЕМОНСТРАЦИЯ ЗАВЕРШЕНА!")
        print("=" * 80)
        
    except FileNotFoundError:
        print(f"\n❌ Ошибка: Файл не найден")
        print(f"   Путь: {pdf_path}")
        print(f"   Убедитесь что файл существует")
    except Exception as e:
        print(f"\n❌ Ошибка: {e}")
        logger.exception("Детали:")


def main():
    """Главная функция"""
    simulate_user_flow()


if __name__ == '__main__':
    main()
