"""
IndexManager - умное управление индексом с инкрементальным обновлением

Функции:
1. Отслеживание изменений файлов (MD5 хеш)
2. Обновление только измененных документов
3. Удаление устаревших чанков
4. Статистика индекса
"""

import os
import json
import hashlib
from datetime import datetime
from typing import Dict, List, Set, Optional
from pathlib import Path
from loguru import logger


class IndexManager:
    """
    Менеджер для умного управления векторным индексом
    
    Особенности:
    - Отслеживание изменений файлов по MD5 хешу
    - Инкрементальное обновление (только изменённые файлы)
    - История индексации
    - Статистика по файлам и чанкам
    """
    
    def __init__(
        self,
        metadata_file: str = "./faiss_db/index_metadata.json",
        documents_file: str = "./faiss_db/documents.json"
    ):
        """
        Args:
            metadata_file: Путь к файлу с метаданными индекса
            documents_file: Путь к файлу с полными документами
        """
        self.metadata_file = metadata_file
        self.documents_file = documents_file
        self.metadata = self._load_metadata()
        self.documents = self._load_documents()
    
    def _load_metadata(self) -> Dict:
        """Загрузить метаданные индекса"""
        if os.path.exists(self.metadata_file):
            try:
                with open(self.metadata_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Ошибка загрузки метаданных: {e}")
                return self._create_empty_metadata()
        else:
            logger.info("Метаданные не найдены, создаём новые")
            return self._create_empty_metadata()
    
    def _create_empty_metadata(self) -> Dict:
        """Создать пустую структуру метаданных"""
        return {
            'version': '3.0',  # Версия структуры индекса (HTML support)
            'created_at': datetime.now().isoformat(),
            'last_updated': datetime.now().isoformat(),
            'last_api_update': None,  # Временная метка последнего обновления из API
            'files': {},  # file_path -> {hash, last_indexed, chunk_count, chunks, doc_uuid}
            'total_chunks': 0,
            'statistics': {
                'total_files': 0,
                'total_documents': 0,
                'total_size_bytes': 0,
                'files_with_tables': 0,
                'total_tables': 0
            }
        }
    
    def _load_documents(self) -> Dict:
        """Загрузить базу полных документов"""
        if os.path.exists(self.documents_file):
            try:
                with open(self.documents_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Ошибка загрузки documents.json: {e}")
                return {}
        else:
            logger.info("documents.json не найден, создаём новый")
            return {}
    
    def save_documents(self):
        """Сохранить базу документов на диск"""
        try:
            os.makedirs(os.path.dirname(self.documents_file), exist_ok=True)
            
            with open(self.documents_file, 'w', encoding='utf-8') as f:
                json.dump(self.documents, f, ensure_ascii=False, indent=2)
            
            logger.debug(f"✅ documents.json сохранён ({len(self.documents)} документов)")
        except Exception as e:
            logger.error(f"Ошибка сохранения documents.json: {e}")
            raise
    
    def save_metadata(self):
        """Сохранить метаданные на диск"""
        try:
            # Создаём директорию если не существует
            os.makedirs(os.path.dirname(self.metadata_file), exist_ok=True)
            
            # Обновляем timestamp
            self.metadata['last_updated'] = datetime.now().isoformat()
            
            # Сохраняем
            with open(self.metadata_file, 'w', encoding='utf-8') as f:
                json.dump(self.metadata, f, ensure_ascii=False, indent=2)
            
            logger.debug("Метаданные сохранены")
        except Exception as e:
            logger.error(f"Ошибка сохранения метаданных: {e}")
    
    def get_file_hash(self, file_path: str) -> str:
        """
        Вычислить MD5 хеш файла
        
        Args:
            file_path: Путь к файлу
        
        Returns:
            str: MD5 хеш
        """
        try:
            with open(file_path, 'rb') as f:
                return hashlib.md5(f.read()).hexdigest()
        except Exception as e:
            logger.error(f"Ошибка вычисления хеша для {file_path}: {e}")
            return ""
    
    def is_file_changed(self, file_path: str) -> bool:
        """
        Проверить изменился ли файл с момента последней индексации
        
        Args:
            file_path: Путь к файлу
        
        Returns:
            bool: True если файл изменился или новый
        """
        current_hash = self.get_file_hash(file_path)
        
        if file_path not in self.metadata['files']:
            logger.info(f"Новый файл: {file_path}")
            return True
        
        stored_hash = self.metadata['files'][file_path].get('hash', '')
        
        if current_hash != stored_hash:
            logger.info(f"Файл изменён: {file_path}")
            return True
        
        return False
    
    def get_files_to_update(self, data_dir: str) -> Dict[str, str]:
        """
        Получить список файлов которые нужно обновить
        
        Args:
            data_dir: Директория с документами
        
        Returns:
            Dict: {status: [file_paths]}
                - new: новые файлы
                - modified: изменённые файлы
                - unchanged: без изменений
                - deleted: удалённые файлы
        """
        result = {
            'new': [],
            'modified': [],
            'unchanged': [],
            'deleted': []
        }
        
        # Получаем все markdown файлы
        current_files = set()
        for file_path in Path(data_dir).glob('**/*.md'):
            file_path_str = str(file_path)
            current_files.add(file_path_str)
            
            if file_path_str not in self.metadata['files']:
                result['new'].append(file_path_str)
            elif self.is_file_changed(file_path_str):
                result['modified'].append(file_path_str)
            else:
                result['unchanged'].append(file_path_str)
        
        # Проверяем удалённые файлы
        indexed_files = set(self.metadata['files'].keys())
        deleted_files = indexed_files - current_files
        result['deleted'] = list(deleted_files)
        
        return result
    
    def register_file(
        self,
        file_path: str,
        chunk_ids: List[int],
        chunk_count: int,
        has_tables: int = 0,
        file_size: int = 0
    ):
        """
        Зарегистрировать файл в метаданных после индексации
        
        Args:
            file_path: Путь к файлу
            chunk_ids: ID чанков в векторном индексе
            chunk_count: Количество чанков
            has_tables: Количество таблиц в файле
            file_size: Размер файла в байтах
        """
        file_hash = self.get_file_hash(file_path)
        
        self.metadata['files'][file_path] = {
            'hash': file_hash,
            'last_indexed': datetime.now().isoformat(),
            'chunk_count': chunk_count,
            'chunk_ids': chunk_ids,
            'has_tables': has_tables,
            'file_size': file_size
        }
        
        # Обновляем статистику
        self._update_statistics()
        
        logger.info(f"Файл зарегистрирован: {file_path} ({chunk_count} чанков)")
    
    def unregister_file(self, file_path: str) -> List[int]:
        """
        Удалить файл из метаданных
        
        Args:
            file_path: Путь к файлу
        
        Returns:
            List[int]: ID чанков которые нужно удалить из индекса
        """
        if file_path in self.metadata['files']:
            chunk_ids = self.metadata['files'][file_path].get('chunk_ids', [])
            del self.metadata['files'][file_path]
            
            # Обновляем статистику
            self._update_statistics()
            
            logger.info(f"Файл удалён из метаданных: {file_path}")
            return chunk_ids
        
        return []
    
    def _update_statistics(self):
        """Обновить статистику индекса"""
        stats = {
            'total_files': len(self.metadata['files']),
            'total_chunks': sum(f['chunk_count'] for f in self.metadata['files'].values()),
            'total_size_bytes': sum(f.get('file_size', 0) for f in self.metadata['files'].values()),
            'files_with_tables': sum(1 for f in self.metadata['files'].values() if f.get('has_tables', 0) > 0),
            'total_tables': sum(f.get('has_tables', 0) for f in self.metadata['files'].values())
        }
        
        self.metadata['statistics'] = stats
        self.metadata['total_chunks'] = stats['total_chunks']
    
    def get_statistics(self) -> Dict:
        """Получить статистику индекса"""
        return {
            'version': self.metadata.get('version', '1.0'),
            'created_at': self.metadata.get('created_at', 'unknown'),
            'last_updated': self.metadata.get('last_updated', 'unknown'),
            **self.metadata.get('statistics', {})
        }
    
    def print_statistics(self):
        """Вывести статистику в консоль"""
        stats = self.get_statistics()
        
        print("\n" + "="*60)
        print("СТАТИСТИКА ИНДЕКСА")
        print("="*60)
        print(f"Версия: {stats.get('version', 'N/A')}")
        print(f"Создан: {stats.get('created_at', 'N/A')}")
        print(f"Обновлён: {stats.get('last_updated', 'N/A')}")
        print(f"\nФайлов: {stats.get('total_files', 0)}")
        print(f"Чанков: {stats.get('total_chunks', 0)}")
        print(f"Размер: {stats.get('total_size_bytes', 0) / 1024:.1f} KB")
        print(f"Файлов с таблицами: {stats.get('files_with_tables', 0)}")
        print(f"Всего таблиц: {stats.get('total_tables', 0)}")
        print("="*60 + "\n")
    
    def add_document(
        self,
        doc_uuid: str,
        document_id: str,
        structured_content: Dict,
        source: str,
        file_hash: str,
        chunk_ids: List[int],
        created_at: str = None,
        updated_at: str = None
    ):
        """
        Добавить полный документ в базу documents.json
        
        Args:
            doc_uuid: Уникальный UUID документа
            document_id: ID документа (например, "p1_index.html")
            structured_content: Структурированный контент от HTMLParser
            source: Путь к источнику
            file_hash: MD5 хеш файла
            chunk_ids: Список ID чанков этого документа в FAISS
            created_at: Дата создания (для API)
            updated_at: Дата обновления (для API)
        """
        self.documents[doc_uuid] = {
            'document_id': document_id,
            'source': source,
            'type': 'html',
            'created_at': created_at or datetime.now().isoformat(),
            'updated_at': updated_at or datetime.now().isoformat(),
            'file_hash': file_hash,
            'structured_content': structured_content,
            'chunk_ids': chunk_ids
        }
        
        logger.debug(f"Документ {document_id} добавлен в базу (UUID: {doc_uuid})")
    
    def get_document_by_id(self, document_id: str) -> Optional[Dict]:
        """Получить полный документ по document_id"""
        for doc_uuid, doc_data in self.documents.items():
            if doc_data.get('document_id') == document_id:
                return {'doc_uuid': doc_uuid, **doc_data}
        return None
    
    def get_document_by_uuid(self, doc_uuid: str) -> Optional[Dict]:
        """Получить полный документ по UUID"""
        return self.documents.get(doc_uuid)
    
    def get_last_api_update(self) -> Optional[str]:
        """Получить время последнего обновления из API"""
        return self.metadata.get('last_api_update')
    
    def set_last_api_update(self, timestamp: str):
        """Установить время последнего обновления из API"""
        self.metadata['last_api_update'] = timestamp
        logger.info(f"Последнее обновление API: {timestamp}")
    
    def needs_full_reindex(self) -> bool:
        """
        Проверить нужна ли полная переиндексация
        
        Returns:
            bool: True если нужна полная переиндексация
        """
        # Полная переиндексация нужна если:
        # 1. Метаданных нет вообще
        if not self.metadata.get('files'):
            return True
        
        # 2. Версия структуры устарела
        if self.metadata.get('version') not in ['2.0', '3.0']:
            logger.warning("Устаревшая версия структуры индекса")
            return True
        
        return False
    
    def needs_reindex(
        self,
        file_path: str,
        current_hash: str,
        updated_at: str = None
    ) -> bool:
        """
        Проверить, нужна ли переиндексация файла
        
        Args:
            file_path: Путь к файлу
            current_hash: Текущий MD5 хеш
            updated_at: Временная метка обновления (для API)
            
        Returns:
            True если нужна переиндексация
        """
        file_key = str(file_path)
        
        if file_key not in self.metadata['files']:
            # Файл не индексирован
            return True
        
        file_info = self.metadata['files'][file_key]
        
        # Проверка по хешу (для локальных файлов)
        if current_hash != file_info.get('hash'):
            return True
        
        # Проверка по updated_at (для API)
        if updated_at:
            last_indexed = file_info.get('last_indexed')
            if not last_indexed or updated_at > last_indexed:
                return True
        
        return False
    
    def get_file_info(self, file_path: str) -> Optional[Dict]:
        """Получить информацию о файле"""
        return self.metadata['files'].get(file_path)


# Пример использования
if __name__ == '__main__':
    manager = IndexManager()
    
    # Проверяем какие файлы нужно обновить
    files_status = manager.get_files_to_update('./data')
    
    print("Новые файлы:", len(files_status['new']))
    print("Изменённые файлы:", len(files_status['modified']))
    print("Без изменений:", len(files_status['unchanged']))
    print("Удалённые файлы:", len(files_status['deleted']))
    
    # Статистика
    manager.print_statistics()
