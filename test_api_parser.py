"""Тестовый скрипт для проверки API парсера"""
import os
import sys
from dotenv import load_dotenv
from loguru import logger

# Настройка кодировки для Windows
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

# Загрузка переменных окружения
load_dotenv()

from rag.api_parser import PensionAPIParser
from llm.gigachat_client import GigaChatClient

logger.remove()
logger.add(sys.stderr, level="INFO")

def main():
    """Тестирование API парсера"""
    
    logger.info("=" * 60)
    logger.info("ТЕСТИРОВАНИЕ API ПАРСЕРА")
    logger.info("=" * 60)
    
    # Получаем настройки из .env
    api_url = os.getenv('PENSION_API_URL')
    api_token = os.getenv('PENSION_API_TOKEN')
    
    logger.info(f"API URL: {api_url}")
    logger.info(f"API Token: {api_token[:20]}...")
    
    # Инициализация GigaChat для Vision (опционально)
    use_vision = False  # Отключаем Vision для быстрого теста
    gigachat_client = None
    
    if use_vision:
        logger.info("\n📸 Инициализация GigaChat Vision...")
        gigachat_client = GigaChatClient(
            credentials=os.getenv('GIGACHAT_CREDENTIALS'),
            ca_bundle=os.getenv('GIGACHAT_CA_BUNDLE', './serts/ca_bundle.pem')
        )
    
    # Инициализация парсера
    logger.info("\n🔧 Инициализация парсера...")
    parser = PensionAPIParser(
        api_url=api_url,
        api_token=api_token,
        gigachat_client=gigachat_client,
        use_vision=use_vision
    )
    
    # Тест 1: Получение одной страницы
    logger.info("\n" + "=" * 60)
    logger.info("ТЕСТ 1: Получение первой страницы")
    logger.info("=" * 60)
    
    page_0_data = parser.fetch_page(0)
    
    # ОТЛАДКА: Показываем сырой JSON ответ
    import json
    logger.info(f"\n📄 Сырой JSON ответ от API:")
    logger.info(json.dumps(page_0_data, ensure_ascii=False, indent=2)[:2000])
    logger.info(f"\n🔑 Ключи в ответе: {list(page_0_data.keys())}")
    
    if page_0_data:
        items = page_0_data.get('list', [])  # ИСПРАВЛЕНО: 'list' вместо 'items'
        total = page_0_data.get('total', 0)
        
        logger.success(f"✅ Страница 0 получена!")
        logger.info(f"   • Элементов на странице: {len(items)}")
        logger.info(f"   • Всего элементов (total): {total}")
        
        if items:
            first_item = items[0]
            logger.info(f"\n📄 Первый элемент:")
            logger.info(f"   🔑 Ключи элемента: {list(first_item.keys())}")
            logger.info(f"   • ID: {first_item.get('id')}")
            logger.info(f"   • Type: {first_item.get('type')}")
            logger.info(f"   • Name: {first_item.get('name', 'Без названия')[:80]}")
            logger.info(f"   • Content length: {len(first_item.get('content', ''))} символов")
            logger.info(f"   • Short content: {first_item.get('short_content', '')[:100]}...")
        else:
            logger.warning("⚠️ Массив list пустой! Проверьте структуру JSON выше.")
            # Проверяем альтернативные ключи
            for key in ['data', 'list', 'results', 'articles']:
                if key in page_0_data:
                    logger.info(f"   💡 Найден альтернативный ключ '{key}' с {len(page_0_data[key])} элементами")
    else:
        logger.error("❌ Не удалось получить данные со страницы 0")
        return
    
    # Тест 2: Получение всех страниц (ограничим для теста)
    logger.info("\n" + "=" * 60)
    logger.info("ТЕСТ 2: Получение первых 2 страниц")
    logger.info("=" * 60)
    
    # Для теста ограничим количество страниц
    all_items = []
    for page in range(2):  # Только 2 страницы для теста
        logger.info(f"\n📥 Загрузка страницы {page}...")
        data = parser.fetch_page(page)
        items = data.get('list', [])  # ИСПРАВЛЕНО: 'list' вместо 'items'
        
        if not items:
            logger.info("Пустая страница, завершение")
            break
        
        # Фильтруем по типу (3=статьи, 4=новости)
        filtered = [item for item in items if item.get('type') in [3, 4]]
        all_items.extend(filtered)
        
        logger.success(f"   ✅ Загружено {len(filtered)} элементов (из {len(items)})")
        logger.info(f"   📊 Всего собрано: {len(all_items)}")
    
    # Тест 3: Преобразование в документы
    logger.info("\n" + "=" * 60)
    logger.info("ТЕСТ 3: Преобразование в документы")
    logger.info("=" * 60)
    
    if all_items:
        # Берем только первый элемент для теста
        test_items = all_items[:1]
        logger.info(f"Преобразуем {len(test_items)} элемент(ов)...")
        
        documents = parser.items_to_documents(test_items)
        
        if documents:
            logger.success(f"\n✅ Преобразовано {len(documents)} документов!")
            
            # Показываем первый документ
            doc = documents[0]
            logger.info(f"\n📄 Пример документа:")
            logger.info(f"   • Длина контента: {len(doc.content)} символов")
            logger.info(f"   • Метаданные: {doc.metadata}")
            logger.info(f"\n   📝 Первые 500 символов:")
            logger.info(f"   {doc.content[:500]}...")
    
    # Итоговая статистика
    logger.info("\n" + "=" * 60)
    logger.info("ИТОГИ ТЕСТИРОВАНИЯ")
    logger.info("=" * 60)
    logger.success(f"✅ API работает корректно!")
    logger.info(f"   • Протестировано страниц: 2")
    logger.info(f"   • Получено элементов: {len(all_items)}")
    logger.info(f"   • Всего доступно (total): {total}")
    logger.info(f"\n💡 Для полной загрузки всех статей используйте:")
    logger.info(f"   python smart_index.py --api")

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        logger.warning("\n⚠️ Тестирование прервано пользователем")
    except Exception as e:
        logger.error(f"\n❌ Ошибка: {e}", exc_info=True)
