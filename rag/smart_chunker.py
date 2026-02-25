"""
SmartChunker - умное разбиение документов с сохранением таблиц целиком

Особенности:
1. Таблицы НЕ разбиваются - всегда остаются целиком
2. К каждому чанку добавляется контекст (путь заголовков)
3. Автоматическое определение типа таблиц (пенсионный возраст, льготы и т.д.)
4. Метаданные для улучшенного поиска
5. Поддержка HTML структур (структурированный JSON от HTMLParser)
"""

import re
from typing import List, Dict, Tuple
from loguru import logger


class SmartChunker:
    """
    Умный чанкер для документов о пенсиях (Markdown + HTML)
    
    Правила разбиения:
    - Таблицы целиком (с контекстом заголовка)
    - Параграфы по chunk_size с overlap
    - Списки стараемся не разбивать
    - Контекст заголовков добавляется к каждому чанку
    - Защита от превышения лимита токенов GigaChat API
    """
    
    # GigaChat Embeddings лимит: 514 токенов
    # 1 токен ≈ 1.3-2.5 символа для GigaChat (зависит от типа контента)
    # Для HTML-таблиц и спецсимволов может быть 0.8-1.2 символа/токен
    MAX_TOKENS = 514
    MAX_CHARS_SAFE = 950  # Оптимистичная оценка с защитой на уровне embeddings API (514 * 1.85)
    
    def __init__(
        self,
        chunk_size: int = 800,
        chunk_overlap: int = 100,
        min_table_rows: int = 2
    ):
        """
        Args:
            chunk_size: Максимальный размер чанка в символах
            chunk_overlap: Перекрытие между чанками в символах
            min_table_rows: Минимум строк для определения таблицы
        """
        # Ограничиваем chunk_size безопасным лимитом
        if chunk_size > self.MAX_CHARS_SAFE:
            logger.warning(
                f"chunk_size={chunk_size} превышает безопасный лимит "
                f"для GigaChat API ({self.MAX_CHARS_SAFE} символов). "
                f"Устанавливаем chunk_size={self.MAX_CHARS_SAFE}"
            )
            chunk_size = self.MAX_CHARS_SAFE
        
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_table_rows = min_table_rows
        
        logger.info(f"SmartChunker инициализирован: chunk_size={chunk_size}, overlap={chunk_overlap}")
    
    def chunk_document(
        self,
        markdown_text: str,
        source_file: str = None
    ) -> List[Dict]:
        """
        Разбить документ на умные чанки
        
        Args:
            markdown_text: Текст markdown документа
            source_file: Имя исходного файла (для метаданных)
        
        Returns:
            List[Dict]: Список чанков с метаданными
        """
        logger.info(f"Начинаем умное разбиение документа: {source_file or 'unknown'}")
        
        # Удаляем base64 изображения (они будут обработаны отдельно)
        markdown_text = self._remove_base64_images(markdown_text)
        
        # Парсим структуру документа
        sections = self._parse_document_structure(markdown_text)
        
        # Создаем чанки
        chunks = []
        for section in sections:
            section_chunks = self._chunk_section(section, source_file)
            chunks.extend(section_chunks)
        
        logger.info(f"Создано {len(chunks)} умных чанков")
        return chunks
    
    def _remove_base64_images(self, text: str) -> str:
        """Удалить base64 изображения из текста"""
        # Паттерн для base64 изображений в markdown
        pattern = r'!\[.*?\]\(data:image/[^;]+;base64,[A-Za-z0-9+/=]+\)'
        text = re.sub(pattern, '[ИЗОБРАЖЕНИЕ УДАЛЕНО]', text)
        return text
    
    def _parse_document_structure(self, text: str) -> List[Dict]:
        """
        Парсинг структуры документа по заголовкам и таблицам
        
        Returns:
            List[Dict]: Секции документа с метаданными
        """
        sections = []
        lines = text.split('\n')
        
        current_section = {
            'heading_path': [],  # Путь заголовков
            'content': [],       # Строки контента
            'has_table': False,  # Есть ли таблица
            'table_type': None   # Тип таблицы
        }
        
        heading_stack = []  # Стек заголовков для построения пути
        in_table = False
        table_lines = []
        
        for line in lines:
            # Обработка заголовков
            heading_match = re.match(r'^(#{1,6})\s+(.+)$', line)
            if heading_match:
                level = len(heading_match.group(1))
                title = heading_match.group(2).strip()
                
                # Обновляем стек заголовков
                heading_stack = heading_stack[:level-1]
                heading_stack.append(title)
                
                # Сохраняем предыдущую секцию если есть контент
                if current_section['content']:
                    sections.append(current_section.copy())
                
                # Начинаем новую секцию
                current_section = {
                    'heading_path': heading_stack.copy(),
                    'content': [line],
                    'has_table': False,
                    'table_type': None
                }
                continue
            
            # Обработка таблиц
            if self._is_table_line(line):
                if not in_table:
                    in_table = True
                    table_lines = []
                table_lines.append(line)
            elif in_table:
                # Таблица закончилась
                if len(table_lines) >= self.min_table_rows:
                    # Это настоящая таблица - сохраняем как отдельную секцию
                    table_content = '\n'.join(table_lines)
                    table_type = self._detect_table_type(table_content)
                    
                    sections.append({
                        'heading_path': heading_stack.copy(),
                        'content': table_lines,
                        'has_table': True,
                        'table_type': table_type
                    })
                
                in_table = False
                table_lines = []
                current_section['content'].append(line)
            else:
                current_section['content'].append(line)
        
        # Сохраняем последнюю секцию
        if current_section['content']:
            sections.append(current_section)
        
        # Обрабатываем оставшуюся таблицу
        if in_table and len(table_lines) >= self.min_table_rows:
            table_content = '\n'.join(table_lines)
            table_type = self._detect_table_type(table_content)
            sections.append({
                'heading_path': heading_stack.copy(),
                'content': table_lines,
                'has_table': True,
                'table_type': table_type
            })
        
        return sections
    
    def _is_table_line(self, line: str) -> bool:
        """Проверка является ли строка частью markdown таблицы"""
        stripped = line.strip()
        if not stripped:
            return False
        
        # Markdown таблица содержит | символы
        if '|' in stripped:
            return True
        
        return False
    
    def _detect_table_type(self, table_content: str) -> str:
        """
        Определить тип таблицы по содержимому
        
        Returns:
            str: Тип таблицы для метаданных
        """
        lower_content = table_content.lower()
        
        # Таблицы пенсионного возраста
        if any(keyword in lower_content for keyword in ['год рождения', 'возраст', '1959', '1960', '1961']):
            return 'retirement_age'
        
        # Таблицы индексации
        if any(keyword in lower_content for keyword in ['индексация', 'процент', '2024', '2025', '2026']):
            return 'indexation'
        
        # Таблицы льгот
        if any(keyword in lower_content for keyword in ['льгота', 'скидка', 'освобождение', 'налог']):
            return 'benefits'
        
        # Таблицы стажа
        if any(keyword in lower_content for keyword in ['стаж', 'год', 'коэффициент', 'ипк']):
            return 'experience'
        
        # Таблицы размеров пенсий
        if any(keyword in lower_content for keyword in ['размер', 'рублей', 'минимум', 'максимум']):
            return 'pension_amount'
        
        return 'general'
    
    def _chunk_large_table(
        self,
        content_text: str,
        heading_path: List[str],
        source_file: str,
        table_type: str
    ) -> List[Dict]:
        """
        Разбить большую таблицу на части с сохранением целостности
        
        Если таблица маленькая - возвращает один чанк
        Если большая - разбивает на части, каждая с заголовком таблицы
        
        Args:
            content_text: Текст таблицы
            heading_path: Путь заголовков
            source_file: Имя файла
            table_type: Тип таблицы
        
        Returns:
            List[Dict]: Список чанков (одна или несколько частей таблицы)
        """
        # Генерируем уникальный ID таблицы
        import hashlib
        table_id = hashlib.md5(
            (source_file + str(heading_path) + content_text[:100]).encode()
        ).hexdigest()[:12]
        
        # Разбиваем таблицу на строки
        lines = content_text.split('\n')
        
        # Находим заголовок таблицы (первые 2-3 строки)
        header_lines = []
        content_lines = []
        
        for i, line in enumerate(lines):
            if i < 3 and '|' in line:
                header_lines.append(line)
            elif header_lines and '|' in line:
                content_lines.append(line)
        
        # Если заголовок не найден, считаем что вся таблица - контент
        if not header_lines:
            header_lines = lines[:1] if lines else []
            content_lines = lines[1:] if len(lines) > 1 else []
        
        header_text = '\n'.join(header_lines)
        heading_path_str = ' > '.join(heading_path) if heading_path else ''
        heading_path_size = len(heading_path_str) + 4  # +4 для "\n\n"
        
        # Максимальный размер для контента части (БЕЗ heading_path)
        # MAX_CHARS_SAFE = 950
        # Нужно оставить место для heading_path и ДОСТАТОЧНЫЙ запас
        max_part_size = self.MAX_CHARS_SAFE - heading_path_size - 250  # -250 безопасный запас
        
        # Если таблица маленькая - один чанк
        # Проверяем что content + heading_path влезут
        if len(content_text) + heading_path_size <= self.MAX_CHARS_SAFE:
            return [self._create_chunk(
                content=content_text,
                heading_path=heading_path,
                source_file=source_file,
                has_table=True,
                table_type=table_type,
                table_id=table_id,
                table_part=1,
                total_parts=1
            )]
        
        # Большая таблица - разбиваем на части
        logger.warning(
            f"Большая таблица ({len(content_text)} символов) будет разбита на части. "
            f"При поиске все части будут автоматически объединены."
        )
        
        chunks = []
        current_part_lines = []
        # Начальный размер = header + \n
        current_size = len(header_text) + 1
        
        for line in content_lines:
            line_size = len(line) + 1  # +1 для \n
            
            # Проверяем не превысим ли мы лимит
            if current_size + line_size > max_part_size and current_part_lines:
                # Создаём часть таблицы
                part_content = header_text + '\n' + '\n'.join(current_part_lines)
                
                # Проверка что часть не слишком большая (но с учётом что heading_path будет добавлен)
                if len(part_content) + heading_path_size > self.MAX_CHARS_SAFE:
                    logger.warning(f"⚠️ Часть таблицы {len(part_content)} + heading {heading_path_size} превышает {self.MAX_CHARS_SAFE}")
                
                chunks.append({
                    'content': part_content,
                    'lines': current_part_lines.copy()
                })
                
                # Начинаем новую часть
                current_part_lines = [line]
                current_size = len(header_text) + 1 + line_size
            else:
                current_part_lines.append(line)
                current_size += line_size
        
        # Последняя часть
        if current_part_lines:
            part_content = header_text + '\n' + '\n'.join(current_part_lines)
            chunks.append({
                'content': part_content,
                'lines': current_part_lines
            })
        
        # Создаём чанки с метаданными о частях
        total_parts = len(chunks)
        result_chunks = []
        
        for part_num, chunk_data in enumerate(chunks, 1):
            result_chunks.append(self._create_chunk(
                content=chunk_data['content'],
                heading_path=heading_path,
                source_file=source_file,
                has_table=True,
                table_type=table_type,
                table_id=table_id,
                table_part=part_num,
                total_parts=total_parts
            ))
        
        logger.info(
            f"✂️  Таблица разбита на {total_parts} частей (table_id: {table_id})"
        )
        
        return result_chunks
    
    def _chunk_section(self, section: Dict, source_file: str = None) -> List[Dict]:
        """
        Разбить секцию на чанки
        
        Args:
            section: Секция документа
            source_file: Имя файла
        
        Returns:
            List[Dict]: Чанки с метаданными
        """
        content_text = '\n'.join(section['content'])
        
        # Если это таблица - проверяем размер
        if section['has_table']:
            return self._chunk_large_table(
                content_text=content_text,
                heading_path=section['heading_path'],
                source_file=source_file,
                table_type=section['table_type']
            )
        
        # Для обычного контента разбиваем по размеру
        chunks = []
        
        # Debug: логируем большие секции
        if len(content_text) > 10000:
            logger.warning(
                f"Большая секция ({len(content_text)} символов) будет разбита. "
                f"heading_path: {' > '.join(section['heading_path']) if section['heading_path'] else 'none'}, "
                f"heading_overhead: {len(' > '.join(section['heading_path'])) if section['heading_path'] else 0}"
            )
        
        # Если контент маленький - один чанк
        if len(content_text) <= self.chunk_size:
            chunks.append(self._create_chunk(
                content=content_text,
                heading_path=section['heading_path'],
                source_file=source_file
            ))
            return chunks
        
        # Разбиваем длинный контент
        # Учитываем размер heading_path который будет добавлен в _create_chunk
        heading_path_str = ' > '.join(section['heading_path']) if section['heading_path'] else ''
        heading_overhead = len(heading_path_str) + 4  # +4 для \n\n
        
        # Эффективный размер чанка: финальный чанк должен быть < MAX_CHARS_SAFE
        # MAX_CHARS_SAFE = heading_overhead + content_size + запас
        # ВАЖНО: Увеличен запас до 250, чтобы учесть overlap и длинные слова
        effective_chunk_size = self.MAX_CHARS_SAFE - heading_overhead - 250  # -250 безопасный запас
        
        # Не превышаем оригинальный chunk_size (если heading короткий)
        if effective_chunk_size > self.chunk_size:
            effective_chunk_size = self.chunk_size
        
        # Минимум 50 символов для контента (было 200)
        if effective_chunk_size < 50:
            effective_chunk_size = 50
            logger.warning(
                f"Очень длинный heading_path ({len(heading_path_str)} символов), "
                f"контент чанков будет минимальным (50 символов)"
            )
        
        words = content_text.split()
        current_chunk = []
        current_length = 0
        
        for word in words:
            word_length = len(word) + 1  # +1 для пробела
            
            # КРИТИЧНО: Проверяем размер САМОГО слова!
            # Если слово огромное (таблица без пробелов), разбиваем его
            if word_length > effective_chunk_size:
                logger.warning(
                    f"⚠️ Огромное 'слово' {word_length} символов (> {effective_chunk_size}). "
                    f"Это скорее всего таблица/строка без пробелов. Разбиваем на части."
                )
                
                # Сохраняем текущий чанк если есть
                if current_chunk:
                    chunk_text = ' '.join(current_chunk)
                    chunks.append(self._create_chunk(
                        content=chunk_text,
                        heading_path=section['heading_path'],
                        source_file=source_file
                    ))
                    current_chunk = []
                    current_length = 0
                
                # Разбиваем огромное слово на части по effective_chunk_size символов
                # Генерируем уникальный ID для этого огромного слова
                import hashlib
                huge_word_id = hashlib.md5(
                    (word[:1000] + str(len(word))).encode()
                ).hexdigest()[:12]
                
                # Вычисляем общее количество частей
                total_parts = (len(word) + effective_chunk_size - 1) // effective_chunk_size
                
                logger.info(
                    f"   Разбиваем на {total_parts} частей (ID: {huge_word_id}). "
                    f"При поиске все части будут автоматически собраны!"
                )
                
                # Создаем части с метаданными для автоматической сборки
                for part_num, start_pos in enumerate(range(0, len(word), effective_chunk_size), 1):
                    part = word[start_pos:start_pos + effective_chunk_size]
                    chunks.append(self._create_chunk(
                        content=part,
                        heading_path=section['heading_path'],
                        source_file=source_file,
                        has_table=True,              # Помечаем как таблицу
                        table_type='huge_content',   # Специальный тип
                        table_id=huge_word_id,       # Уникальный ID
                        table_part=part_num,         # Номер части
                        total_parts=total_parts      # Всего частей
                    ))
                
                # Продолжаем с пустым чанком
                continue
            
            if current_length + word_length > effective_chunk_size and current_chunk:
                # Сохраняем текущий чанк
                chunk_text = ' '.join(current_chunk)
                
                # Debug для больших секций - показываем первые 10 чанков
                if len(content_text) > 10000 and len(chunks) < 10:
                    logger.info(f"Чанк #{len(chunks)+1}: size={len(chunk_text)}, effective_size={effective_chunk_size}")
                
                chunks.append(self._create_chunk(
                    content=chunk_text,
                    heading_path=section['heading_path'],
                    source_file=source_file
                ))
                
                # Начинаем новый с overlap (overlap в СИМВОЛАХ, а не словах!)
                # Берём слова пока не наберём chunk_overlap символов
                overlap_words = []
                overlap_length = 0
                for w in reversed(current_chunk):
                    w_len = len(w) + 1
                    if overlap_length + w_len > self.chunk_overlap:
                        break
                    overlap_words.insert(0, w)
                    overlap_length += w_len
                
                current_chunk = overlap_words + [word]
                current_length = sum(len(w) + 1 for w in current_chunk)
            else:
                current_chunk.append(word)
                current_length += word_length
        
        # Сохраняем последний чанк
        if current_chunk:
            chunk_text = ' '.join(current_chunk)
            chunks.append(self._create_chunk(
                content=chunk_text,
                heading_path=section['heading_path'],
                source_file=source_file
            ))
        
        # Debug: логируем результат для больших секций
        if len(content_text) > 10000:
            sizes = [len(c['content']) for c in chunks]
            logger.info(
                f"Большая секция разбита на {len(chunks)} чанков. "
                f"Размеры: мин={min(sizes) if sizes else 0}, макс={max(sizes) if sizes else 0}, средний={sum(sizes)//len(sizes) if sizes else 0}"
            )
        
        return chunks
    
    def _create_chunk(
        self,
        content: str,
        heading_path: List[str],
        source_file: str = None,
        has_table: bool = False,
        table_type: str = None,
        table_id: str = None,
        table_part: int = None,
        total_parts: int = None
    ) -> Dict:
        """
        Создать чанк с полными метаданными
        
        Returns:
            Dict: Чанк с контекстом и метаданными
        """
        # Формируем полный контекст
        context_parts = []
        
        # Добавляем путь заголовков
        heading_context = ''
        if heading_path:
            heading_context = ' > '.join(heading_path)
            context_parts.append(heading_context)
        
        # Добавляем контент
        context_parts.append(content)
        
        full_content = '\n\n'.join(context_parts)
        
        # КРИТИЧЕСКИ ВАЖНО: Проверяем лимит GigaChat API
        # ⚠️ НЕ ОБРЕЗАЕМ! Вместо этого логируем ошибку - это баг в логике разбиения
        if len(full_content) > self.MAX_CHARS_SAFE:
            logger.error(
                f"❌ ОШИБКА РАЗБИЕНИЯ! Чанк {len(full_content)} символов превышает лимит {self.MAX_CHARS_SAFE}. "
                f"heading_path: {len(heading_context)} символов, content: {len(content)} символов. "
                f"Это НЕ должно происходить! Проверьте логику _chunk_section."
            )
            # Принудительное обрезание только как последняя мера (не должно использоваться!)
            available_space = self.MAX_CHARS_SAFE - len(heading_context) - 4
            if available_space > 50:
                content = content[:available_space - 3] + '...'
                full_content = '\n\n'.join([heading_context, content]) if heading_context else content
                logger.warning(f"⚠️ Экстренное обрезание: сохранено {len(content)} из {len(content) + 3} символов")
            else:
                full_content = full_content[:self.MAX_CHARS_SAFE - 3] + '...'
                logger.warning(f"⚠️ Критическое обрезание: heading_path слишком длинный")
        
        # Метаданные
        metadata = {
            'source': source_file or 'unknown',
            'heading_path': ' > '.join(heading_path) if heading_path else '',
            'section': heading_path[0] if heading_path else '',
            'subsection': heading_path[-1] if len(heading_path) > 1 else '',
            'has_table': has_table,
            'table_type': table_type or 'none',
            'chunk_size': len(full_content),
            # Метаданные для разбитых таблиц
            'table_id': table_id or 'none',
            'table_part': table_part or 0,
            'total_parts': total_parts or 1
        }
        
        return {
            'content': full_content,
            'metadata': metadata
        }


    def chunk_html_document(
        self,
        structured_doc: Dict,
        document_id: str = None,
        doc_uuid: str = None
    ) -> List[Dict]:
        """
        Разбить HTML документ (структурированный JSON) на чанки
        
        Args:
            structured_doc: Структурированный документ от HTMLParser
            document_id: ID документа (например, "p1_index.html")
            doc_uuid: UUID документа для связи с documents.json
            
        Returns:
            List[Dict]: Список чанков с метаданными
        """
        logger.debug(f"Разбиение HTML документа: {structured_doc.get('title', 'unknown')}")
        
        chunks = []
        title = structured_doc.get('title', '')
        source = structured_doc.get('source', '')
        sections = structured_doc.get('sections', [])
        
        for section in sections:
            section_chunks = self._chunk_html_section(
                section=section,
                title=title,
                source=source,
                document_id=document_id,
                doc_uuid=doc_uuid
            )
            chunks.extend(section_chunks)
        
        logger.debug(f"Создано {len(chunks)} чанков из HTML документа")
        return chunks
    
    def _chunk_html_section(
        self,
        section: Dict,
        title: str,
        source: str,
        document_id: str,
        doc_uuid: str
    ) -> List[Dict]:
        """Разбить одну секцию HTML документа"""
        chunks = []
        
        heading = section.get('heading', '')
        heading_path = section.get('heading_path', heading)
        level = section.get('level', 1)
        paragraphs = section.get('paragraphs', [])
        tables = section.get('tables', [])
        lists = section.get('lists', [])
        
        # 1. Обработка таблиц (приоритет - таблицы не разбиваются)
        for table_idx, table in enumerate(tables):
            table_chunks = self.chunk_table_structured(
                table=table,
                heading_path=heading_path,
                source=source,
                document_id=document_id,
                doc_uuid=doc_uuid
            )
            chunks.extend(table_chunks)
        
        # 2. Обработка параграфов
        if paragraphs:
            # Объединяем параграфы в один текст (с защитой от None)
            clean_paragraphs = [str(p) for p in paragraphs if p]
            text_content = '\n\n'.join(clean_paragraphs)
            
            # Добавляем списки (с защитой от None)
            if lists:
                for list_items in lists:
                    if list_items:
                        clean_items = [str(item) for item in list_items if item]
                        if clean_items:
                            text_content += '\n\n' + '\n'.join(['- ' + item for item in clean_items])
            
            # Проверяем что текст не пустой
            if text_content.strip():
                # Разбиваем текст на чанки
                text_chunks = self._chunk_text_content(
                    text=text_content,
                    heading_path=heading_path,
                    source=source,
                    document_id=document_id,
                    doc_uuid=doc_uuid,
                    content_type='text'
                )
                chunks.extend(text_chunks)
        
        return chunks
    
    def chunk_table_structured(
        self,
        table: Dict,
        heading_path: str,
        source: str,
        document_id: str,
        doc_uuid: str
    ) -> List[Dict]:
        """
        Разбить таблицу на чанки с сохранением структуры
        
        Стратегия:
        - Маленькая таблица (<20 строк) → 1 чанк
        - Большая таблица → разбиваем по строкам, сохраняя заголовки в каждом чанке
        - Таблицы с изображениями → помечаем для Vision обработки
        """
        caption = table.get('caption', '')
        
        # ПРОВЕРКА: таблица требует Vision обработки?
        if table.get('needs_vision', False):
            logger.info(f"📷 Таблица с изображениями помечена для Vision: {caption or 'Без названия'}")
            
            # Возвращаем специальный чанк-маркер для Vision обработки
            return [{
                'content': f"{heading_path}\n\n[ТАБЛИЦА С ИЗОБРАЖЕНИЯМИ - ТРЕБУЕТ VISION ОБРАБОТКИ]\nЗаголовок: {caption}\nИзображений: {table.get('image_count', 0)}",
                'metadata': {
                    'source': source,
                    'document_id': document_id,
                    'doc_uuid': doc_uuid,
                    'heading_path': heading_path,
                    'content_type': 'vision_table',
                    'needs_vision': True,
                    'vision_images': table.get('images', []),
                    'caption': caption,
                    'chunk_size': 0,
                    'has_table': True
                }
            }]
        
        # Обычная обработка текстовых таблиц
        headers = table.get('headers', [])
        rows = table.get('rows', [])
        row_count = table.get('row_count', len(rows))
        column_count = table.get('column_count', len(headers))
        
        # Формируем текстовое представление заголовков
        header_text = ' | '.join(headers)
        
        # Рассчитываем размер заголовка
        header_size = len(caption) + len(header_text) + len(heading_path) + 100
        
        # Максимальный размер для строк
        max_rows_size = self.MAX_CHARS_SAFE - header_size - 250
        
        # Если таблица маленькая - один чанк
        table_text = self._format_table_text(caption, headers, rows)
        
        if len(table_text) + len(heading_path) < self.MAX_CHARS_SAFE - 250:
            # Таблица влезает целиком
            return [{
                'content': f"{heading_path}\n\n{table_text}",
                'metadata': {
                    'source': source,
                    'document_id': document_id,
                    'doc_uuid': doc_uuid,
                    'heading_path': heading_path,
                    'content_type': 'table',
                    'chunk_size': len(table_text),
                    'has_table': True,
                    'table_caption': caption,
                    'table_rows': row_count,
                    'table_columns': column_count
                }
            }]
        
        # Большая таблица - разбиваем по строкам
        logger.debug(f"Таблица большая ({row_count} строк), разбиваем на части")
        
        chunks = []
        rows_per_chunk = 15  # Строк на чанк
        
        for i in range(0, len(rows), rows_per_chunk):
            chunk_rows = rows[i:i + rows_per_chunk]
            part_number = i // rows_per_chunk + 1
            total_parts = (len(rows) + rows_per_chunk - 1) // rows_per_chunk
            
            part_caption = f"{caption} (часть {part_number}/{total_parts})" if caption else f"Таблица (часть {part_number}/{total_parts})"
            
            part_text = self._format_table_text(part_caption, headers, chunk_rows)
            
            chunks.append({
                'content': f"{heading_path}\n\n{part_text}",
                'metadata': {
                    'source': source,
                    'document_id': document_id,
                    'doc_uuid': doc_uuid,
                    'heading_path': heading_path,
                    'content_type': 'table',
                    'chunk_size': len(part_text),
                    'has_table': True,
                    'table_caption': caption,
                    'table_part': f"{part_number}/{total_parts}",
                    'table_rows': len(chunk_rows),
                    'table_columns': column_count
                }
            })
        
        logger.success(f"✅ Таблица разбита на {len(chunks)} частей")
        return chunks
    
    def _format_table_text(self, caption: str, headers: List[str], rows: List[List[str]]) -> str:
        """Форматирование таблицы в текстовый вид"""
        lines = []
        
        if caption:
            lines.append(f"**{caption}**")
            lines.append("")
        
        # Заголовки
        lines.append("| " + " | ".join(headers) + " |")
        lines.append("|" + "|".join(["---" for _ in headers]) + "|")
        
        # Строки
        for row in rows:
            # Дополняем строку до нужного количества столбцов
            while len(row) < len(headers):
                row.append('')
            lines.append("| " + " | ".join([str(cell) for cell in row[:len(headers)]]) + " |")
        
        return '\n'.join(lines)
    
    def _chunk_text_content(
        self,
        text: str,
        heading_path: str,
        source: str,
        document_id: str,
        doc_uuid: str,
        content_type: str = 'text'
    ) -> List[Dict]:
        """Разбить текстовый контент на чанки"""
        chunks = []
        
        # Защита от некорректного ввода
        if not text or not isinstance(text, str):
            logger.warning(f"⚠️ Передан пустой или некорректный текст в _chunk_text_content")
            return chunks
        
        text = text.strip()
        if not text:
            return chunks
        
        # Эффективный размер чанка с учетом heading_path
        heading_overhead = len(heading_path) + 10
        effective_chunk_size = self.MAX_CHARS_SAFE - heading_overhead - 250
        
        if len(text) <= effective_chunk_size:
            # Текст влезает в один чанк
            return [{
                'content': f"{heading_path}\n\n{text}",
                'metadata': {
                    'source': source,
                    'document_id': document_id,
                    'doc_uuid': doc_uuid,
                    'heading_path': heading_path,
                    'content_type': content_type,
                    'chunk_size': len(text),
                    'has_table': False
                }
            }]
        
        # Разбиваем текст на чанки с overlap
        start = 0
        chunk_num = 0
        
        while start < len(text):
            end = start + effective_chunk_size
            
            # Ищем границу на переносе строки или пробеле
            if end < len(text):
                newline_pos = text.rfind('\n\n', start, end)
                if newline_pos != -1 and newline_pos > start:
                    end = newline_pos
                else:
                    space_pos = text.rfind('. ', start, end)
                    if space_pos != -1 and space_pos > start:
                        end = space_pos + 1
            
            # КРИТИЧЕСКИ ВАЖНО: гарантируем минимальный прогресс
            # Если end слишком близко к start, принудительно увеличиваем
            min_progress = 50  # минимум 50 символов за итерацию
            if end - start < min_progress and end < len(text):
                end = min(start + min_progress, len(text))
            
            chunk_text = text[start:end].strip()
            
            if chunk_text:
                chunks.append({
                    'content': f"{heading_path}\n\n{chunk_text}",
                    'metadata': {
                        'source': source,
                        'document_id': document_id,
                        'doc_uuid': doc_uuid,
                        'heading_path': heading_path,
                        'content_type': content_type,
                        'chunk_size': len(chunk_text),
                        'has_table': False,
                        'chunk_index': chunk_num
                    }
                })
                chunk_num += 1
            
            # Смещаемся с учетом overlap, но ГАРАНТИРУЕМ прогресс вперёд
            if end >= len(text):
                # Дошли до конца текста
                break
            
            # Вычисляем новую позицию с overlap
            new_start = end - self.chunk_overlap
            
            # ГАРАНТИЯ: новая позиция ВСЕГДА впереди текущей
            # Если overlap слишком большой - уменьшаем его для этого перехода
            if new_start <= start:
                new_start = start + min_progress  # Минимальный шаг вперёд БЕЗ потери контекста
            
            start = new_start
        
        return chunks


# Пример использования
if __name__ == '__main__':
    chunker = SmartChunker(chunk_size=800, chunk_overlap=100)
    
    example_md = """
# Пенсионный возраст в России

В 2026 году пенсионный возраст зависит от года рождения.

## Таблица выхода на пенсию

| Год рождения | Пенсионный возраст (мужчины) | Пенсионный возраст (женщины) |
|--------------|------------------------------|------------------------------|
| 1959         | 61 год                       | 56 лет                       |
| 1960         | 62 года                      | 57 лет                       |
| 1961         | 63 года                      | 58 лет                       |

## Досрочная пенсия

Некоторые категории граждан могут выйти на пенсию досрочно.
"""
    
    chunks = chunker.chunk_document(example_md, source_file="test.md")
    
    print(f"Создано {len(chunks)} чанков:\n")
    for i, chunk in enumerate(chunks, 1):
        print(f"Чанк {i}:")
        print(f"  Размер: {chunk['metadata']['chunk_size']}")
        print(f"  Путь: {chunk['metadata']['heading_path']}")
        print(f"  Таблица: {chunk['metadata']['has_table']}")
        if chunk['metadata']['has_table']:
            print(f"  Тип таблицы: {chunk['metadata']['table_type']}")
        print()
