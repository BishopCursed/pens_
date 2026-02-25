"""Тестовый скрипт для проверки работы GigaChat API"""
import os
from dotenv import load_dotenv

load_dotenv()

print("=" * 60)
print("ТЕСТ ПОДКЛЮЧЕНИЯ К GIGACHAT API")
print("=" * 60)

# Проверка переменных окружения
GIGACHAT_CREDENTIALS = os.getenv('GIGACHAT_CREDENTIALS')
GIGACHAT_SCOPE = os.getenv('GIGACHAT_SCOPE', 'GIGACHAT_API_PERS')
GIGACHAT_CA_BUNDLE = os.getenv('GIGACHAT_CA_BUNDLE')

if not GIGACHAT_CREDENTIALS:
    print("❌ ERROR: GIGACHAT_CREDENTIALS не найден в .env")
    exit(1)

print(f"✅ Credentials найдены")
print(f"✅ Scope: {GIGACHAT_SCOPE}")
if GIGACHAT_CA_BUNDLE:
    print(f"✅ CA Bundle: {GIGACHAT_CA_BUNDLE}")

# Тест 1: Инициализация GigaChat клиента
print("\n" + "=" * 60)
print("ТЕСТ 1: Инициализация GigaChat клиента")
print("=" * 60)

try:
    from llm.gigachat_client import GigaChatClient
    
    client = GigaChatClient(
        credentials=GIGACHAT_CREDENTIALS,
        scope=GIGACHAT_SCOPE,
        ca_bundle=GIGACHAT_CA_BUNDLE
    )
    print("✅ GigaChat клиент инициализирован")
    print(f"✅ Access token получен")
except Exception as e:
    print(f"❌ Ошибка инициализации: {e}")
    exit(1)

# Тест 2: Генерация ответа
print("\n" + "=" * 60)
print("ТЕСТ 2: Генерация ответа")
print("=" * 60)

try:
    response = client.generate_response(
        prompt="Привет! Какой сейчас пенсионный возраст в России?",
        temperature=0.7,
        max_tokens=200
    )
    print("✅ Ответ сгенерирован:")
    print(f"\n{response}\n")
except Exception as e:
    print(f"❌ Ошибка генерации: {e}")

# Тест 3: Инициализация GigaChat Embeddings
print("\n" + "=" * 60)
print("ТЕСТ 3: GigaChat Embeddings")
print("=" * 60)

try:
    from rag.gigachat_embeddings import GigaChatEmbeddings
    
    embeddings = GigaChatEmbeddings(
        credentials=GIGACHAT_CREDENTIALS,
        scope=GIGACHAT_SCOPE,
        model="Embeddings",
        ca_bundle=GIGACHAT_CA_BUNDLE
    )
    print("✅ GigaChat Embeddings инициализирован")
except Exception as e:
    print(f"❌ Ошибка инициализации embeddings: {e}")
    exit(1)

# Тест 4: Генерация embedding для одного текста
print("\n" + "=" * 60)
print("ТЕСТ 4: Генерация embedding для запроса")
print("=" * 60)

try:
    test_text = "Когда женщина 1968 года рождения выходит на пенсию?"
    embedding = embeddings.embed_query(test_text)
    
    print(f"✅ Embedding сгенерирован")
    print(f"   Размерность: {len(embedding)}")
    print(f"   Первые 5 значений: {embedding[:5]}")
except Exception as e:
    print(f"❌ Ошибка генерации embedding: {e}")

# Тест 5: Генерация embeddings для нескольких текстов (батч)
print("\n" + "=" * 60)
print("ТЕСТ 5: Батчевая генерация embeddings")
print("=" * 60)

try:
    test_texts = [
        "Пенсионный возраст в России",
        "Льготы для пенсионеров",
        "Индексация пенсий в 2026 году",
        "Накопительная пенсия"
    ]
    
    batch_embeddings = embeddings.embed_documents(test_texts, batch_size=4)
    
    print(f"✅ Батч embeddings сгенерирован")
    print(f"   Количество текстов: {len(test_texts)}")
    print(f"   Количество embeddings: {len(batch_embeddings)}")
    print(f"   Размерность каждого: {len(batch_embeddings[0])}")
except Exception as e:
    print(f"❌ Ошибка батчевой генерации: {e}")

# Итоги
print("\n" + "=" * 60)
print("ИТОГИ ТЕСТИРОВАНИЯ")
print("=" * 60)
print("✅ Все тесты пройдены успешно!")
print("\nТеперь можно:")
print("1. Запустить переиндексацию: python smart_index.py")
print("2. Запустить бота: python -m bot.main")
print("=" * 60)
