"""
Скрипт для обработки папок p1-p23 с HTML и изображениями

Структура:
p1/
├── article.html
└── images/ (если есть изображения)
    ├── image1.png
    └── image2.png
    
p2/
├── article.html
└── images/
...
"""

import os
import re
import base64
import sys
from pathlib import Path
from typing import List
from loguru import logger

# Настройка UTF-8 для Windows
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

from llm.gigachat_client import GigaChatClient
from bot.config import settings

try:
    import html2text
except ImportError:
    logger.error("html2text не установлен! Установите: pip install html2text")
    sys.exit(1)


class FolderProcessor:
    """Процессор для обработки папок с HTML и изображениями"""
    
    def __init__(self, gigachat_client: GigaChatClient):
        """
        Args:
            gigachat_client: Клиент GigaChat для Vision API
        """
        self.gigachat = gigachat_client
        
        # Настройка html2text
        self.h2t = html2text.HTML2Text()
        self.h2t.ignore_links = False
        self.h2t.ignore_images = True  # Обработаем отдельно через Vision
        self.h2t.body_width = 0
        self.h2t.unicode_snob = True
        self.h2t.decode_errors = 'ignore'
        
        self.processed_images = 0
        self.total_images = 0
        
        logger.info("FolderProcessor инициализирован с GigaChat Vision")
    
    def process_folder(self, folder_path: Path, output_dir: Path) -> str:
        """
        Обработать одну папку (p1, p2, и т.д.)
        
        Args:
            folder_path: Путь к папке (например, p1/)
            output_dir: Куда сохранить результат (data/)
            
        Returns:
            Путь к созданному MD файлу
        """
        logger.info(f"\n{'='*60}")
        logger.info(f"Обработка папки: {folder_path.name}")
        logger.info(f"{'='*60}")
        
        # Находим HTML файл в папке
        html_files = list(folder_path.glob('*.html'))
        
        if not html_files:
            logger.warning(f"⚠️ HTML файл не найден в {folder_path.name}")
            return None
        
        if len(html_files) > 1:
            logger.warning(f"⚠️ Найдено {len(html_files)} HTML файлов, используем первый")
        
        html_file = html_files[0]
        logger.info(f"📄 HTML файл: {html_file.name}")
        
        # Проверяем наличие папки images
        images_folder = folder_path / 'images'
        has_images = images_folder.exists() and images_folder.is_dir()
        
        if has_images:
            image_count = len(list(images_folder.glob('*.png'))) + len(list(images_folder.glob('*.jpg')))
            logger.info(f"📸 Папка images найдена ({image_count} изображений)")
        else:
            logger.info("📄 Изображений нет")
        
        # Читаем HTML
        with open(html_file, 'r', encoding='utf-8') as f:
            html_content = f.read()
        
        # Обрабатываем изображения
        if has_images:
            html_content = self._process_images_in_html(html_content, folder_path)
        else:
            # Просто удаляем ссылки на изображения если их нет
            html_content = re.sub(r'<img[^>]*>', '[ИЗОБРАЖЕНИЕ]', html_content)
        
        # Конвертируем HTML → Markdown
        md_content = self.h2t.handle(html_content)
        
        # Сохраняем с именем папки
        output_file = output_dir / f"{folder_path.name}.md"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(md_content)
        
        logger.success(f"✅ Сохранено: {output_file.name}")
        return str(output_file)
    
    def _process_images_in_html(self, html_content: str, folder_path: Path) -> str:
        """
        Обработать изображения в HTML через Vision API
        
        Args:
            html_content: HTML контент
            folder_path: Путь к папке с HTML (для вычисления пути к images/)
            
        Returns:
            HTML с замененными изображениями на описания
        """
        # Паттерн для <img> тегов (любая комбинация атрибутов)
        img_pattern = r'<img[^>]*>'
        
        matches = list(re.finditer(img_pattern, html_content))
        
        if not matches:
            return html_content
        
        logger.info(f"Найдено {len(matches)} тегов <img>")
        self.total_images += len(matches)
        
        for i, match in enumerate(matches, 1):
            img_tag = match.group(0)
            
            # Извлекаем src из тега
            src_match = re.search(r'src=["\']([^"\']+)["\']', img_tag)
            if not src_match:
                logger.warning(f"  [{i}] Нет атрибута src, пропускаем")
                html_content = html_content.replace(img_tag, '[ИЗОБРАЖЕНИЕ]', 1)
                continue
            
            src = src_match.group(1)
            
            # Извлекаем alt (если есть)
            alt_match = re.search(r'alt=["\']([^"\']*)["\']', img_tag)
            alt = alt_match.group(1) if alt_match else ""
            
            logger.info(f"  [{i}/{len(matches)}] {src[:50]}...")
            
            try:
                # Вычисляем полный путь к изображению
                # src может быть: "images/image1.png", "./images/image1.png", "image1.png"
                if src.startswith('data:image'):
                    # Inline base64
                    base64_match = re.search(r'data:image/[^;]+;base64,([A-Za-z0-9+/=]+)', src)
                    if base64_match:
                        image_base64 = base64_match.group(1)
                    else:
                        raise ValueError("Не удалось извлечь base64")
                else:
                    # Локальный файл - ПРАВИЛЬНО вычисляем путь
                    image_path = folder_path / src
                    
                    # Если не существует, пробуем без images/ префикса
                    if not image_path.exists():
                        # Возможно src="image1.png" а не "images/image1.png"
                        image_name = Path(src).name
                        image_path = folder_path / 'images' / image_name
                    
                    if not image_path.exists():
                        logger.warning(f"    ⚠️ Изображение не найдено: {image_path}")
                        html_content = html_content.replace(img_tag, '[ИЗОБРАЖЕНИЕ]', 1)
                        continue
                    
                    logger.info(f"    ✅ Изображение найдено: {image_path}")
                    
                    # Читаем изображение
                    with open(image_path, 'rb') as img_file:
                        image_bytes = img_file.read()
                        image_base64 = base64.b64encode(image_bytes).decode()
                
                # Анализируем через GigaChat Vision
                logger.info(f"    🔍 Отправка в GigaChat Vision...")
                description = self.gigachat.analyze_image(
                    image_base64=image_base64,
                    alt_text=alt,
                    context=f"Изображение из статьи о пенсиях России, папка {folder_path.name}"
                )
                
                # Заменяем в HTML
                replacement = f"\n\n[ИЗОБРАЖЕНИЕ: {description}]\n\n"
                html_content = html_content.replace(img_tag, replacement, 1)
                
                self.processed_images += 1
                logger.success(f"    ✅ Описание получено ({len(description)} символов)")
                
            except Exception as e:
                logger.error(f"    ❌ Ошибка: {e}")
                html_content = html_content.replace(img_tag, '[ИЗОБРАЖЕНИЕ]', 1)
        
        return html_content
    
    def process_all_folders(
        self,
        base_dir: Path,
        output_dir: Path,
        folder_pattern: str = "p*"
    ) -> List[str]:
        """
        Обработать все папки p1-p23
        
        Args:
            base_dir: Базовая директория (корень проекта)
            output_dir: Куда сохранять MD (data/)
            folder_pattern: Паттерн папок (p*)
            
        Returns:
            Список созданных MD файлов
        """
        # Находим все папки p*
        folders = sorted([f for f in base_dir.glob(folder_pattern) if f.is_dir()])
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Найдено {len(folders)} папок для обработки")
        logger.info(f"{'='*60}")
        
        processed_files = []
        
        for i, folder in enumerate(folders, 1):
            try:
                result = self.process_folder(folder, output_dir)
                if result:
                    processed_files.append(result)
            except Exception as e:
                logger.error(f"❌ Ошибка обработки {folder.name}: {e}")
                continue
        
        logger.info(f"\n{'='*60}")
        logger.success(f"✅ ОБРАБОТАНО: {len(processed_files)}/{len(folders)} папок")
        logger.info(f"📸 Изображений обработано: {self.processed_images}/{self.total_images}")
        logger.info(f"{'='*60}")
        
        return processed_files


def main():
    """Основная функция"""
    print("\n" + "="*60)
    print("🚀 ОБРАБОТКА ПАПОК P1-P23 С GIGACHAT VISION")
    print("="*60)
    
    # Инициализация GigaChat
    logger.info("\n1. Инициализация GigaChat...")
    try:
        gigachat_client = GigaChatClient(
            credentials=settings.gigachat_credentials,
            scope=settings.gigachat_scope,
            ca_bundle=settings.gigachat_ca_bundle
        )
        logger.success("✅ GigaChat инициализирован")
    except Exception as e:
        logger.error(f"❌ Ошибка инициализации GigaChat: {e}")
        sys.exit(1)
    
    # Создание процессора
    processor = FolderProcessor(gigachat_client)
    
    # Обработка папок
    logger.info("\n2. Обработка папок p1-p23...")
    
    base_dir = Path('.')
    output_dir = Path('./data')
    output_dir.mkdir(exist_ok=True)
    
    processed = processor.process_all_folders(
        base_dir=base_dir,
        output_dir=output_dir,
        folder_pattern="p*"
    )
    
    print("\n" + "="*60)
    print("✅ ОБРАБОТКА ЗАВЕРШЕНА!")
    print(f"Создано файлов: {len(processed)}")
    print(f"Изображений обработано: {processor.processed_images}")
    print("="*60)
    print("\n🚀 Следующий шаг:")
    print("   python smart_index.py")
    print()


if __name__ == '__main__':
    main()
