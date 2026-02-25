# PensChat — Telegram-бот с RAG по пенсионным вопросам

Telegram-бот-помощник по пенсионным вопросам в России. Использует RAG (Retrieval-Augmented Generation) на базе **GigaChat** (LLM + эмбеддинги) и **FAISS** (векторное хранилище).

## Возможности

- **Сценарий 1 — Общие вопросы:** ответы о пенсиях на основе базы знаний (RAG) с автоматическим определением, нужен ли поиск по документам.
- **Сценарий 2 — Персональная консультация:** анализ с учётом профиля пользователя (стаж, ИПК, льготы) и контекста из RAG.
- **Сценарий 3 — Анализ выписки СФР:** загрузка PDF-выписки из пенсионного счёта, парсинг и генерация отчёта с рекомендациями.
- **Тест продолжительности жизни** с рекомендациями по накопительной стратегии.
- **Интеграция с API my-pension.ru** для получения персональных данных.

## Технологии

| Компонент | Стек |
|---|---|
| LLM | GigaChat (Сбер) |
| Эмбеддинги | GigaChat Embeddings |
| Векторное хранилище | FAISS |
| Бот | python-telegram-bot 20.7 |
| PDF-парсинг | PyMuPDF |
| Конфигурация | Pydantic Settings + `.env` |
| БД профилей | SQLite |

## Структура проекта

```
penschat/
├── bot/                          # Telegram-бот
│   ├── main.py                   # Точка входа: инициализация RAG, регистрация хендлеров
│   ├── config.py                 # Pydantic Settings (все переменные окружения)
│   └── handlers/                 # Обработчики
│       ├── message_router.py     # Маршрутизация входящих сообщений по сценариям
│       ├── state_machine.py      # Управление состоянием диалога
│       ├── scenario_general.py   # Сценарий 1: общие вопросы + RAG
│       ├── scenario_personal.py  # Сценарий 2: персональная консультация + RAG
│       ├── scenario_consultation.py  # Сценарий 3: консультация
│       ├── document_handler.py   # Загрузка и обработка PDF-выписок
│       ├── analyzer.py           # Анализатор выписок
│       ├── sfr_gigachat_analyzer.py  # Анализ выписок через GigaChat
│       ├── profile_fill.py       # Сбор профиля пользователя
│       ├── life_test.py          # Тест продолжительности жизни
│       ├── html_generator.py     # Генерация HTML-отчётов
│       └── start.py              # /start, /help, /reset
│
├── rag/                          # RAG-система (переиспользуемое ядро)
│   ├── vector_store.py           # FAISS: индексация, поиск, persist/load
│   ├── retriever.py              # PensionRetriever: retrieve_and_format
│   ├── gigachat_embeddings.py    # Эмбеддинги через GigaChat API
│   ├── document_loader.py        # Загрузка markdown/HTML документов
│   ├── smart_chunker.py          # Умное разбиение на чанки
│   ├── api_parser.py             # Парсинг данных из API
│   ├── html_parser.py            # Парсинг HTML-страниц
│   ├── index_manager.py          # Управление индексами
│   └── vision_filter.py          # Фильтрация визуального контента
│
├── llm/                          # LLM-клиент
│   └── gigachat_client.py        # PensionAssistant: retriever + GigaChat → ответ с контекстом
│
├── analyzer/                     # Анализатор документов
│   ├── pension_analyzer.py       # Анализ пенсионных данных
│   ├── pdf_extractor.py          # Извлечение данных из PDF
│   ├── report_generator.py       # Генерация отчётов
│   └── rag_knowledge.py          # Интеграция с RAG для анализа
│
├── db/                           # База данных профилей
│   ├── database.py               # Подключение и миграции
│   ├── user_repository.py        # CRUD для профилей пользователей
│   └── schema.sql                # Схема таблиц
│
├── data/                         # Исходные данные для RAG (markdown, JSON)
├── serts/                        # SSL-сертификаты для GigaChat API
├── requirements.txt              # Зависимости Python
├── .env.example                  # Шаблон переменных окружения
└── .gitignore
```

## Установка и запуск

### 1. Зависимости

```bash
pip install -r requirements.txt
```

### 2. Переменные окружения

```bash
cp .env.example .env
```

Заполните обязательные поля:
- `TELEGRAM_BOT_TOKEN` — токен Telegram-бота (получить у [@BotFather](https://t.me/BotFather))
- `PENSION_API_TOKEN` — токен API my-pension.ru
- `GIGACHAT_CREDENTIALS` — авторизационные данные GigaChat (или пара `GIGACHAT_CLIENT_ID` + `GIGACHAT_CLIENT_SECRET`)

### 3. SSL-сертификаты (при необходимости)

Если GigaChat API требует кастомный CA-бандл, укажите путь в `GIGACHAT_CA_BUNDLE` (файл уже есть в `serts/ca_bundle.pem`).

### 4. Индексация данных в RAG

```bash
python -m rag.index_manager
```

### 5. Инициализация БД

```bash
python init_database.py
```

### 6. Запуск бота

```bash
python -m bot.main
```

## Применимость для ядра расчёта

### Что можно переиспользовать

Ключевая ценность — **пайплайн RAG**, который полностью отделён от Telegram-бота и может быть вызван из любого сервиса:

1. **Загрузка и чанкинг документов** (`rag/document_loader.py`, `rag/smart_chunker.py`) — обработка markdown, HTML, API-данных; умное разбиение с учётом структуры документа.
2. **Эмбеддинги** (`rag/gigachat_embeddings.py`) — генерация векторных представлений через GigaChat API с батчингом.
3. **Векторное хранилище** (`rag/vector_store.py`) — FAISS-индекс с persist/load, поиск по косинусному сходству.
4. **Retriever** (`rag/retriever.py`) — `PensionRetriever.retrieve_and_format(question)` возвращает отформатированный контекст из базы знаний.
5. **LLM с контекстом** (`llm/gigachat_client.py`) — `PensionAssistant.answer_question(question)` объединяет retriever + GigaChat для генерации ответа.

### Где лежит ключевой код

| Задача | Модуль | Класс/функция |
|---|---|---|
| Поиск по базе знаний | `rag/retriever.py` | `PensionRetriever.retrieve_and_format()` |
| Хранение и индексация | `rag/vector_store.py` | `VectorStore` |
| Эмбеддинги | `rag/gigachat_embeddings.py` | `GigaChatEmbeddings` |
| Ответ с контекстом | `llm/gigachat_client.py` | `PensionAssistant.answer_question()` |
| Анализ выписок | `analyzer/pension_analyzer.py` | `PensionAnalyzer` |

### Как интегрировать

Бот — лишь один из потребителей RAG-ядра. Те же компоненты можно вызвать напрямую из API или сервиса расчётов:

```python
from rag.vector_store import VectorStore
from rag.retriever import PensionRetriever
from rag.gigachat_embeddings import GigaChatEmbeddings
from llm.gigachat_client import PensionAssistant

embeddings = GigaChatEmbeddings(credentials="...")
store = VectorStore(embeddings=embeddings, persist_dir="./faiss_db")
retriever = PensionRetriever(vector_store=store)
assistant = PensionAssistant(retriever=retriever)

answer = assistant.answer_question("Как рассчитать страховую пенсию?")
```

## Команды бота

| Команда | Описание |
|---|---|
| `/start` | Начало работы, выбор сценария |
| `/help` | Справка |
| `/reset` | Сброс контекста диалога |
| `/clear_all` | Полная очистка данных |

## Лицензия

MIT
