"""Загрузка и обработка markdown документов"""
import os
from typing import List, Dict, Any
from pathlib import Path
from loguru import logger
import sys

# Настройка логирования
logger.remove()
logger.add(sys.stderr, level="INFO")


class Document:
    """Класс для представления документа"""
    
    def __init__(self, content: str, metadata: Dict[str, Any] = None):
        """
        Инициализация документа
        
        Args:
            content: Текстовое содержимое документа
            metadata: Метаданные документа (источник, дата и т.д.)
        """
        self.content = content
        self.metadata = metadata or {}
    
    def __repr__(self):
        return f"Document(content_length={len(self.content)}, metadata={self.metadata})"


class MarkdownLoader:
    """Загрузчик markdown файлов"""
    
    def __init__(self, data_dir: str = "./data"):
        """
        Инициализация загрузчика
        
        Args:
            data_dir: Путь к директории с markdown файлами
        """
        self.data_dir = Path(data_dir)
        logger.info(f"Инициализация MarkdownLoader для директории: {data_dir}")
    
    def load_file(self, file_path: Path) -> Document:
        """
        Загрузка одного markdown файла
        
        Args:
            file_path: Путь к файлу
            
        Returns:
            Объект Document
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            metadata = {
                'source': str(file_path),
                'filename': file_path.name,
                'type': 'markdown'
            }
            
            logger.debug(f"Загружен файл: {file_path.name}")
            return Document(content=content, metadata=metadata)
        except Exception as e:
            logger.error(f"Ошибка при загрузке файла {file_path}: {e}")
            return None
    
    def load_all(self) -> List[Document]:
        """
        Загрузка всех markdown файлов из директории
        
        Returns:
            Список объектов Document
        """
        documents = []
        
        if not self.data_dir.exists():
            logger.warning(f"Директория не существует: {self.data_dir}")
            return documents
        
        # Поиск всех .md файлов
        md_files = list(self.data_dir.glob("*.md"))
        logger.info(f"Найдено {len(md_files)} markdown файлов")
        
        for file_path in md_files:
            doc = self.load_file(file_path)
            if doc:
                documents.append(doc)
        
        logger.info(f"Успешно загружено {len(documents)} документов")
        return documents


class TextSplitter:
    """Разбиение текста на чанки"""
    
    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 150):
        """
        Инициализация сплиттера
        
        Args:
            chunk_size: Размер чанка в символах
            chunk_overlap: Перекрытие между чанками
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        logger.info(f"Инициализация TextSplitter (size={chunk_size}, overlap={chunk_overlap})")
    
    def split_text(self, text: str) -> List[str]:
        """
        Разбиение текста на чанки
        
        Args:
            text: Исходный текст
            
        Returns:
            Список чанков
        """
        if len(text) <= self.chunk_size:
            return [text]
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + self.chunk_size
            
            # Пытаемся разбить по абзацам
            if end < len(text):
                # Ищем ближайший перенос строки
                newline_pos = text.rfind('\n\n', start, end)
                if newline_pos != -1 and newline_pos > start:
                    end = newline_pos
                else:
                    # Ищем одиночный перенос
                    newline_pos = text.rfind('\n', start, end)
                    if newline_pos != -1 and newline_pos > start:
                        end = newline_pos
                    else:
                        # Ищем пробел
                        space_pos = text.rfind(' ', start, end)
                        if space_pos != -1 and space_pos > start:
                            end = space_pos
            
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            
            # Смещаемся с учетом overlap
            start = end - self.chunk_overlap if end < len(text) else end
        
        return chunks
    
    def split_documents(self, documents: List[Document]) -> List[Document]:
        """
        Разбиение списка документов на чанки
        
        Args:
            documents: Список документов
            
        Returns:
            Список документов-чанков с сохраненными метаданными
        """
        chunked_documents = []
        
        for doc in documents:
            chunks = self.split_text(doc.content)
            
            for i, chunk in enumerate(chunks):
                # Копируем метаданные и добавляем номер чанка
                chunk_metadata = doc.metadata.copy()
                chunk_metadata['chunk_id'] = i
                chunk_metadata['total_chunks'] = len(chunks)
                
                chunked_documents.append(Document(
                    content=chunk,
                    metadata=chunk_metadata
                ))
        
        logger.info(f"Разбито на {len(chunked_documents)} чанков из {len(documents)} документов")
        return chunked_documents
