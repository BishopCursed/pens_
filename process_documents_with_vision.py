"""
Скрипт для обработки документов с изображениями через GigaChat Vision

Поддерживает:
1. Обработку существующих .md файлов с base64 изображениями
2. Обработку HTML файлов → Markdown с Vision
3. Автоматическое удаление временных файлов изображений
"""

import os
import re
import base64
import sys
from pathlib import Path
from typing import List, Dict
from loguru import logger

# Настройка UTF-8 для Windows
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

from llm.gigachat_client import GigaChatClient
from rag.vision_filter import VisionFilter
from bot.config import settings

try:
    import html2text
except ImportError:
    logger.error("html2text не установлен! Установите: pip install html2text")
    html2text = None


class DocumentProcessor:
    """Процессор для обработки документов с изображениями"""
    
    def __init__(self, gigachat_client: GigaChatClient):
        """
        Args:
            gigachat_client: Клиент GigaChat для Vision API
        """
        self.gigachat = gigachat_client
        self.vision_filter = VisionFilter(
            gigachat_client=gigachat_client,
            use_vision=True,
            cache_descriptions=True
        )
        
        # Настройка html2text
        if html2text:
            self.h2t = html2text.HTML2Text()
            self.h2t.ignore_links = False
            self.h2t.ignore_images = True  # Обработаем отдельно
            self.h2t.body_width = 0
            self.h2t.unicode_snob = True
            self.h2t.decode_errors = 'ignore'
        else:
            self.h2t = None
        
        logger.info("DocumentProcessor инициализирован с GigaChat Vision")
    
    def process_markdown_file(self, md_path: str, output_path: str = None) -> str:
        """
        Обработать .md файл с base64 изображениями
        
        Args:
            md_path: Путь к исходному .md файлу
            output_path: Путь для сохранения (по умолчанию перезаписывает исходный)
            
        Returns:
            Путь к обработанному файлу
        """
        logger.info(f"Обработка MD файла: {md_path}")
        
        # Читаем файл
        with open(md_path, 'r', encoding='utf-8') as f:
            md_content = f.read()
        
        # Обрабатываем изображения через Vision
        processed_content = self.vision_filter.process_markdown(md_content)
        
        # Сохраняем
        output_path = output_path or md_path
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(processed_content)
        
        logger.success(f"✅ Файл обработан и сохранён: {output_path}")
        
        # Статистика
        cache_stats = self.vision_filter.get_cache_stats()
        logger.info(f"Кэш Vision: {cache_stats['cached_images']} изображений")
        
        return output_path
    
    def process_html_file(self, html_path: str, output_md_path: str) -> str:
        """
        Обработать HTML файл → Markdown с Vision
        
        Args:
            html_path: Путь к HTML файлу
            output_md_path: Путь для сохранения MD
            
        Returns:
            Путь к созданному MD файлу
        """
        if not self.h2t:
            logger.error("html2text не установлен!")
            raise ImportError("Установите html2text: pip install html2text")
        
        logger.info(f"Обработка HTML файла: {html_path}")
        
        # Читаем HTML
        with open(html_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
        
        # Обрабатываем изображения в HTML
        html_processed = self._process_html_images(html_content, html_path)
        
        # Конвертируем HTML → Markdown
        md_content = self.h2t.handle(html_processed)
        
        # Сохраняем
        with open(output_md_path, 'w', encoding='utf-8') as f:
            f.write(md_content)
        
        logger.success(f"✅ HTML→MD конвертирован: {output_md_path}")
        
        return output_md_path
    
    def _process_html_images(self, html_content: str, html_path: str = None) -> str:
        """Обработать изображения в HTML через Vision API"""
        # Определяем базовую директорию для относительных путей
        html_dir = Path(html_path).parent if html_path else Path.cwd()
        logger.debug(f"HTML директория: {html_dir}")
        
        # Паттерн для <img> тегов
        img_pattern = r'<img[^>]*src=["\']([^"\']+)["\'][^>]*alt=["\']([^"\']*)["\'][^>]*>|<img[^>]*alt=["\']([^"\']*)["\'][^>]*src=["\']([^"\']+)["\'][^>]*>'
        
        matches = list(re.finditer(img_pattern, html_content))
        
        if not matches:
            return html_content
        
        logger.info(f"Найдено {len(matches)} изображений в HTML")
        
        for i, match in enumerate(matches, 1):
            src = match.group(1) or match.group(4)
            alt = match.group(2) or match.group(3) or ""
            
            logger.info(f"  [{i}/{len(matches)}] Обработка изображения: {src[:50]}...")
            
            try:
                # Получаем base64 изображения
                if src.startswith('data:image'):
                    # Inline base64
                    base64_match = re.search(r'data:image/[^;]+;base64,([A-Za-z0-9+/=]+)', src)
                    if base64_match:
                        image_base64 = base64_match.group(1)
                    else:
                        raise ValueError("Не удалось извлечь base64")
                elif not src.startswith('http'):
                    # ИСПРАВЛЕНИЕ: Локальный файл - вычисляем правильный путь!
                    image_full_path = html_dir / src
                    logger.debug(f"    Проверка пути: {image_full_path}")
                    
                    if image_full_path.exists():
                        # ✅ Файл найден!
                        logger.info(f"    ✅ Изображение найдено: {image_full_path}")
                        with open(image_full_path, 'rb') as img_file:
                            image_base64 = base64.b64encode(img_file.read()).decode()
                    else:
                        logger.warning(f"    ⚠️ Изображение не найдено по пути: {image_full_path}")
                        html_content = html_content.replace(match.group(0), '[ИЗОБРАЖЕНИЕ]', 1)
                        continue
                else:
                    # URL изображение - скачиваем
                    logger.warning(f"    ⚠️ URL изображения (пока не поддерживается): {src}")
                    html_content = html_content.replace(match.group(0), '[ИЗОБРАЖЕНИЕ]', 1)
                    continue
                
                # Анализ через Vision
                description = self.gigachat.analyze_image(
                    image_base64=image_base64,
                    alt_text=alt,
                    context="Изображение из статьи о пенсионной системе России"
                )
                
                # Замена в HTML
                replacement = f"[ИЗОБРАЖЕНИЕ: {description}]"
                html_content = html_content.replace(match.group(0), replacement, 1)
                logger.success(f"    ✅ Заменено на описание ({len(description)} символов)")
                
            except Exception as e:
                logger.error(f"    ❌ Ошибка обработки: {e}")
                html_content = html_content.replace(match.group(0), '[ИЗОБРАЖЕНИЕ]', 1)
        
        return html_content
    
    def process_directory(
        self,
        input_dir: str,
        output_dir: str = None,
        file_pattern: str = '*.md'
    ) -> List[str]:
        """
        Обработать все файлы в директории
        
        Args:
            input_dir: Директория с исходными файлами
            output_dir: Директория для результатов (по умолчанию = input_dir)
            file_pattern: Паттерн файлов (*.md или *.html)
            
        Returns:
            Список обработанных файлов
        """
        input_path = Path(input_dir)
        output_path = Path(output_dir) if output_dir else input_path
        
        # Находим файлы
        files = list(input_path.glob(file_pattern))
        logger.info(f"Найдено {len(files)} файлов по паттерну '{file_pattern}'")
        
        processed_files = []
        
        for i, file_path in enumerate(files, 1):
            logger.info(f"\n{'='*60}")
            logger.info(f"Файл {i}/{len(files)}: {file_path.name}")
            logger.info(f"{'='*60}")
            
            try:
                if file_path.suffix == '.md':
                    output_file = output_path / file_path.name
                    self.process_markdown_file(str(file_path), str(output_file))
                    processed_files.append(str(output_file))
                    
                elif file_path.suffix == '.html':
                    output_file = output_path / (file_path.stem + '.md')
                    self.process_html_file(str(file_path), str(output_file))
                    processed_files.append(str(output_file))
                
            except Exception as e:
                logger.error(f"❌ Ошибка обработки {file_path.name}: {e}")
                continue
        
        logger.info(f"\n{'='*60}")
        logger.success(f"✅ Обработано {len(processed_files)}/{len(files)} файлов")
        logger.info(f"{'='*60}")
        
        return processed_files


def main():
    """Основная функция"""
    logger.info("="*60)
    logger.info("ОБРАБОТКА ДОКУМЕНТОВ С ИЗОБРАЖЕНИЯМИ ЧЕРЕЗ GIGACHAT VISION")
    logger.info("="*60)
    
    # Инициализация GigaChat
    logger.info("\n1. Инициализация GigaChat...")
    gigachat_client = GigaChatClient(
        credentials=settings.gigachat_credentials,
        scope=settings.gigachat_scope,
        ca_bundle=settings.gigachat_ca_bundle
    )
    
    # Создание процессора
    processor = DocumentProcessor(gigachat_client)
    
    # Обработка файлов
    logger.info("\n2. Обработка файлов...")
    
    # Обработка HTML файлов из html_files/
    logger.info("\n📂 Обработка HTML файлов из html_files/...")
    processed = processor.process_directory(
        input_dir='./html_files',
        output_dir='./data',
        file_pattern='*.html'
    )
    
    logger.info("\n" + "="*60)
    logger.success("✅ ОБРАБОТКА ЗАВЕРШЕНА!")
    logger.info(f"Обработано файлов: {len(processed)}")
    logger.info("="*60)


if __name__ == '__main__':
    main()
