"""Парсинг данных из API my-pension.ru"""
import requests
from typing import List, Dict, Any, Optional
from loguru import logger
import sys
import time
import re
import base64

from rag.document_loader import Document
from rag.html_parser import HTMLParser

# Настройка логирования
logger.remove()
logger.add(sys.stderr, level="INFO")


class PensionAPIParser:
    """Парсер API my-pension.ru"""
    
    def __init__(
        self,
        api_url: str,
        api_token: str,
        gigachat_client=None,
        use_vision: bool = True
    ):
        """
        Инициализация парсера
        
        Args:
            api_url: URL API
            api_token: Токен авторизации
            gigachat_client: Клиент GigaChat для Vision API
            use_vision: Использовать Vision API для изображений
        """
        self.api_url = api_url
        self.api_token = api_token
        self.headers = {
            'Authorization': api_token,
            'Content-Type': 'application/json'
        }
        self.gigachat_client = gigachat_client
        self.use_vision = use_vision
        
        # Инициализация HTML парсера (вместо html2text)
        self.html_parser = HTMLParser()
        
        logger.info(f"Инициализация PensionAPIParser для {api_url}")
        logger.info(f"Vision API: {'включен' if use_vision and gigachat_client else 'выключен'}")
        logger.info(f"HTML Parser: инициализирован")
    
    def fetch_page(self, page: int = 0) -> Dict[str, Any]:
        """
        Получение одной страницы данных из API
        
        Args:
            page: Номер страницы (нумерация с 0)
            
        Returns:
            Словарь с данными страницы
        """
        try:
            response = requests.post(
                self.api_url,
                json={'page': page},
                headers=self.headers,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Ошибка при запросе страницы {page}: {e}")
            return {}
    
    def fetch_all(
        self,
        delay: float = 1.0,
        filter_types: List[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Получение всех данных из API (все страницы)
        
        Args:
            delay: Задержка между запросами в секундах
            filter_types: Фильтр по типам (3=статьи, 4=новости). По умолчанию [3, 4]
            
        Returns:
            Список всех элементов
        """
        if filter_types is None:
            filter_types = [3, 4]  # Только статьи и новости
        
        all_items = []
        page = 0
        
        logger.info("Начало парсинга данных из API...")
        logger.info(f"Фильтр по типам: {filter_types}")
        
        while True:
            logger.info(f"Загрузка страницы {page}...")
            data = self.fetch_page(page)
            
            # Используем 'list' из ответа API (проверено 2026-01-23)
            items = data.get('list', [])
            total = data.get('total', 0)
            
            if not items:
                logger.info("Пустой массив list, завершение парсинга")
                break
            
            # Фильтруем по типу и наличию контента
            filtered_items = [
                item for item in items
                if item.get('type') in filter_types and item.get('content')
            ]
            
            all_items.extend(filtered_items)
            logger.info(
                f"Загружено {len(filtered_items)} элементов (из {len(items)} на странице). "
                f"Всего: {len(all_items)}/{total}"
            )
            
            # Проверка условия завершения
            if total > 0 and len(all_items) >= total:
                logger.info("Достигнут лимит total, завершение парсинга")
                break
            
            # Если страница пустая или меньше ожидаемого - последняя страница
            if len(items) == 0:
                break
            
            page += 1
            time.sleep(delay)  # Задержка между запросами
        
        logger.info(f"Парсинг завершен. Всего загружено: {len(all_items)} элементов")
        return all_items
    
    def fetch_incremental(
        self,
        last_update_time: str = None,
        delay: float = 1.0,
        filter_types: List[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Получение только новых/обновлённых элементов из API
        
        Args:
            last_update_time: Временная метка последнего обновления (ISO format)
            delay: Задержка между запросами в секундах
            filter_types: Фильтр по типам (3=статьи, 4=новости)
            
        Returns:
            Список новых/обновлённых элементов
        """
        if filter_types is None:
            filter_types = [3, 4]
        
        logger.info(f"Инкрементальная загрузка из API (после {last_update_time})")
        
        all_items = self.fetch_all(delay=delay, filter_types=filter_types)
        
        # Фильтруем только новые/обновлённые
        if last_update_time:
            new_items = [
                item for item in all_items
                if item.get('updated_at', '') > last_update_time or
                   item.get('created_at', '') > last_update_time
            ]
            logger.info(f"Найдено {len(new_items)} новых/обновлённых элементов (из {len(all_items)} всего)")
            return new_items
        
        return all_items
    
    def items_to_documents(self, items: List[Dict[str, Any]]) -> List[Dict]:
        """
        Преобразование элементов API в структурированные документы
        
        Процесс:
        1. HTML → Структурированный JSON (HTMLParser)
        2. Извлечение изображений (URL и inline)
        3. Обработка изображений через Vision API
        4. Сохранение временных меток
        
        Args:
            items: Список элементов из API
            
        Returns:
            Список структурированных документов
        """
        documents = []
        
        for i, item in enumerate(items, 1):
            logger.info(f"Обработка элемента {i}/{len(items)}: {item.get('name', 'Без названия')[:50]}...")
            
            try:
                # Извлекаем данные
                title = item.get('name', 'Без названия')
                content_html = item.get('content', '')
                short_content = item.get('short_content', '')
                
                # Обрабатываем изображения в HTML
                if self.use_vision and self.gigachat_client:
                    content_html = self._process_html_images(content_html, title)
                else:
                    # Просто удаляем изображения если Vision отключен
                    content_html = re.sub(r'<img[^>]*>', '[ИЗОБРАЖЕНИЕ]', content_html)
                    content_html = re.sub(r'<figure[^>]*>.*?</figure>', '[ИЗОБРАЖЕНИЕ]', content_html, flags=re.DOTALL)
                
                # Добавляем заголовок в HTML
                if title and not content_html.startswith('<h1'):
                    content_html = f"<h1>{title}</h1>\n{content_html}"
                
                if short_content:
                    content_html = f"<p><strong>Краткое описание:</strong> {short_content}</p>\n{content_html}"
                
                # Парсим HTML → структурированный JSON (ВМЕСТО конвертации в Markdown!)
                structured_doc = self.html_parser.parse_html_string(
                    html_string=content_html,
                    source='api_my_pension'
                )
                
                # Дополняем метаданными из API
                structured_doc['metadata'] = {
                    'source': 'api_my_pension',
                    'type': 'article' if item.get('type') == 3 else 'news',
                    'item_id': item.get('id'),
                    'created_at': item.get('created_at'),
                    'updated_at': item.get('updated_at'),
                    'seo_url': item.get('seo_url', ''),
                    'title': title
                }
                
                documents.append(structured_doc)
                logger.success(f"  ✅ Элемент обработан (секций: {len(structured_doc.get('sections', []))})")
                
            except Exception as e:
                logger.error(f"  ❌ Ошибка обработки элемента {item.get('id')}: {e}")
                continue
        
        logger.info(f"Преобразовано {len(documents)} элементов API в структурированные документы")
        return documents
    
    def _process_html_images(self, html_content: str, context: str = "") -> str:
        """
        Обработать изображения в HTML через Vision API
        
        Args:
            html_content: HTML контент
            context: Контекст (название статьи)
            
        Returns:
            HTML с замененными изображениями на описания
        """
        # Паттерн для <img> тегов
        img_pattern = r'<img[^>]*src=["\']([^"\']+)["\'][^>]*alt=["\']([^"\']*)["\'][^>]*>|<img[^>]*alt=["\']([^"\']*)["\'][^>]*src=["\']([^"\']+)["\'][^>]*>'
        
        matches = list(re.finditer(img_pattern, html_content))
        
        if not matches:
            logger.debug("Изображений в HTML не найдено")
            return html_content
        
        logger.info(f"Найдено {len(matches)} изображений для обработки")
        
        for match in matches:
            # Извлекаем src и alt (могут быть в разном порядке)
            src = match.group(1) or match.group(4)
            alt = match.group(2) or match.group(3) or ""
            
            logger.debug(f"  Обработка изображения: {src[:50]}...")
            
            # Обрабатываем изображение
            try:
                description = self._get_image_description(src, alt, context)
                replacement = f"[ИЗОБРАЖЕНИЕ: {description}]"
                html_content = html_content.replace(match.group(0), replacement, 1)
                logger.success(f"    ✅ Заменено на описание")
            except Exception as e:
                logger.error(f"    ❌ Ошибка обработки: {e}")
                html_content = html_content.replace(match.group(0), '[ИЗОБРАЖЕНИЕ]', 1)
        
        return html_content
    
    def _get_image_description(self, src: str, alt: str, context: str) -> str:
        """
        Получить описание изображения через Vision API
        
        Args:
            src: URL или data:image base64
            alt: Альтернативный текст
            context: Контекст
            
        Returns:
            Текстовое описание
        """
        # Если это base64 inline изображение
        if src.startswith('data:image'):
            # Извлекаем base64 данные
            match = re.search(r'data:image/[^;]+;base64,([A-Za-z0-9+/=]+)', src)
            if match:
                image_base64 = match.group(1)
                return self.gigachat_client.analyze_image(
                    image_base64=image_base64,
                    alt_text=alt,
                    context=f"{context}: изображение из статьи о пенсиях"
                )
        
        # Если это URL изображение
        elif src.startswith('http') or src.startswith('/'):
            # Скачиваем изображение
            try:
                full_url = src if src.startswith('http') else f"https://web.my-pension.ru{src}"
                response = requests.get(full_url, timeout=10)
                response.raise_for_status()
                
                # Конвертируем в base64
                image_bytes = response.content
                image_base64 = base64.b64encode(image_bytes).decode()
                
                return self.gigachat_client.analyze_image(
                    image_base64=image_base64,
                    alt_text=alt,
                    context=f"{context}: изображение из статьи о пенсиях"
                )
            except Exception as e:
                logger.warning(f"Не удалось скачать изображение {src}: {e}")
                return alt if alt else "Изображение недоступно"
        
        # Fallback
        return alt if alt else "Изображение"
