"""Ретривер для поиска релевантных документов"""
from typing import List, Dict, Any
from loguru import logger
import sys

from rag.vector_store import VectorStore

# Настройка логирования
logger.remove()
logger.add(sys.stderr, level="INFO")


class PensionRetriever:
    """Ретривер для поиска информации о пенсиях"""
    
    def __init__(self, vector_store: VectorStore, top_k: int = 10):
        """
        Инициализация ретривера
        
        Args:
            vector_store: Векторное хранилище
            top_k: Количество возвращаемых результатов по умолчанию (увеличено до 10 для HTML)
        """
        self.vector_store = vector_store
        self.top_k = top_k
        logger.info(f"Инициализация PensionRetriever (top_k={top_k})")
    
    def retrieve(
        self,
        query: str,
        top_k: int = None,
        filter_by_source: str = None
    ) -> List[Dict[str, Any]]:
        """
        Поиск релевантных документов по запросу
        
        Args:
            query: Текст запроса пользователя
            top_k: Количество результатов (если None, использует значение по умолчанию)
            filter_by_source: Фильтр по источнику данных ('markdown', 'api_data')
            
        Returns:
            Список найденных документов (с автоматической подтяжкой всех частей разбитых чанков)
        """
        k = top_k if top_k is not None else self.top_k
        
        # Подготовка фильтров
        metadata_filter = None
        if filter_by_source:
            metadata_filter = {'type': filter_by_source}
        
        # Поиск
        results = self.vector_store.search(
            query=query,
            top_k=k,
            filter_metadata=metadata_filter
        )
        
        # КРИТИЧНО: Проверяем и подтягиваем все части разбитых чанков
        results = self._expand_split_chunks(results)
        
        return results
    
    def _expand_split_chunks(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Подтягивает все части для разбитых чанков.
        Если найдена хотя бы одна часть разбитого чанка, подтягиваются ВСЕ его части.
        
        Args:
            results: Результаты поиска
            
        Returns:
            Расширенный список результатов со всеми частями
        """
        # Находим индексы оригинальных чанков, которые были разбиты
        split_chunk_indices = set()
        for result in results:
            metadata = result.get('metadata', {})
            if metadata.get('is_split'):
                orig_idx = metadata.get('original_chunk_index')
                if orig_idx is not None:
                    split_chunk_indices.add(orig_idx)
        
        if not split_chunk_indices:
            # Нет разбитых чанков - возвращаем как есть
            return results
        
        logger.info(f"🔗 Обнаружено {len(split_chunk_indices)} разбитых чанков, подтягиваем все части...")
        
        # Для каждого разбитого чанка находим все его части
        additional_results = []
        seen_ids = {id(r) for r in results}  # Чтобы не дублировать
        
        for orig_idx in split_chunk_indices:
            # Ищем все части этого чанка во всем индексе
            all_parts = self._find_all_parts_of_chunk(orig_idx)
            
            logger.debug(f"   Найдено {len(all_parts)} частей для чанка #{orig_idx}")
            
            # Добавляем недостающие части
            for part in all_parts:
                if id(part) not in seen_ids:
                    additional_results.append(part)
                    seen_ids.add(id(part))
        
        # Объединяем результаты
        expanded_results = results + additional_results
        
        # Сортируем части каждого разбитого чанка по порядку
        expanded_results = self._sort_split_chunks(expanded_results)
        
        logger.success(f"✅ Подтянуто {len(additional_results)} дополнительных частей, всего: {len(expanded_results)}")
        
        return expanded_results
    
    def _find_all_parts_of_chunk(self, original_chunk_index: int) -> List[Dict[str, Any]]:
        """
        Находит все части разбитого чанка по его оригинальному индексу
        
        Args:
            original_chunk_index: Индекс оригинального чанка
            
        Returns:
            Список всех частей этого чанка
        """
        # Получаем ВСЕ чанки из индекса
        all_documents = self.vector_store.get_all_documents()
        
        # Фильтруем только части нужного чанка
        parts = []
        for doc in all_documents:
            metadata = doc.get('metadata', {})
            if metadata.get('original_chunk_index') == original_chunk_index:
                parts.append(doc)
        
        return parts
    
    def _sort_split_chunks(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Сортирует части разбитых чанков по порядку (1/3, 2/3, 3/3)
        
        Args:
            results: Результаты поиска
            
        Returns:
            Отсортированные результаты
        """
        # Группируем по original_chunk_index
        grouped = {}
        non_split = []
        
        for result in results:
            metadata = result.get('metadata', {})
            if metadata.get('is_split'):
                orig_idx = metadata.get('original_chunk_index')
                if orig_idx not in grouped:
                    grouped[orig_idx] = []
                grouped[orig_idx].append(result)
            else:
                non_split.append(result)
        
        # Сортируем каждую группу по split_part
        for orig_idx in grouped:
            grouped[orig_idx].sort(key=lambda x: self._extract_part_number(x.get('metadata', {}).get('split_part', '1/1')))
        
        # Собираем обратно: сначала не-разбитые, затем группы разбитых
        sorted_results = non_split.copy()
        for orig_idx in sorted(grouped.keys()):
            sorted_results.extend(grouped[orig_idx])
        
        return sorted_results
    
    def _extract_part_number(self, split_part: str) -> int:
        """
        Извлекает номер части из строки типа "2/3"
        
        Args:
            split_part: Строка вида "2/3"
            
        Returns:
            Номер части (2)
        """
        try:
            return int(split_part.split('/')[0])
        except:
            return 0
    
    def format_context(self, results: List[Dict[str, Any]], merge_split_parts: bool = True) -> str:
        """
        Форматирование результатов поиска в текстовый контекст для LLM
        
        Args:
            results: Результаты поиска
            merge_split_parts: Объединять ли части разбитых чанков в один текст
            
        Returns:
            Отформатированный текстовый контекст
        """
        if not results:
            return "Релевантная информация не найдена."
        
        # Если нужно объединить части, делаем это сначала
        if merge_split_parts:
            results = self._merge_split_parts(results)
        
        context_parts = []
        
        for i, result in enumerate(results, 1):
            # Исправлено: ищем 'source' вместо 'filename'
            metadata = result.get('metadata', {})
            source = metadata.get('source', 'неизвестный источник')
            heading_path = metadata.get('heading_path', '')
            created_at = metadata.get('created_at', '')
            content = result['content']
            is_merged = metadata.get('is_merged_from_split', False)
            
            # Формируем детальный источник с путем заголовков и датой
            source_info = f"{source}"
            if created_at:
                # Форматируем дату для удобочитаемости
                try:
                    from datetime import datetime
                    dt = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                    date_str = dt.strftime('%d.%m.%Y')
                    source_info += f" ({date_str})"
                except:
                    pass  # Если не удалось распарсить, пропускаем
            if heading_path:
                source_info += f", раздел: {heading_path}"
            if is_merged:
                source_info += " [объединено из частей]"
            
            context_parts.append(f"[Источник {i}: {source_info}]\n{content}")
        
        context = "\n\n---\n\n".join(context_parts)
        
        logger.debug(f"Сформирован контекст из {len(results)} документов")
        return context
    
    def _merge_split_parts(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Объединяет части разбитых чанков обратно в один текст
        
        Args:
            results: Результаты поиска
            
        Returns:
            Результаты с объединенными частями
        """
        # Группируем по original_chunk_index
        grouped = {}
        non_split = []
        
        for result in results:
            metadata = result.get('metadata', {})
            if metadata.get('is_split'):
                orig_idx = metadata.get('original_chunk_index')
                if orig_idx not in grouped:
                    grouped[orig_idx] = []
                grouped[orig_idx].append(result)
            else:
                non_split.append(result)
        
        # Объединяем каждую группу
        merged_results = non_split.copy()
        
        for orig_idx in grouped:
            parts = grouped[orig_idx]
            # Сортируем по номеру части
            parts.sort(key=lambda x: self._extract_part_number(x.get('metadata', {}).get('split_part', '1/1')))
            
            # Объединяем тексты
            merged_content = '\n'.join([p['content'] for p in parts])
            
            # Берем метаданные из первой части и помечаем как объединенные
            merged_metadata = parts[0]['metadata'].copy()
            merged_metadata['is_merged_from_split'] = True
            merged_metadata['original_parts_count'] = len(parts)
            del merged_metadata['is_split']
            del merged_metadata['split_part']
            
            merged_results.append({
                'content': merged_content,
                'metadata': merged_metadata,
                'distance': min(p.get('distance', 0) for p in parts)  # Берем лучший score
            })
            
            logger.debug(f"   Объединено {len(parts)} частей чанка #{orig_idx} ({len(merged_content)} символов)")
        
        return merged_results
    
    def retrieve_and_format(
        self,
        query: str,
        top_k: int = None,
        filter_by_source: str = None
    ) -> str:
        """
        Поиск и форматирование в одном методе
        
        Args:
            query: Текст запроса
            top_k: Количество результатов
            filter_by_source: Фильтр по источнику
            
        Returns:
            Отформатированный контекст
        """
        results = self.retrieve(query, top_k, filter_by_source)
        return self.format_context(results)
