# Пенсионный Чат-Бот с RAG

Telegram бот-помощник по пенсионным вопросам в России с использованием RAG (Retrieval-Augmented Generation).

## Возможности

- 💬 Ответы на вопросы о пенсиях на основе актуальной информации
- 📊 Интеграция с ботом-анализатором выписок из пенсионного счета
- 🧬 Тест на продолжительность жизни с рекомендациями по накоплению
- 🤖 Использование локальной LLM (Ollama qwen3:14b)
- 🔍 RAG система на базе ChromaDB

## Установка

### 1. Установите зависимости

```bash
pip install -r requirements.txt
```

### 2. Установите Ollama

Скачайте и установите Ollama с [официального сайта](https://ollama.ai/)

### 3. Скачайте модели Ollama

```bash
ollama pull qwen3:14b
ollama pull nomic-embed-text
```

### 4. Настройте переменные окружения

Скопируйте `.env.example` в `.env` и заполните значения:

```bash
cp .env.example .env
```

Обязательно укажите:
- `TELEGRAM_BOT_TOKEN` - токен вашего Telegram бота
- `PENSION_API_TOKEN` - токен API my-pension.ru

### 5. Индексируйте данные в RAG

```bash
python -m rag.indexer
```

### 6. Запустите бота

```bash
python -m bot.main
```

## Структура проекта

```
penschat/
├── bot/                    # Telegram бот
│   ├── handlers/          # Обработчики команд
│   ├── config.py          # Конфигурация
│   └── main.py            # Главный файл
├── rag/                   # RAG система
│   ├── document_loader.py # Загрузка документов
│   ├── api_parser.py      # Парсинг API
│   ├── embeddings.py      # Генерация embeddings
│   ├── vector_store.py    # Работа с ChromaDB
│   └── retriever.py       # Поиск документов
├── llm/                   # LLM клиент
│   └── ollama_client.py   # Ollama клиент
├── data/                  # Исходные данные (markdown)
└── chroma_db/            # База векторов
```

## Использование

### Команды бота

- `/start` - Начать работу
- `/help` - Справка
- `/ask` - Задать вопрос о пенсии
- `/analyze` - Загрузить выписку для анализа
- `/lifetest` - Пройти тест на продолжительность жизни
- `/reset` - Сбросить контекст диалога

## Технологии

- Python 3.10+
- python-telegram-bot
- ChromaDB
- Ollama (qwen3:14b, nomic-embed-text)
- LangChain
- FastAPI

## Лицензия

MIT
