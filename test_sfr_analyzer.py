"""Тестовый скрипт для проверки анализатора выписки СФР"""
from bot.handlers.sfr_analyzer import SFRAnalyzer
from loguru import logger
import json
import sys

# Настройка логирования
logger.remove()
logger.add(sys.stderr, level="INFO")


def main():
    """Тестирование анализатора выписки"""
    
    import sys
    if sys.platform == 'win32':
        import codecs
        sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    
    print("=" * 80)
    print("ТЕСТИРОВАНИЕ АНАЛИЗАТОРА ВЫПИСКИ СФР")
    print("=" * 80)
    print()
    
    # Путь к тестовой выписке
    pdf_path = r"C:\Users\BishopCursed\Downloads\Telegram Desktop\Извещение_о_состоянии_индивидуального_лицевого_счета_застрахованного.pdf"
    
    print(f"📄 Анализируем файл: {pdf_path}")
    print()
    
    try:
        # Создаем анализатор
        analyzer = SFRAnalyzer(pdf_path)
        
        # Получаем полный анализ
        print("⏳ Извлекаем данные из PDF...")
        data = analyzer.analyze()
        
        print()
        print("=" * 80)
        print("📊 РЕЗУЛЬТАТЫ АНАЛИЗА")
        print("=" * 80)
        print()
        
        # 1. Личные данные
        print("👤 ЛИЧНЫЕ ДАННЫЕ:")
        print("-" * 80)
        personal = data['personal_info']
        print(f"  ФИО: {personal.get('full_name', 'Не указано')}")
        print(f"  Дата рождения: {personal.get('birth_date', 'Не указано')}")
        print(f"  Возраст: {personal.get('age', 'Не указан')} лет")
        print(f"  СНИЛС: {personal.get('snils', 'Не указан')}")
        print()
        
        # 2. Пенсионная информация
        print("📊 ПЕНСИОННЫЕ ПОКАЗАТЕЛИ:")
        print("-" * 80)
        pension = data['pension_info']
        print(f"  Пенсионные баллы (ИПК): {pension.get('ipk_total', 'Не указано')}")
        print(f"  Трудовой стаж: {pension.get('stazh_total', 'Не указано')}")
        
        if 'pension_savings' in pension:
            print(f"  Пенсионные накопления: {pension['pension_savings']:,.2f} ₽")
        
        print()
        
        # 3. История работодателей
        print("💼 ИСТОРИЯ РАБОТОДАТЕЛЕЙ (последние 10):")
        print("-" * 80)
        for i, employer in enumerate(data['work_history'][:10], 1):
            print(f"  {i}. {employer['name']}")
            print(f"     Период: {employer['start_date']} — {employer['end_date']}")
        print()
        
        # 4. Рекомендации
        print("💡 РЕКОМЕНДАЦИИ:")
        print("-" * 80)
        for rec in data['recommendations']:
            print(f"  {rec}")
        print()
        
        # 5. Предупреждения
        if data['warnings']:
            print("⚠️ ВАЖНАЯ ИНФОРМАЦИЯ:")
            print("-" * 80)
            for warn in data['warnings']:
                print(f"  {warn}")
            print()
        
        # 6. Текстовое резюме (как увидит пользователь в боте)
        print("=" * 80)
        print("📱 ЧТО УВИДИТ ПОЛЬЗОВАТЕЛЬ В TELEGRAM:")
        print("=" * 80)
        print()
        summary = analyzer.get_summary_text()
        print(summary)
        
        # 7. JSON для сохранения в БД
        print()
        print("=" * 80)
        print("💾 JSON ДЛЯ СОХРАНЕНИЯ В БД:")
        print("=" * 80)
        print()
        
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
            'notes': ', '.join(data['warnings']) if data['warnings'] else None
        }
        
        print(json.dumps(db_data, indent=2, ensure_ascii=False))
        
        print()
        print("=" * 80)
        print("✅ АНАЛИЗ ЗАВЕРШЕН УСПЕШНО!")
        print("=" * 80)
        
    except FileNotFoundError:
        print(f"❌ Ошибка: Файл не найден: {pdf_path}")
        print("   Убедитесь что файл существует по указанному пути")
    except Exception as e:
        print(f"❌ Ошибка при анализе: {e}")
        logger.exception("Детали ошибки:")


if __name__ == '__main__':
    main()
