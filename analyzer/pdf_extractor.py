"""
Модуль для извлечения текста из PDF документов
Использует PyMuPDF (fitz) — быстрый и надёжный
"""
import os
import logging

logger = logging.getLogger(__name__)

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False
    fitz = None


def extract_text_from_pdf(pdf_path):
    """
    Извлечение текста из PDF с помощью PyMuPDF
    
    Args:
        pdf_path: Путь к PDF файлу
        
    Returns:
        dict: {'success': bool, 'text': str, 'method': str, 'error': str, 'pages': int}
    """
    
    # Проверка существования файла
    if not os.path.exists(pdf_path):
        return {
            'success': False,
            'text': '',
            'method': None,
            'error': f'Файл не найден: {pdf_path}',
            'pages': 0
        }
    
    # Проверка расширения
    if not pdf_path.lower().endswith('.pdf'):
        return {
            'success': False,
            'text': '',
            'method': None,
            'error': 'Файл не является PDF документом',
            'pages': 0
        }
    
    # Проверка доступности библиотеки
    if not PYMUPDF_AVAILABLE:
        return {
            'success': False,
            'text': '',
            'method': None,
            'error': 'PyMuPDF не установлен. Установите: pip install pymupdf',
            'pages': 0
        }
    
    try:
        # Открываем PDF
        doc = fitz.open(pdf_path)
        num_pages = len(doc)
        
        all_text = []
        
        for page_num in range(num_pages):
            page = doc[page_num]
            # Извлекаем текст с сохранением структуры
            text = page.get_text("text")
            if text:
                all_text.append(text)
        
        doc.close()
        
        full_text = "\n\n".join(all_text).strip()
        
        # Проверяем, есть ли текст
        if len(full_text) < 50:
            return {
                'success': False,
                'text': '',
                'method': 'PyMuPDF',
                'error': 'Не удалось извлечь текст. Возможно, это скан документа.\n'
                         'Попробуйте загрузить другую версию файла или обратитесь за консультацией.',
                'pages': num_pages
            }
        
        return {
            'success': True,
            'text': full_text,
            'method': 'PyMuPDF',
            'error': None,
            'pages': num_pages
        }
        
    except Exception as e:
        logger.error(f"Ошибка при чтении PDF: {e}")
        return {
            'success': False,
            'text': '',
            'method': 'PyMuPDF',
            'error': f'Ошибка при чтении PDF: {str(e)}',
            'pages': 0
        }


def get_pdf_info(pdf_path):
    """
    Получить информацию о PDF документе
    """
    if not os.path.exists(pdf_path):
        return None
    
    if not PYMUPDF_AVAILABLE:
        return None
    
    info = {
        'file_name': os.path.basename(pdf_path),
        'file_size': os.path.getsize(pdf_path),
        'num_pages': 0,
        'has_text': False
    }
    
    try:
        doc = fitz.open(pdf_path)
        info['num_pages'] = len(doc)
        
        if info['num_pages'] > 0:
            first_page_text = doc[0].get_text("text")
            info['has_text'] = len(first_page_text.strip()) > 10
        
        doc.close()
        return info
        
    except Exception as e:
        logger.error(f"Ошибка при получении информации о PDF: {e}")
        return info


def check_dependencies():
    """Проверка установленных зависимостей"""
    return {
        'PyMuPDF': PYMUPDF_AVAILABLE
    }


if __name__ == '__main__':
    print("=" * 60)
    print("МОДУЛЬ ИЗВЛЕЧЕНИЯ ТЕКСТА ИЗ PDF")
    print("=" * 60)
    
    deps = check_dependencies()
    
    print("\nУстановленные компоненты:")
    for name, available in deps.items():
        status = "✅" if available else "❌"
        print(f"  {status} {name}")
    
    if PYMUPDF_AVAILABLE:
        print(f"\n📦 PyMuPDF версия: {fitz.version}")
    
    print("\n📄 Поддерживается текстовый PDF")
