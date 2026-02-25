"""
Умная индексация с GigaChat и HTML поддержкой

Новые возможности:
1. HTML парсер - сохранение структуры таблиц
2. SmartChunker - таблицы целиком, умное разбиение
3. VisionFilter - обработка base64 изображений
4. IndexManager - инкрементальное обновление + documents.json
5. Batch embeddings через GigaChat
6. API парсер - загрузка статей из my-pension.ru
7. Временные параметры - created_at/updated_at
"""

import os
import sys
import time
import argparse
import numpy as np
import faiss
import pickle
import uuid
import hashlib
import base64
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
from loguru import logger

# Фикс для Windows: устанавливаем UTF-8 для вывода
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

# Импортируем новые модули
from rag.html_parser import HTMLParser
from rag.smart_chunker import SmartChunker
from rag.vision_filter import VisionFilter
from rag.index_manager import IndexManager
from rag.api_parser import PensionAPIParser

load_dotenv()

# ============= ПАРСИНГ АРГУМЕНТОВ =============

parser = argparse.ArgumentParser(description='Умная индексация базы знаний')
parser.add_argument('--api', action='store_true', 
                    help='Загрузить статьи из API my-pension.ru перед индексацией')
parser.add_argument('--incremental', action='store_true',
                    help='Инкрементальная загрузка из API (только новые/обновлённые)')
parser.add_argument('--force', action='store_true',
                    help='Принудительная полная переиндексация')
args = parser.parse_args()

# Настройка логирования
logger.remove()
logger.add(sys.stderr, level="INFO")

print("\n" + "="*70)
print("🚀 УМНАЯ ИНДЕКСАЦИЯ С GIGACHAT 3.0 (HTML)")
print("="*70)
print("✨ Новые возможности:")
print("   • HTML парсер - сохранение структуры таблиц")
print("   • Таблицы сохраняются целиком (headers + rows + context)")
print("   • Base64 изображения обрабатываются через Vision")
print("   • Инкрементальное обновление (только изменённые файлы)")
print("   • Временные параметры (created_at/updated_at)")
print("   • Batch embeddings для ускорения")
print("   • Загрузка статей из API my-pension.ru (--api/--incremental)")
print("="*70 + "\n")

# ============= НАСТРОЙКИ =============

# Директории
DATA_DIR = Path(os.getenv('DATA_DIR', './data'))
FAISS_DIR = Path(os.getenv('FAISS_PERSIST_DIR', './faiss_db'))

# GigaChat
GIGACHAT_CREDENTIALS = os.getenv('GIGACHAT_CREDENTIALS')
GIGACHAT_SCOPE = os.getenv('GIGACHAT_SCOPE', 'GIGACHAT_API_PERS')
GIGACHAT_EMBEDDING_MODEL = os.getenv('GIGACHAT_EMBEDDING_MODEL', 'Embeddings')
GIGACHAT_CA_BUNDLE = os.getenv('GIGACHAT_CA_BUNDLE')

# Параметры индексации
CHUNK_SIZE = int(os.getenv('CHUNK_SIZE', 1200))
CHUNK_OVERLAP = int(os.getenv('CHUNK_OVERLAP', 200))
BATCH_SIZE = int(os.getenv('GIGACHAT_BATCH_SIZE', 2))  # Динамический размер батча

# Режимы
USE_VISION_FILTER = True  # Обрабатывать base64 изображения
USE_INCREMENTAL_UPDATE = True  # Инкрементальное обновление
FORCE_FULL_REINDEX = args.force  # Принудительная полная переиндексация

# API настройки
PENSION_API_URL = os.getenv('PENSION_API_URL')
PENSION_API_TOKEN = os.getenv('PENSION_API_TOKEN')
USE_API_PARSER = args.api  # Загружать статьи из API

logger.info(f"Конфигурация:")
logger.info(f"  • Data dir: {DATA_DIR}")
logger.info(f"  • FAISS dir: {FAISS_DIR}")
logger.info(f"  • Chunk size: {CHUNK_SIZE}")
logger.info(f"  • Vision filter: {'ON' if USE_VISION_FILTER else 'OFF'}")
logger.info(f"  • Incremental: {'ON' if USE_INCREMENTAL_UPDATE else 'OFF'}")
logger.info(f"  • API parser: {'ON' if USE_API_PARSER else 'OFF'}")
if USE_API_PARSER:
    logger.info(f"  • API URL: {PENSION_API_URL}")

# ============= ИНИЦИАЛИЗАЦИЯ КОМПОНЕНТОВ =============

# 1. GigaChat Embeddings
logger.info("\n📡 Инициализация GigaChat Embeddings...")
try:
    from rag.gigachat_embeddings import GigaChatEmbeddings
    
    embeddings_client = GigaChatEmbeddings(
        credentials=GIGACHAT_CREDENTIALS,
        scope=GIGACHAT_SCOPE,
        model=GIGACHAT_EMBEDDING_MODEL,
        ca_bundle=GIGACHAT_CA_BUNDLE
    )
    logger.success("✅ GigaChat Embeddings готов")
    if GIGACHAT_CA_BUNDLE:
        logger.info(f"   • SSL сертификаты: {GIGACHAT_CA_BUNDLE}")
except Exception as e:
    logger.error(f"❌ Ошибка инициализации GigaChat: {e}")
    sys.exit(1)

# 2. HTMLParser
logger.info("\n📄 Инициализация HTMLParser...")
html_parser = HTMLParser()
logger.success("✅ HTMLParser готов")
logger.info(f"   • Парсинг HTML файлов из p1-p23/")

# 3. SmartChunker
logger.info("\n📝 Инициализация SmartChunker...")
chunker = SmartChunker(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    min_table_rows=2
)
logger.success("✅ SmartChunker готов")
logger.info(f"   • Размер чанка: {CHUNK_SIZE} символов")
logger.info(f"   • Перекрытие: {CHUNK_OVERLAP} символов")

# 4. VisionFilter
logger.info("\n📸 Инициализация VisionFilter...")
vision_filter = VisionFilter(
    gigachat_client=None,  # TODO: интеграция с Vision API
    use_vision=False,  # Пока отключено, Vision API будет позже
    cache_descriptions=True
)
logger.success("✅ VisionFilter готов")

# 5. IndexManager
logger.info("\n🗂️  Инициализация IndexManager...")
index_manager = IndexManager(
    metadata_file=str(FAISS_DIR / 'index_metadata.json'),
    documents_file=str(FAISS_DIR / 'documents.json')
)
logger.success("✅ IndexManager готов")

# ============= ИНИЦИАЛИЗАЦИЯ GIGACHAT ДЛЯ VISION =============

logger.info("\n🤖 Инициализация GigaChat для Vision обработки...")
try:
    from llm.gigachat_client import GigaChatClient
    
    gigachat_client = GigaChatClient(
        credentials=GIGACHAT_CREDENTIALS,
        ca_bundle=GIGACHAT_CA_BUNDLE
    )
    logger.success("✅ GigaChat клиент инициализирован")
except Exception as e:
    logger.error(f"❌ Ошибка инициализации GigaChat: {e}")
    logger.warning("⚠️ Vision обработка будет недоступна")
    gigachat_client = None

# ============= ЗАГРУЗКА СТАТЕЙ ИЗ API (ОПЦИОНАЛЬНО) =============

if USE_API_PARSER:
    logger.info("\n" + "="*70)
    logger.info("📡 ЗАГРУЗКА СТАТЕЙ ИЗ API")
    logger.info("="*70)
    
    if not PENSION_API_URL or not PENSION_API_TOKEN:
        logger.error("❌ Не указаны PENSION_API_URL или PENSION_API_TOKEN в .env")
        sys.exit(1)
    
    if not gigachat_client:
        logger.error("❌ GigaChat клиент не инициализирован, API парсер недоступен")
        sys.exit(1)
    
    try:
        
        # Инициализация API парсера
        api_parser = PensionAPIParser(
            api_url=PENSION_API_URL,
            api_token=PENSION_API_TOKEN,
            gigachat_client=gigachat_client,
            use_vision=False  # Vision отключён для ускорения
        )
        
        # Загружаем статьи (инкрементально или все)
        if args.incremental:
            logger.info("\n🔄 Инкрементальная загрузка из API...")
            last_update = index_manager.get_last_api_update()
            logger.info(f"   • Последнее обновление: {last_update or 'никогда'}")
            all_items = api_parser.fetch_incremental(last_update_time=last_update)
        else:
            logger.info("\n🔄 Загрузка всех статей из API...")
            all_items = api_parser.fetch_all()
        
        logger.success(f"✅ Загружено {len(all_items)} элементов из API")
        
        if not all_items:
            logger.info("   • Новых статей нет, пропускаем")
        else:
            # Преобразуем в структурированные документы
            logger.info("\n📝 Преобразование в структурированные документы...")
            api_structured_docs = api_parser.items_to_documents(all_items)
            logger.success(f"✅ Преобразовано {len(api_structured_docs)} документов")
            
            # Сохраняем структурированные документы как JSON (для дальнейшей обработки)
            import json
            logger.info(f"\n💾 Сохранение структурированных документов...")
            DATA_DIR.mkdir(exist_ok=True)
            api_docs_path = DATA_DIR / 'api_documents.json'
            
            with open(api_docs_path, 'w', encoding='utf-8') as f:
                json.dump(api_structured_docs, f, ensure_ascii=False, indent=2)
            
            logger.success(f"✅ Сохранено в {api_docs_path}")
            
            # Обновляем timestamp последнего обновления из API
            if all_items:
                latest_update = max(
                    item.get('updated_at', item.get('created_at', ''))
                    for item in all_items
                )
                index_manager.set_last_api_update(latest_update)
        
        logger.info("="*70)
        
    except Exception as e:
        logger.error(f"❌ Ошибка загрузки из API: {e}", exc_info=True)
        logger.warning("⚠️ Продолжаем индексацию без статей из API")

# ============= ОПРЕДЕЛЕНИЕ ФАЙЛОВ ДЛЯ ИНДЕКСАЦИИ =============

logger.info(f"\n📂 Сканирование папок p1-p23 и API документов")

# Собираем все HTML файлы из папок p1, p2, ..., p23
html_files = []
workspace_root = Path(os.getcwd())

# Сканируем папки p1-p23
for i in range(1, 24):
    folder_path = workspace_root / f"p{i}"
    if folder_path.exists():
        html_files.extend(folder_path.glob('*.html'))

logger.info(f"   • Найдено {len(html_files)} HTML файлов в папках p1-p23")

# Добавляем API документы если есть
api_docs_path = DATA_DIR / 'api_documents.json'
if api_docs_path.exists():
    logger.info(f"   • Найден файл API документов: {api_docs_path}")

# Проверяем нужна ли полная переиндексация
if FORCE_FULL_REINDEX or index_manager.needs_full_reindex():
    logger.warning("⚠️  Требуется полная переиндексация")
    files_to_process = {
        'new': [str(f) for f in html_files],
        'modified': [],
        'unchanged': [],
        'deleted': []
    }
else:
    # Инкрементальное обновление
    # Проверяем каждый HTML файл по хешу
    new_files = []
    modified_files = []
    unchanged_files = []
    
    for html_file in html_files:
        file_hash = hashlib.md5(html_file.read_bytes()).hexdigest()
        if index_manager.needs_reindex(str(html_file), file_hash):
            if str(html_file) in index_manager.metadata.get('files', {}):
                modified_files.append(str(html_file))
            else:
                new_files.append(str(html_file))
        else:
            unchanged_files.append(str(html_file))
    
    files_to_process = {
        'new': new_files,
        'modified': modified_files,
        'unchanged': unchanged_files,
        'deleted': []
    }

# Статистика
total_to_process = len(files_to_process['new']) + len(files_to_process['modified'])
logger.info(f"\n📊 Статус файлов:")
logger.info(f"   • Новые: {len(files_to_process['new'])}")
logger.info(f"   • Изменённые: {len(files_to_process['modified'])}")
logger.info(f"   • Без изменений: {len(files_to_process['unchanged'])}")
logger.info(f"   • Удалённые: {len(files_to_process['deleted'])}")
logger.info(f"   • К обработке: {total_to_process}")

if total_to_process == 0 and len(files_to_process['deleted']) == 0:
    logger.success("\n✅ Индекс актуален! Обновление не требуется.")
    index_manager.print_statistics()
    sys.exit(0)

# ============= ОБРАБОТКА ДОКУМЕНТОВ =============

all_chunks = []
chunk_file_mapping = []  # Для связи chunk -> file
documents_for_store = []  # Полные документы для documents.json

logger.info(f"\n🔄 Обработка HTML документов...")

# 1. Обработка локальных HTML файлов
for file_path in files_to_process['new'] + files_to_process['modified']:
    file_path_obj = Path(file_path)
    file_name = file_path_obj.name
    logger.info(f"\n   📄 {file_name}")
    
    try:
        # Генерируем уникальный UUID для документа
        doc_uuid = str(uuid.uuid4())
        
        # Вычисляем хеш файла
        file_hash = hashlib.md5(file_path_obj.read_bytes()).hexdigest()
        
        # Парсим HTML → структурированный JSON
        structured_doc = html_parser.parse_file(file_path_obj)
        
        # Генерируем document_id из пути (например, "p1_index.html")
        document_id = f"{file_path_obj.parent.name}_{file_name}"
        
        # Умное разбиение на чанки (новый метод для HTML!)
        chunks = chunker.chunk_html_document(
            structured_doc=structured_doc,
            document_id=document_id,
            doc_uuid=doc_uuid
        )
        
        # Сохраняем чанки
        start_idx = len(all_chunks)
        all_chunks.extend(chunks)
        
        # Запоминаем какие чанки принадлежат этому файлу
        chunk_ids = list(range(start_idx, start_idx + len(chunks)))
        
        # Добавляем документ в базу документов
        documents_for_store.append({
            'doc_uuid': doc_uuid,
            'document_id': document_id,
            'structured_content': structured_doc,
            'source': str(file_path),
            'file_hash': file_hash,
            'chunk_ids': chunk_ids,
            'created_at': None,  # Локальные файлы - без временной метки
            'updated_at': None
        })
        
        chunk_file_mapping.append({
            'file': file_path,
            'doc_uuid': doc_uuid,
            'chunk_ids': chunk_ids,
            'chunk_count': len(chunks)
        })
        
        # Статистика
        tables_count = sum(1 for c in chunks if c['metadata'].get('has_table'))
        logger.success(f"      ✓ {len(chunks)} чанков ({tables_count} таблиц), UUID: {doc_uuid[:8]}...")
        
    except Exception as e:
        logger.error(f"      ✗ Ошибка: {e}", exc_info=True)
        continue

# 2. Обработка API документов (если есть)
if api_docs_path.exists():
    logger.info(f"\n   📡 Обработка API документов...")
    
    try:
        import json
        with open(api_docs_path, 'r', encoding='utf-8') as f:
            api_structured_docs = json.load(f)
        
        for i, structured_doc in enumerate(api_structured_docs, 1):
            try:
                # Генерируем UUID
                doc_uuid = str(uuid.uuid4())
                
                # Получаем метаданные из структурированного документа
                doc_metadata = structured_doc.get('metadata', {})
                item_id = doc_metadata.get('item_id', i)
                doc_type = doc_metadata.get('type', 'article')
                document_id = f"api_{doc_type}_{item_id}"
                
                # Умное разбиение на чанки
                chunks = chunker.chunk_html_document(
                    structured_doc=structured_doc,
                    document_id=document_id,
                    doc_uuid=doc_uuid
                )
                
                # Добавляем временные метки в метаданные чанков
                for chunk in chunks:
                    chunk['metadata']['created_at'] = doc_metadata.get('created_at')
                    chunk['metadata']['updated_at'] = doc_metadata.get('updated_at')
                
                # Сохраняем чанки
                start_idx = len(all_chunks)
                all_chunks.extend(chunks)
                chunk_ids = list(range(start_idx, start_idx + len(chunks)))
                
                # Добавляем документ
                documents_for_store.append({
                    'doc_uuid': doc_uuid,
                    'document_id': document_id,
                    'structured_content': structured_doc,
                    'source': 'api_my_pension',
                    'file_hash': hashlib.md5(str(structured_doc).encode()).hexdigest(),
                    'chunk_ids': chunk_ids,
                    'created_at': doc_metadata.get('created_at'),
                    'updated_at': doc_metadata.get('updated_at')
                })
                
                logger.info(f"      ✓ API документ {i}: {len(chunks)} чанков")
                
            except Exception as e:
                logger.error(f"      ✗ Ошибка API документа {i}: {e}")
                continue
        
        logger.success(f"✅ Обработано {len(api_structured_docs)} API документов")
        
    except Exception as e:
        logger.error(f"❌ Ошибка обработки API документов: {e}")

logger.info(f"\n✅ Обработка завершена")
logger.info(f"   • Файлов: {len(chunk_file_mapping)}")
logger.info(f"   • Документов: {len(documents_for_store)}")
logger.info(f"   • Всего чанков: {len(all_chunks)}")

if len(all_chunks) == 0:
    logger.error("❌ Нет чанков для индексации!")
    sys.exit(1)

# ============= ОБРАБОТКА VISION ТАБЛИЦ =============

# Фильтруем чанки с таблицами-изображениями
vision_chunks = [chunk for chunk in all_chunks if chunk['metadata'].get('needs_vision', False)]

if vision_chunks:
    logger.info(f"\n📷 ОБРАБОТКА ТАБЛИЦ С ИЗОБРАЖЕНИЯМИ ЧЕРЕЗ GIGACHAT VISION")
    logger.info(f"   • Таблиц с изображениями: {len(vision_chunks)}")
    
    if not gigachat_client:
        logger.error("❌ GigaChat клиент не инициализирован - Vision обработка невозможна!")
        logger.warning(f"⚠️ Пропускаем {len(vision_chunks)} таблиц с изображениями")
    else:
        for idx, chunk in enumerate(vision_chunks, 1):
            metadata = chunk['metadata']
            images = metadata.get('vision_images', [])
            caption = metadata.get('caption', 'Без названия')
            heading_path = metadata.get('heading_path', '')
            chunk_source = metadata.get('source', '')  # Это полный путь к HTML файлу
            
            logger.info(f"\n   [{idx}/{len(vision_chunks)}] Обработка таблицы: {caption}")
            logger.info(f"      • Изображений: {len(images)}")
            
            # Обрабатываем каждое изображение через Vision
            vision_descriptions = []
            
            for img_idx, img_data in enumerate(images, 1):
                src = img_data.get('src', '')
                alt = img_data.get('alt', '')
                
                logger.info(f"      • Изображение {img_idx}/{len(images)}: {src[:50]}...")
                
                try:
                    # Определяем путь к изображению и извлекаем base64
                    image_base64 = None
                    
                    if img_data.get('is_base64'):
                        # Base64 изображение - извлекаем чистый base64 без префикса
                        if src.startswith('data:image'):
                            # Формат: data:image/png;base64,XXXXX
                            image_base64 = src.split(',', 1)[1]
                        else:
                            image_base64 = src
                            
                    elif img_data.get('is_local'):
                        # Локальное изображение - нужно прочитать файл
                        # Путь относительно HTML файла
                        if not chunk_source:
                            logger.warning(f"         ⚠️ Не указан source для локального изображения")
                            vision_descriptions.append(f"[Изображение: {alt or src}]")
                            continue
                        
                        html_dir = Path(chunk_source).parent
                        img_path = html_dir / src
                        
                        if img_path.exists():
                            logger.debug(f"         Читаем: {img_path}")
                            with open(img_path, 'rb') as f:
                                img_bytes = f.read()
                                # Конвертируем в base64 (чистый, без префикса)
                                image_base64 = base64.b64encode(img_bytes).decode('utf-8')
                        else:
                            logger.warning(f"         ⚠️ Файл не найден: {img_path}")
                            vision_descriptions.append(f"[Изображение не найдено: {src}]")
                            continue
                    else:
                        # URL изображение - пропускаем
                        logger.warning(f"         ⚠️ URL изображения не поддерживаются: {src}")
                        vision_descriptions.append(f"[URL изображение: {alt or src}]")
                        continue
                    
                    if not image_base64:
                        logger.warning(f"         ⚠️ Не удалось извлечь base64 из изображения")
                        continue
                    
                    # Отправляем в Vision API
                    prompt = f"Опиши содержимое этой таблицы на изображении максимально подробно. Извлеки все данные из таблицы: заголовки, строки, значения. Заголовок таблицы: {caption}"
                    
                    description = gigachat_client.analyze_image(
                        image_base64=image_base64,
                        prompt=prompt,
                        alt_text=alt,
                        context=f"Таблица из документа о пенсиях: {caption}"
                    )
                    
                    if description:
                        vision_descriptions.append(description)
                        logger.success(f"         ✓ Vision обработка завершена ({len(description)} символов)")
                    else:
                        vision_descriptions.append(f"[Не удалось распознать изображение: {alt or 'без описания'}]")
                        logger.warning(f"         ⚠️ Vision не вернул результат")
                    
                    # Небольшая пауза между запросами
                    time.sleep(0.5)
                    
                except Exception as e:
                    logger.error(f"         ❌ Ошибка Vision обработки: {e}")
                    vision_descriptions.append(f"[Ошибка обработки изображения: {alt or src}]")
            
            # Объединяем все описания в один текст таблицы
            if vision_descriptions:
                table_text = f"Таблица: {caption}\n\n" + "\n\n".join(vision_descriptions)
                
                # Обновляем чанк с реальным содержимым
                chunk['content'] = f"{heading_path}\n\n{table_text}"
                chunk['metadata']['chunk_size'] = len(table_text)
                chunk['metadata']['needs_vision'] = False  # Обработано
                chunk['metadata']['vision_processed'] = True
                
                logger.success(f"   ✅ Таблица обработана: {len(table_text)} символов")
            else:
                logger.warning(f"   ⚠️ Таблица не содержит распознанных данных")
        
        logger.success(f"\n✅ Vision обработка завершена для {len(vision_chunks)} таблиц")

# ============= ГЕНЕРАЦИЯ EMBEDDINGS =============

logger.info(f"\n🧮 Генерация embeddings через GigaChat...")
logger.info(f"   • Чанков: {len(all_chunks)}")
logger.info(f"   • Batch size: {BATCH_SIZE}")

try:
    # Извлекаем тексты из чанков
    texts = [chunk['content'] for chunk in all_chunks]
    
    # Генерируем embeddings батчами
    start_time = time.time()
    embeddings = embeddings_client.embed_documents(texts, batch_size=BATCH_SIZE)
    elapsed = time.time() - start_time
    
    logger.success(f"✅ Embeddings сгенерированы за {elapsed:.1f}с")
    
    # КРИТИЧНО: Проверяем, были ли разбиты тексты
    if embeddings_client.split_info is not None:
        split_info = embeddings_client.split_info
        logger.warning(f"⚠️ Обнаружены разбитые тексты: {len(embeddings)} embeddings для {len(texts)} оригинальных чанков")
        logger.info(f"   → Создаем дополнительные чанки для сохранения всей информации...")
        
        # Создаем расширенный список чанков
        expanded_chunks = []
        expanded_embeddings = []
        
        for split_idx, orig_idx in enumerate(split_info['text_mapping']):
            # Копируем оригинальный чанк
            chunk_copy = all_chunks[orig_idx].copy()
            if 'metadata' in chunk_copy:
                chunk_copy['metadata'] = chunk_copy['metadata'].copy()
            else:
                chunk_copy['metadata'] = {}
            
            # Обновляем содержимое на разбитую часть
            chunk_copy['content'] = split_info['split_texts'][split_idx]
            chunk_copy['metadata']['chunk_size'] = len(split_info['split_texts'][split_idx])
            
            # Подсчитываем количество частей для этого оригинального чанка
            parts_count = split_info['text_mapping'].count(orig_idx)
            part_number = sum(1 for i in range(split_idx + 1) if split_info['text_mapping'][i] == orig_idx)
            
            if parts_count > 1:
                chunk_copy['metadata']['is_split'] = True
                chunk_copy['metadata']['split_part'] = f"{part_number}/{parts_count}"
                chunk_copy['metadata']['original_chunk_index'] = orig_idx
                logger.debug(f"   Создан чанк-часть {part_number}/{parts_count} для оригинального чанка #{orig_idx}")
            
            expanded_chunks.append(chunk_copy)
            expanded_embeddings.append(split_info['embeddings'][split_idx])
        
        # Заменяем оригинальные списки
        logger.success(f"✅ Создано {len(expanded_chunks)} чанков (было {len(all_chunks)})")
        
        # КРИТИЧНО: Обновляем chunk_file_mapping - старые индексы больше не валидны!
        # Теперь все_chunks расширен, нужно пересчитать маппинг
        logger.info("   → Обновление индексов в chunk_file_mapping...")
        
        # Сбрасываем chunk_file_mapping и documents_for_store - их нужно пересчитать
        # Но это сложно, проще просто не использовать старые индексы
        # Создаем новый маппинг на основе расширенных чанков
        chunk_file_mapping.clear()
        documents_for_store.clear()
        
        # Пересоздаем маппинг из метаданных расширенных чанков
        file_to_chunks = {}
        for idx, chunk in enumerate(expanded_chunks):
            source = chunk['metadata'].get('source', '')
            doc_uuid = chunk['metadata'].get('doc_uuid', '')
            
            if source not in file_to_chunks:
                file_to_chunks[source] = {
                    'file': source,
                    'chunk_ids': [],
                    'chunk_count': 0,
                    'doc_uuid': doc_uuid
                }
            
            file_to_chunks[source]['chunk_ids'].append(idx)
            file_to_chunks[source]['chunk_count'] += 1
        
        chunk_file_mapping.extend(file_to_chunks.values())
        
        # Пересоздаем documents_for_store из уникальных doc_uuid
        seen_uuids = set()
        for chunk in expanded_chunks:
            doc_uuid = chunk['metadata'].get('doc_uuid')
            if doc_uuid and doc_uuid not in seen_uuids:
                # Находим оригинальный документ (берем из первого чанка с этим uuid)
                source_path = chunk['metadata'].get('source', '')
                documents_for_store.append({
                    'doc_uuid': doc_uuid,
                    'document_id': chunk['metadata'].get('document_id', ''),
                    'structured_content': {},  # Полный документ не сохраняем при разбиении
                    'source': source_path,
                    'file_hash': hashlib.md5(Path(source_path).read_bytes()).hexdigest() if Path(source_path).exists() else '',
                    'chunk_ids': [],  # Заполнится автоматически
                    'created_at': chunk['metadata'].get('created_at', ''),
                    'updated_at': chunk['metadata'].get('updated_at', '')
                })
                seen_uuids.add(doc_uuid)
        
        logger.success(f"   ✓ Маппинг обновлен: {len(chunk_file_mapping)} файлов, {len(documents_for_store)} документов")
        
        all_chunks = expanded_chunks
        embeddings = expanded_embeddings
    
    logger.info(f"   • Размерность: {len(embeddings[0]) if embeddings else 0}")
    logger.info(f"   • Скорость: {len(embeddings)/elapsed:.1f} чанков/сек")
    
except Exception as e:
    logger.error(f"❌ Ошибка генерации embeddings: {e}")
    sys.exit(1)

# ============= СОЗДАНИЕ/ОБНОВЛЕНИЕ FAISS ИНДЕКСА =============

logger.info(f"\n🔨 Создание FAISS индекса...")

# Проверяем существует ли старый индекс
old_index_path = FAISS_DIR / 'pension_knowledge.index'
old_pkl_path = FAISS_DIR / 'pension_knowledge.pkl'

if USE_INCREMENTAL_UPDATE and old_index_path.exists() and not FORCE_FULL_REINDEX:
    logger.info("   • Режим: Инкрементальное обновление")
    
    # Загружаем старый индекс
    try:
        old_index = faiss.read_index(str(old_index_path))
        with open(old_pkl_path, 'rb') as f:
            old_data = pickle.load(f)
        
        logger.info(f"   • Старый индекс: {old_index.ntotal} векторов")
        
        # TODO: Реализовать обновление существующего индекса
        # Пока просто создаём новый
        logger.warning("   • Обновление индекса не реализовано, создаём новый")
        
    except Exception as e:
        logger.warning(f"   • Ошибка загрузки старого индекса: {e}")

# Создаём новый индекс
embeddings_array = np.array(embeddings, dtype='float32')
dimension = embeddings_array.shape[1]

index = faiss.IndexFlatL2(dimension)
index.add(embeddings_array)

logger.success(f"✅ FAISS индекс создан")
logger.info(f"   • Размерность: {dimension}")
logger.info(f"   • Векторов: {index.ntotal}")

# ============= СОХРАНЕНИЕ =============

logger.info(f"\n💾 Сохранение на диск...")

# Создаём директорию
FAISS_DIR.mkdir(exist_ok=True)

# Сохраняем FAISS индекс
faiss.write_index(index, str(old_index_path))
logger.success(f"   ✓ {old_index_path}")

# Сохраняем метаданные
documents = [chunk['content'] for chunk in all_chunks]
metadatas = [chunk['metadata'] for chunk in all_chunks]

with open(old_pkl_path, 'wb') as f:
    pickle.dump({
        'documents': documents,
        'metadatas': metadatas,
        'dimension': dimension
    }, f)
logger.success(f"   ✓ {old_pkl_path}")

# Сохраняем полные документы в documents.json
logger.info(f"\n📚 Сохранение полных документов...")
for doc_data in documents_for_store:
    index_manager.add_document(
        doc_uuid=doc_data['doc_uuid'],
        document_id=doc_data['document_id'],
        structured_content=doc_data['structured_content'],
        source=doc_data['source'],
        file_hash=doc_data['file_hash'],
        chunk_ids=doc_data['chunk_ids'],
        created_at=doc_data.get('created_at'),
        updated_at=doc_data.get('updated_at')
    )

index_manager.save_documents()
logger.success(f"✅ Документы сохранены: {len(documents_for_store)} документов")

# Обновляем IndexManager
logger.info(f"\n📝 Обновление метаданных индекса...")

for mapping in chunk_file_mapping:
    file_path = mapping['file']
    
    # Для реальных файлов - читаем с диска, для API документов - из documents_for_store
    if Path(file_path).exists():
        # Локальный HTML файл
        file_size = Path(file_path).stat().st_size
        file_hash = hashlib.md5(Path(file_path).read_bytes()).hexdigest()
    else:
        # API документ или несуществующий файл - берем из documents_for_store
        doc_uuid = mapping.get('doc_uuid')
        doc_info = next((d for d in documents_for_store if d['doc_uuid'] == doc_uuid), None)
        
        if doc_info:
            file_hash = doc_info['file_hash']
            # Вычисляем размер из structured_content
            structured_content = doc_info.get('structured_content', {})
            file_size = len(str(structured_content).encode('utf-8'))
        else:
            # Резервный вариант - берем из чанков
            file_hash = hashlib.md5(file_path.encode()).hexdigest()
            file_chunks = [all_chunks[i] for i in mapping['chunk_ids']]
            file_size = sum(len(c['text'].encode('utf-8')) for c in file_chunks)
    
    # Подсчитываем таблицы
    file_chunks = [all_chunks[i] for i in mapping['chunk_ids']]
    tables_count = sum(1 for c in file_chunks if c['metadata'].get('has_table'))
    
    # Регистрируем файл (добавляем doc_uuid)
    file_info = {
        'hash': file_hash,
        'last_indexed': datetime.now().isoformat(),
        'chunk_count': mapping['chunk_count'],
        'chunk_ids': mapping['chunk_ids'],
        'doc_uuid': mapping.get('doc_uuid'),
        'has_tables': tables_count,
        'file_size': file_size
    }
    index_manager.metadata['files'][file_path] = file_info

# Обновляем статистику
index_manager.metadata['statistics']['total_documents'] = len(documents_for_store)
index_manager._update_statistics()  # Пересчитываем ВСЕ статистики

# Сохраняем метаданные
index_manager.save_metadata()
logger.success("✅ Метаданные обновлены")

# ============= ФИНАЛЬНАЯ СТАТИСТИКА =============

print("\n" + "="*70)
print("✅ ИНДЕКСАЦИЯ ЗАВЕРШЕНА!")
print("="*70)

# Выводим статистику
index_manager.print_statistics()

# Детали по чанкам
chunk_sizes = [len(c['content']) for c in all_chunks]
tables_total = sum(1 for c in all_chunks if c['metadata'].get('has_table'))

print("📊 Детальная статистика:")
print(f"   • Средний размер чанка: {np.mean(chunk_sizes):.0f} символов")
print(f"   • Мин/Макс: {min(chunk_sizes)} / {max(chunk_sizes)} символов")
print(f"   • Таблиц в индексе: {tables_total}")
print(f"   • Размерность векторов: {dimension}")
print("="*70)

print("\n🚀 Готово! Теперь запустите бота:")
print("   python -m bot.main")
print()
