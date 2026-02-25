"""Тестирование анализатора выписки СФР через GigaChat"""
from bot.handlers.sfr_gigachat_analyzer import SFRGigaChatAnalyzer
from llm.gigachat_client import GigaChatClient
from bot.config import settings
from loguru import logger
import json
import sys

# Настройка логирования
logger.remove()
logger.add(sys.stderr, level="INFO")


def main():
    """Тестирование GigaChat анализатора"""
    
    import sys
    if sys.platform == 'win32':
        import codecs
        sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    
    print("=" * 80)
    print("ТЕСТИРОВАНИЕ АНАЛИЗАТОРА ВЫПИСКИ СФР ЧЕРЕЗ GIGACHAT")
    print("=" * 80)
    print()
    
    # Путь к выписке
    pdf_path = r"C:\Users\BishopCursed\Downloads\Telegram Desktop\Извещение_о_состоянии_индивидуального_лицевого_счета_застрахованного.pdf"
    
    print(f"📄 Файл: {pdf_path}")
    print()
    
    try:
        # Инициализация GigaChat клиента
        print("⏳ Инициализация GigaChat...")
        gigachat = GigaChatClient(
            credentials=settings.gigachat_credentials,
            scope=settings.gigachat_scope,
            model=settings.gigachat_model,
            ca_bundle=settings.gigachat_ca_bundle
        )
        print("✅ GigaChat инициализирован")
        print()
        
        # Создание анализатора
        print("⏳ Извлечение текста из PDF...")
        analyzer = SFRGigaChatAnalyzer(pdf_path, gigachat)
        print(f"✅ Извлечено {len(analyzer.text)} символов")
        print()
        
        # Анализ через GigaChat
        print("🤖 Отправка в GigaChat для анализа...")
        print("   Это может занять 10-30 секунд...")
        print()
        
        data = analyzer.analyze()
        
        if not data.get('success'):
            print(f"❌ Ошибка: {data.get('error')}")
            return
        
        print("✅ Анализ завершен!")
        print()
        
        # Результаты
        print("=" * 80)
        print("РЕЗУЛЬТАТЫ АНАЛИЗА")
        print("=" * 80)
        print()
        
        # 1. Личные данные
        personal = data.get('personal_info', {})
        print("👤 ЛИЧНЫЕ ДАННЫЕ:")
        print("-" * 80)
        print(f"  ФИО: {personal.get('full_name', 'Не указано')}")
        print(f"  Дата рождения: {personal.get('birth_date', 'Не указано')}")
        print(f"  Возраст: {personal.get('age', 'Не указан')} лет")
        print(f"  СНИЛС: {personal.get('snils', 'Не указан')}")
        print()
        
        # 2. Пенсионные показатели
        pension = data.get('pension_info', {})
        print("📊 ПЕНСИОННЫЕ ПОКАЗАТЕЛИ:")
        print("-" * 80)
        print(f"  ИПК (баллы): {pension.get('ipk_total', 'Не указано')}")
        print(f"  Стаж: {pension.get('stazh_total', 'Не указано')}")
        if pension.get('pension_savings'):
            print(f"  Накопления: {pension['pension_savings']:,.2f} ₽")
        print()
        
        # 3. Работодатели
        work_history = data.get('work_history', [])
        print(f"💼 РАБОТОДАТЕЛИ (найдено {len(work_history)}):")
        print("-" * 80)
        for i, emp in enumerate(work_history[:5], 1):
            print(f"  {i}. {emp.get('employer', 'Не указано')}")
            print(f"     {emp.get('start_date', '?')} — {emp.get('end_date', '?')}")
        print()
        
        # 4. Резюме
        summary = data.get('summary', '')
        print("📝 РЕЗЮМЕ:")
        print("-" * 80)
        print(f"  {summary}")
        print()
        
        # 5. Предупреждения
        warnings = data.get('warnings', [])
        if warnings:
            print("⚠️ ПРЕДУПРЕЖДЕНИЯ:")
            print("-" * 80)
            for warn in warnings:
                print(f"  • {warn}")
            print()
        
        # 6. Что увидит пользователь
        print("=" * 80)
        print("ЧТО УВИДИТ ПОЛЬЗОВАТЕЛЬ В TELEGRAM:")
        print("=" * 80)
        print()
        
        formatted = analyzer.format_for_user(data)
        print(formatted)
        print()
        
        # 7. Данные для БД
        print("=" * 80)
        print("ДАННЫЕ ДЛЯ СОХРАНЕНИЯ В БД:")
        print("=" * 80)
        print()
        
        # user_profiles
        profile_data = analyzer.get_profile_data_for_db(data)
        print("📋 user_profiles (автозаполнение):")
        print(json.dumps(profile_data, indent=2, ensure_ascii=False))
        print()
        
        # user_data.sfr_analysis
        user_data = analyzer.get_user_data_for_db(data)
        print("💾 user_data.sfr_analysis:")
        print(json.dumps(user_data, indent=2, ensure_ascii=False))
        print()
        
        print("=" * 80)
        print("✅ ТЕСТИРОВАНИЕ ЗАВЕРШЕНО УСПЕШНО!")
        print("=" * 80)
        
    except FileNotFoundError:
        print(f"❌ Файл не найден: {pdf_path}")
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        logger.exception("Детали:")


if __name__ == '__main__':
    main()
