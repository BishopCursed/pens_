"""Работа с FAISS для хранения и поиска векторов"""
import faiss
import numpy as np
import pickle
import os
from typing import List, Dict, Any
from pathlib import Path
from loguru import logger
import sys

from rag.document_loader import Document
from bot.config import settings

# Настройка логирования
logger.remove()
logger.add(sys.stderr, level="INFO")


class VectorStore:
    """Класс для работы с векторной базой данных FAISS"""
    
    def __init__(
        self,
        collection_name: str = "pension_knowledge",
        persist_directory: str = "./faiss_db",
        embedding_model: str = "Embeddings",
        embedding_provider: str = None,
        gigachat_credentials: str = None,
        gigachat_scope: str = "GIGACHAT_API_PERS",
        gigachat_ca_bundle: str = None
    ):
        """
        Инициализация векторного хранилища
        
        Args:
            collection_name: Название коллекции (используется для имени файла)
            persist_directory: Путь для сохранения базы данных
            embedding_model: Модель для генерации embeddings
            embedding_provider: Провайдер embeddings (только 'gigachat')
            gigachat_credentials: Учетные данные GigaChat (base64)
            gigachat_scope: Scope для GigaChat API
            gigachat_ca_bundle: Путь к SSL сертификату
        """
        self.collection_name = collection_name
        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        
        self.index_path = self.persist_directory / f"{collection_name}.index"
        self.metadata_path = self.persist_directory / f"{collection_name}.pkl"
        
        # Определяем провайдера embeddings
        self.embedding_provider = embedding_provider or settings.embedding_provider
        
        # Инициализация embeddings (только GigaChat)
        logger.info("Используем GigaChat для генерации embeddings")
        from rag.gigachat_embeddings import GigaChatEmbeddings
        
        credentials = gigachat_credentials or settings.gigachat_credentials
        if not credentials:
            raise ValueError("GigaChat credentials не указаны в настройках")
        
        ca_bundle = gigachat_ca_bundle or settings.gigachat_ca_bundle
        
        self.embeddings = GigaChatEmbeddings(
            credentials=credentials,
            scope=gigachat_scope,
            model=embedding_model,
            ca_bundle=ca_bundle
        )
        # GigaChat embeddings: 1024 размерность
        self.dimension = 1024
        
        # Инициализация FAISS индекса
        self.index = None
        self.documents = []
        self.metadatas = []
        
        # Загрузка существующего индекса если есть
        self._load_index()
        
        logger.info(f"Инициализация FAISS VectorStore: {collection_name}")
        logger.info(f"Embedding provider: {self.embedding_provider}, dimension: {self.dimension}")
    
    def _load_index(self):
        """Загрузка существующего индекса из файла"""
        if self.index_path.exists() and self.metadata_path.exists():
            try:
                # Загрузка FAISS индекса
                self.index = faiss.read_index(str(self.index_path))
                
                # Загрузка метаданных
                with open(self.metadata_path, 'rb') as f:
                    data = pickle.load(f)
                    self.documents = data['documents']
                    self.metadatas = data['metadatas']
                    self.dimension = data.get('dimension', 768)
                
                logger.info(f"Загружен существующий индекс с {len(self.documents)} документами")
            except Exception as e:
                logger.error(f"Ошибка при загрузке индекса: {e}")
                self._create_new_index()
        else:
            self._create_new_index()
    
    def _create_new_index(self):
        """Создание нового FAISS индекса"""
        # IndexFlatL2 - простой индекс с L2 расстоянием
        # Для больших датасетов можно использовать IndexIVFFlat или IndexHNSWFlat
        self.index = faiss.IndexFlatL2(self.dimension)
        self.documents = []
        self.metadatas = []
        logger.info("Создан новый FAISS индекс")
    
    def _save_index(self):
        """Сохранение индекса в файл"""
        try:
            # Сохранение FAISS индекса
            faiss.write_index(self.index, str(self.index_path))
            
            # Сохранение метаданных
            with open(self.metadata_path, 'wb') as f:
                pickle.dump({
                    'documents': self.documents,
                    'metadatas': self.metadatas,
                    'dimension': self.dimension
                }, f)
            
            logger.info(f"Индекс сохранен в {self.index_path}")
        except Exception as e:
            logger.error(f"Ошибка при сохранении индекса: {e}")
    
    def add_documents(self, documents: List[Document], batch_size: int = 10) -> None:
        """
        Добавление документов в векторное хранилище с батчированием
        
        Args:
            documents: Список документов для добавления
            batch_size: Размер батча для обработки (уменьшен до 10 для экономии памяти)
        """
        if not documents:
            logger.warning("Нет документов для добавления")
            return
        
        logger.info(f"Добавление {len(documents)} документов в FAISS (батчами по {batch_size})...")
        
        # Обработка батчами для экономии памяти
        total_docs = len(documents)
        for batch_start in range(0, total_docs, batch_size):
            batch_end = min(batch_start + batch_size, total_docs)
            batch_docs = documents[batch_start:batch_end]
            
            logger.info(f"Обработка батча {batch_start+1}-{batch_end} из {total_docs}...")
            
            # Подготовка данных батча
            texts = [doc.content for doc in batch_docs]
            metadatas = [doc.metadata for doc in batch_docs]
            
            # Генерация embeddings для батча
            logger.info(f"Генерация embeddings для {len(texts)} документов...")
            embeddings_list = self.embeddings.embed_documents(texts)
        
            # Конвертация в numpy array
            embeddings_array = np.array(embeddings_list, dtype='float32')
            
            # Проверка размерности (только для первого батча)
            if batch_start == 0 and embeddings_array.shape[1] != self.dimension:
                logger.warning(f"Размерность embeddings {embeddings_array.shape[1]} не совпадает с {self.dimension}")
                self.dimension = embeddings_array.shape[1]
                self._create_new_index()
            
            # Добавление батча в FAISS
            self.index.add(embeddings_array)
            
            # Сохранение текстов и метаданных
            self.documents.extend(texts)
            self.metadatas.extend(metadatas)
            
            logger.info(f"Батч обработан. Всего добавлено: {len(self.documents)}/{total_docs}")
        
        # Сохранение на диск после всех батчей
        logger.info("Сохранение индекса на диск...")
        self._save_index()
        
        logger.info(f"✅ Успешно добавлено {total_docs} документов. Всего в базе: {len(self.documents)}")
    
    def search(
        self,
        query: str,
        top_k: int = 5,
        filter_metadata: Dict[str, Any] = None
    ) -> List[Dict[str, Any]]:
        """
        Поиск релевантных документов по запросу
        
        Args:
            query: Текст запроса
            top_k: Количество результатов
            filter_metadata: Фильтры по метаданным (опционально)
            
        Returns:
            Список найденных документов с метаданными и оценками релевантности
        """
        if self.index.ntotal == 0:
            logger.warning("Индекс пустой")
            return []
        
        logger.info(f"Поиск по запросу: {query[:100]}...")
        
        # Генерация embedding для запроса
        query_embedding = self.embeddings.embed_query(query)
        query_array = np.array([query_embedding], dtype='float32')
        
        # Поиск в FAISS
        # Ищем больше результатов если есть фильтр
        search_k = top_k * 3 if filter_metadata else top_k
        search_k = min(search_k, self.index.ntotal)
        
        distances, indices = self.index.search(query_array, search_k)
        
        # Форматирование результатов
        results = []
        for i, idx in enumerate(indices[0]):
            if idx == -1:  # FAISS возвращает -1 если результатов меньше чем k
                break
            
            # ВАЖНО: Проверка границ массива!
            if idx >= len(self.documents) or idx >= len(self.metadatas):
                logger.warning(f"Индекс {idx} вне диапазона (документов: {len(self.documents)})")
                logger.warning("База данных повреждена! Запустите переиндексацию: python smart_index.py")
                continue
            
            metadata = self.metadatas[idx]
            
            # Применение фильтров
            if filter_metadata:
                match = True
                for key, value in filter_metadata.items():
                    if metadata.get(key) != value:
                        match = False
                        break
                if not match:
                    continue
            
            results.append({
                'content': self.documents[idx],
                'metadata': metadata,
                'distance': float(distances[0][i])  # Меньше = лучше для L2
            })
            
            if len(results) >= top_k:
                break
        
        logger.info(f"Найдено {len(results)} релевантных документов")
        
        # Автоматическая сборка частей разбитых таблиц
        results = self._collect_table_parts(results)
        
        return results
    
    def _collect_table_parts(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Автоматически собирает все части разбитых таблиц
        
        Если в результатах есть часть разбитой таблицы (table_part > 1),
        находит и добавляет все остальные части этой таблицы.
        
        Args:
            results: Исходные результаты поиска
        
        Returns:
            Дополненные результаты со всеми частями таблиц
        """
        # Собираем table_id разбитых таблиц из результатов
        table_ids_to_collect = set()
        
        for result in results:
            metadata = result.get('metadata', {})
            table_id = metadata.get('table_id', 'none')
            total_parts = metadata.get('total_parts', 1)
            
            # Если это часть разбитой таблицы
            if table_id != 'none' and total_parts > 1:
                table_ids_to_collect.add(table_id)
        
        if not table_ids_to_collect:
            return results
        
        # Ищем все части для каждой table_id
        logger.info(f"🔗 Собираем части {len(table_ids_to_collect)} разбитых таблиц...")
        
        additional_results = []
        seen_indices = {id(r) for r in results}  # Избегаем дубликатов
        
        for table_id in table_ids_to_collect:
            # Ищем все чанки с этим table_id
            table_parts = []
            
            for idx, metadata in enumerate(self.metadatas):
                if metadata.get('table_id') == table_id:
                    # Проверяем что этот чанк еще не в результатах
                    is_duplicate = any(
                        r.get('metadata', {}).get('table_id') == table_id and
                        r.get('metadata', {}).get('table_part') == metadata.get('table_part')
                        for r in results
                    )
                    
                    if not is_duplicate:
                        table_parts.append({
                            'content': self.documents[idx],
                            'metadata': metadata,
                            'distance': 0.0,  # Части таблицы имеют высокую релевантность
                            'is_table_part': True  # Маркер что это добавленная часть
                        })
            
            if table_parts:
                # Сортируем части по table_part
                table_parts.sort(key=lambda x: x['metadata'].get('table_part', 0))
                additional_results.extend(table_parts)
                
                total_parts = table_parts[0]['metadata'].get('total_parts', 0)
                logger.info(
                    f"   ✓ Добавлено {len(table_parts)} частей таблицы "
                    f"(table_id: {table_id[:8]}..., всего частей: {total_parts})"
                )
        
        # Объединяем результаты
        if additional_results:
            logger.success(
                f"✅ Автоматически добавлено {len(additional_results)} частей таблиц. "
                f"Теперь все таблицы будут переданы полностью!"
            )
            # Вставляем дополнительные части сразу после найденных
            combined_results = []
            for result in results:
                combined_results.append(result)
                table_id = result.get('metadata', {}).get('table_id', 'none')
                if table_id in table_ids_to_collect:
                    # Добавляем все части этой таблицы
                    for part in additional_results:
                        if part['metadata'].get('table_id') == table_id:
                            combined_results.append(part)
            
            # Убираем дубликаты (если они есть)
            unique_results = []
            seen = set()
            for r in combined_results:
                key = (
                    r['metadata'].get('table_id', 'none'),
                    r['metadata'].get('table_part', 0)
                )
                if key not in seen:
                    seen.add(key)
                    unique_results.append(r)
            
            return unique_results
        
        return results
    
    def clear_collection(self) -> None:
        """Очистка коллекции"""
        logger.warning(f"Удаление индекса {self.collection_name}")
        
        # Удаление файлов
        if self.index_path.exists():
            self.index_path.unlink()
        if self.metadata_path.exists():
            self.metadata_path.unlink()
        
        # Создание нового индекса
        self._create_new_index()
        logger.info("Создан новый пустой индекс")
    
    def get_collection_count(self) -> int:
        """Получение количества документов в коллекции"""
        return len(self.documents)
    
    def get_all_documents(self) -> List[Dict[str, Any]]:
        """
        Получение всех документов из индекса (для поиска частей разбитых чанков)
        
        Returns:
            Список всех документов с метаданными
        """
        all_docs = []
        for i in range(len(self.documents)):
            all_docs.append({
                'content': self.documents[i],
                'metadata': self.metadatas[i]
            })
        return all_docs
