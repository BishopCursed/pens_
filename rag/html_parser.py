"""
HTML Parser - Парсинг HTML документов в структурированный JSON

Особенности:
1. Извлекает иерархию заголовков (h1-h6)
2. Сохраняет структуру таблиц (headers, rows, columns)
3. Очищает от Google Docs мусора (inline styles, специфичные классы)
4. Конвертирует таблицы через pandas для точности
5. Извлекает изображения (alt text для контекста)
"""

import re
import io
from typing import Dict, List, Optional, Tuple
from pathlib import Path
from loguru import logger
import sys

try:
    from bs4 import BeautifulSoup, Tag
    import pandas as pd
except ImportError:
    logger.error("Требуются библиотеки: beautifulsoup4, lxml, pandas")
    logger.error("Установите: pip install beautifulsoup4 lxml pandas")
    sys.exit(1)

# Настройка логирования
logger.remove()
logger.add(sys.stderr, level="INFO")


class HTMLParser:
    """Парсер HTML документов в структурированный формат"""
    
    # Теги для удаления (не несут смысловой нагрузки)
    REMOVE_TAGS = ['style', 'script', 'meta', 'link', 'noscript']
    
    # Теги заголовков в порядке приоритета
    HEADING_TAGS = ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']
    
    def __init__(self):
        """Инициализация парсера"""
        logger.info("HTMLParser инициализирован")
    
    def parse_file(self, html_path: Path) -> Dict:
        """
        Парсинг HTML файла в структурированный формат
        
        Args:
            html_path: Путь к HTML файлу
            
        Returns:
            Структурированный документ в формате:
            {
                'title': str,
                'source': str,
                'sections': [
                    {
                        'heading': str,
                        'level': int,
                        'heading_path': str,  # "Раздел 1 > Подраздел 1.1"
                        'content': str,       # Весь текст секции
                        'paragraphs': List[str],
                        'tables': List[Dict],
                        'lists': List[List[str]],
                        'images': List[Dict]
                    }
                ]
            }
        """
        logger.info(f"Парсинг HTML файла: {html_path.name}")
        
        try:
            # Читаем файл
            with open(html_path, 'r', encoding='utf-8') as f:
                html_content = f.read()
            
            # Парсим HTML
            soup = BeautifulSoup(html_content, 'lxml')
            
            # Очищаем от мусора
            soup = self.clean_html(soup)
            
            # Извлекаем заголовок
            title = self._extract_title(soup)
            
            # Извлекаем секции
            sections = self.extract_sections(soup)
            
            result = {
                'title': title,
                'source': str(html_path),
                'sections': sections
            }
            
            logger.success(f"✅ Парсинг завершён: {len(sections)} секций, заголовок: {title[:50]}...")
            return result
            
        except Exception as e:
            logger.error(f"❌ Ошибка парсинга {html_path}: {e}")
            raise
    
    def parse_html_string(self, html_string: str, source: str = "API") -> Dict:
        """
        Парсинг HTML строки (для API контента)
        
        Args:
            html_string: HTML контент как строка
            source: Источник данных (для метаданных)
            
        Returns:
            Структурированный документ
        """
        logger.debug(f"Парсинг HTML строки из источника: {source}")
        
        try:
            soup = BeautifulSoup(html_string, 'lxml')
            soup = self.clean_html(soup)
            
            title = self._extract_title(soup)
            sections = self.extract_sections(soup)
            
            return {
                'title': title,
                'source': source,
                'sections': sections
            }
        except Exception as e:
            logger.error(f"❌ Ошибка парсинга HTML строки: {e}")
            raise
    
    def clean_html(self, soup: BeautifulSoup) -> BeautifulSoup:
        """
        Очистка HTML от мусора
        
        Args:
            soup: BeautifulSoup объект
            
        Returns:
            Очищенный BeautifulSoup объект
        """
        # Удаляем ненужные теги
        for tag_name in self.REMOVE_TAGS:
            for tag in soup.find_all(tag_name):
                tag.decompose()
        
        # Удаляем все атрибуты стилей (Google Docs добавляет много inline CSS)
        for tag in soup.find_all(True):
            # Сохраняем только важные атрибуты
            if tag.name in ['a']:  # ссылки
                attrs_to_keep = {'href'}
            elif tag.name in ['img']:  # изображения
                attrs_to_keep = {'src', 'alt'}
            elif tag.name in ['table', 'th', 'td']:  # таблицы
                attrs_to_keep = {'colspan', 'rowspan'}
            else:
                attrs_to_keep = set()
            
            # Удаляем все кроме нужных
            tag.attrs = {k: v for k, v in tag.attrs.items() if k in attrs_to_keep}
        
        return soup
    
    def extract_sections(self, soup: BeautifulSoup) -> List[Dict]:
        """
        Извлечение секций документа с иерархией заголовков
        
        Args:
            soup: BeautifulSoup объект
            
        Returns:
            Список секций с контентом
        """
        sections = []
        current_section = None
        heading_path = []  # Стек для отслеживания иерархии заголовков
        
        # Получаем body или весь документ
        body = soup.find('body') or soup
        
        for element in body.children:
            if not isinstance(element, Tag):
                continue
            
            # Проверяем, является ли элемент заголовком
            if element.name in self.HEADING_TAGS:
                # Сохраняем предыдущую секцию
                if current_section:
                    sections.append(current_section)
                
                # Определяем уровень заголовка (h1=1, h2=2, ...)
                level = int(element.name[1])
                heading_text = element.get_text(strip=True)
                
                # Обновляем путь заголовков (иерархия)
                while heading_path and heading_path[-1]['level'] >= level:
                    heading_path.pop()
                
                heading_path.append({'level': level, 'text': heading_text})
                
                # Формируем полный путь заголовка
                full_path = ' > '.join([h['text'] for h in heading_path])
                
                # Создаём новую секцию
                current_section = {
                    'heading': heading_text,
                    'level': level,
                    'heading_path': full_path,
                    'content': '',
                    'paragraphs': [],
                    'tables': [],
                    'lists': [],
                    'images': []
                }
                
            elif current_section is not None:
                # Добавляем контент в текущую секцию
                self._add_element_to_section(element, current_section)
        
        # Добавляем последнюю секцию
        if current_section:
            sections.append(current_section)
        
        # Если секций нет (нет заголовков), создаём одну общую секцию
        if not sections:
            sections.append({
                'heading': 'Документ',
                'level': 1,
                'heading_path': 'Документ',
                'content': body.get_text(separator='\n', strip=True),
                'paragraphs': [p.get_text(strip=True) for p in body.find_all('p')],
                'tables': self.extract_tables(body),
                'lists': self._extract_lists(body),
                'images': self._extract_images(body)
            })
        
        return sections
    
    def _add_element_to_section(self, element: Tag, section: Dict):
        """Добавить элемент в секцию"""
        if element.name == 'p':
            text = element.get_text(strip=True)
            if text:
                section['paragraphs'].append(text)
                section['content'] += text + '\n'
        
        elif element.name == 'table':
            tables = self.extract_tables(element)
            section['tables'].extend(tables)
            # Добавляем текстовое представление таблицы
            for table in tables:
                section['content'] += f"\n[Таблица: {table.get('caption', 'Без названия')}]\n"
        
        elif element.name in ['ul', 'ol']:
            list_items = self._extract_list(element)
            if list_items:
                section['lists'].append(list_items)
                section['content'] += '\n'.join(['- ' + item for item in list_items]) + '\n'
        
        elif element.name == 'img':
            img_data = self._extract_image(element)
            if img_data:
                section['images'].append(img_data)
                section['content'] += f"[Изображение: {img_data.get('alt', 'Без описания')}]\n"
    
    def extract_tables(self, element) -> List[Dict]:
        """
        Извлечение таблиц с сохранением структуры
        
        Args:
            element: BeautifulSoup элемент или Tag
            
        Returns:
            Список таблиц в формате:
            {
                'caption': str,
                'headers': List[str],
                'rows': List[List[str]],
                'dataframe': DataFrame  # для дальнейшей обработки
            }
        """
        tables = []
        
        # Если передан один элемент table
        if isinstance(element, Tag) and element.name == 'table':
            table_elements = [element]
        else:
            # Ищем все таблицы
            table_elements = element.find_all('table')
        
        for table in table_elements:
            try:
                # Извлекаем caption
                caption_tag = table.find('caption')
                caption = caption_tag.get_text(strip=True) if caption_tag else ''
                
                # Используем pandas для парсинга таблицы
                # pandas отлично справляется со сложными таблицами
                try:
                    dfs = pd.read_html(io.StringIO(str(table)))
                    if not dfs:
                        continue
                    
                    df = dfs[0]
                    
                    # Конвертируем в наш формат
                    headers = df.columns.tolist()
                    rows = df.values.tolist()
                    
                    # Очищаем NaN
                    rows = [[str(cell) if pd.notna(cell) else '' for cell in row] for row in rows]
                    headers = [str(h) if pd.notna(h) else f'Column_{i}' for i, h in enumerate(headers)]
                    
                    tables.append({
                        'caption': caption,
                        'headers': headers,
                        'rows': rows,
                        'row_count': len(rows),
                        'column_count': len(headers)
                    })
                    
                except Exception as e:
                    # Пропускаем ожидаемые ошибки (таблицы только с картинками, пустые таблицы)
                    error_msg = str(e)
                    if "No tables found" in error_msg or "No such file or directory" in error_msg:
                        logger.debug(f"Таблица не содержит текстовых данных, проверяем изображения")
                    else:
                        logger.warning(f"⚠️ pandas не смог обработать таблицу: {e}")
                    
                    # Fallback: ручной парсинг
                    table_data = self._parse_table_manually(table)
                    if table_data:
                        table_data['caption'] = caption
                        tables.append(table_data)
                    else:
                        # Проверяем, содержит ли таблица изображения
                        table_with_images = self._check_table_for_images(table, caption)
                        if table_with_images:
                            tables.append(table_with_images)
                            logger.info(f"✅ Таблица с изображениями помечена для Vision обработки")
                        else:
                            logger.debug(f"Таблица пропущена (нет текстовых данных и изображений)")
            
            except Exception as e:
                logger.error(f"❌ Ошибка извлечения таблицы: {e}")
                continue
        
        return tables
    
    def _check_table_for_images(self, table: Tag, caption: str) -> Optional[Dict]:
        """
        Проверить таблицу на наличие изображений и пометить для Vision обработки
        
        Args:
            table: BeautifulSoup Tag таблицы
            caption: Заголовок таблицы
            
        Returns:
            Dict с метаданными для Vision обработки или None
        """
        # Находим все изображения в таблице
        images_in_table = table.find_all('img')
        
        if not images_in_table:
            return None
        
        # Собираем информацию об изображениях
        image_data = []
        for img in images_in_table:
            src = img.get('src', '')
            alt = img.get('alt', '')
            
            if src:
                image_data.append({
                    'src': src,
                    'alt': alt,
                    'is_base64': src.startswith('data:image'),
                    'is_local': not src.startswith(('http://', 'https://', 'data:'))
                })
        
        if not image_data:
            return None
        
        logger.info(f"📷 Найдено {len(image_data)} изображений в таблице: {caption or 'Без названия'}")
        
        return {
            'type': 'image_table',
            'needs_vision': True,
            'caption': caption,
            'images': image_data,
            'image_count': len(image_data),
            'row_count': len(table.find_all('tr')),
            'column_count': 0  # Невозможно определить для таблиц с изображениями
        }
    
    def _parse_table_manually(self, table: Tag) -> Optional[Dict]:
        """Ручной парсинг таблицы (fallback)"""
        try:
            # Извлекаем заголовки
            headers = []
            thead = table.find('thead')
            if thead:
                header_row = thead.find('tr')
                if header_row:
                    headers = [th.get_text(strip=True) for th in header_row.find_all(['th', 'td'])]
            
            # Если заголовков нет в thead, берём первую строку
            if not headers:
                first_row = table.find('tr')
                if first_row:
                    headers = [cell.get_text(strip=True) for cell in first_row.find_all(['th', 'td'])]
            
            # Извлекаем строки
            rows = []
            tbody = table.find('tbody') or table
            for tr in tbody.find_all('tr')[1 if not thead else 0:]:
                row = [td.get_text(strip=True) for td in tr.find_all(['td', 'th'])]
                if row:
                    rows.append(row)
            
            # Проверяем, что таблица содержит текстовые данные (не только пустые ячейки)
            if headers and rows:
                # Проверяем, есть ли хоть одна непустая ячейка
                has_content = any(cell for row in rows for cell in row if cell.strip())
                
                if has_content:
                    return {
                        'headers': headers,
                        'rows': rows,
                        'row_count': len(rows),
                        'column_count': len(headers)
                    }
                else:
                    logger.debug("Таблица содержит только пустые ячейки (вероятно, изображения)")
        except Exception as e:
            logger.error(f"❌ Ошибка ручного парсинга таблицы: {e}")
        
        return None
    
    def _extract_lists(self, element) -> List[List[str]]:
        """Извлечение всех списков из элемента"""
        lists = []
        for list_tag in element.find_all(['ul', 'ol']):
            list_items = self._extract_list(list_tag)
            if list_items:
                lists.append(list_items)
        return lists
    
    def _extract_list(self, list_tag: Tag) -> List[str]:
        """Извлечение элементов списка"""
        items = []
        for li in list_tag.find_all('li', recursive=False):
            text = li.get_text(strip=True)
            if text:
                items.append(text)
        return items
    
    def _extract_images(self, element) -> List[Dict]:
        """Извлечение всех изображений из элемента"""
        images = []
        for img in element.find_all('img'):
            img_data = self._extract_image(img)
            if img_data:
                images.append(img_data)
        return images
    
    def _extract_image(self, img: Tag) -> Optional[Dict]:
        """Извлечение данных изображения"""
        src = img.get('src', '')
        alt = img.get('alt', '')
        
        if not src:
            return None
        
        return {
            'src': src,
            'alt': alt,
            'is_base64': src.startswith('data:image')
        }
    
    def _extract_title(self, soup: BeautifulSoup) -> str:
        """Извлечение заголовка документа"""
        # Пробуем разные варианты
        # 1. <title> тег
        title_tag = soup.find('title')
        if title_tag:
            title = title_tag.get_text(strip=True)
            if title and title not in ['Document', '']:
                return title
        
        # 2. Первый <h1>
        h1 = soup.find('h1')
        if h1:
            return h1.get_text(strip=True)
        
        # 3. <meta property="og:title">
        og_title = soup.find('meta', property='og:title')
        if og_title and og_title.get('content'):
            return og_title['content']
        
        # 4. Первый заголовок любого уровня
        for heading_tag in self.HEADING_TAGS:
            heading = soup.find(heading_tag)
            if heading:
                return heading.get_text(strip=True)
        
        return 'Без названия'
