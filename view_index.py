"""Просмотр проиндексированных данных"""
import pickle
import faiss
from pathlib import Path

FAISS_DIR = Path('./faiss_db')

print("=" * 60)
print("ПРОСМОТР ПРОИНДЕКСИРОВАННЫХ ДАННЫХ")
print("=" * 60)

# Загрузка индекса
try:
    index = faiss.read_index(str(FAISS_DIR / 'pension_knowledge.index'))
    print(f"OK: FAISS индекс загружен")
    print(f"  Векторов в индексе: {index.ntotal}")
    
    # Загрузка метаданных
    with open(FAISS_DIR / 'pension_knowledge.pkl', 'rb') as f:
        data = pickle.load(f)
    
    texts = data['documents']  # Изменено на 'documents' для совместимости
    metadatas = data['metadatas']
    dimension = data['dimension']
    
    print(f"  Размерность векторов: {dimension}")
    print(f"  Текстов загружено: {len(texts)}")
    
    print("\n" + "=" * 60)
    print("СТАТИСТИКА ПО ФАЙЛАМ")
    print("=" * 60)
    
    # Подсчет по файлам
    files_count = {}
    for meta in metadatas:
        source = meta['source']
        files_count[source] = files_count.get(source, 0) + 1
    
    print(f"\nВсего файлов: {len(files_count)}")
    print("\nЧанков на файл:")
    for filename, count in sorted(files_count.items(), key=lambda x: x[1], reverse=True):
        print(f"  {count:3d} - {filename}")
    
    print("\n" + "=" * 60)
    print("ПРИМЕРЫ ТЕКСТОВ (первые 5 чанков)")
    print("=" * 60)
    
    for i in range(min(5, len(texts))):
        text = texts[i]
        meta = metadatas[i]
        preview = text[:200].replace('\n', ' ')
        
        print(f"\n[Чанк {i+1}]")
        print(f"Файл: {meta['source']}")
        print(f"Чанк: {meta['chunk']}")
        print(f"Длина: {len(text)} символов")
        print(f"Текст: '{preview}...'")
    
    print("\n" + "=" * 60)
    print("ПОСЛЕДНИЕ 3 ЧАНКА")
    print("=" * 60)
    
    for i in range(max(0, len(texts)-3), len(texts)):
        text = texts[i]
        meta = metadatas[i]
        preview = text[:200].replace('\n', ' ')
        
        print(f"\n[Чанк {i+1}/{len(texts)}]")
        print(f"Файл: {meta['source']}")
        print(f"Длина: {len(text)} символов")
        print(f"Текст: '{preview}...'")
    
    print("\n" + "=" * 60)
    print("АНАЛИЗ СОДЕРЖИМОГО")
    print("=" * 60)
    
    # Анализ типов содержимого
    normal_text = 0
    technical_data = 0
    
    for i, text in enumerate(texts):
        # Простая эвристика: если больше 70% ASCII букв/цифр подряд - скорее всего техданные
        ascii_ratio = len([c for c in text[:500] if c.isalnum() and ord(c) < 128]) / min(len(text), 500)
        
        if ascii_ratio > 0.7 and len(text) > 100:
            technical_data += 1
            if technical_data <= 3:  # Показываем только первые 3
                preview = text[:150].replace('\n', ' ')
                print(f"\n[Чанк {i+1}] - возможно технические данные:")
                print(f"  Файл: {metadatas[i]['source']}")
                print(f"  ASCII ratio: {ascii_ratio:.1%}")
                print(f"  Текст: '{preview}...'")
        else:
            normal_text += 1
    
    print(f"\n\nИтого:")
    print(f"  Обычный текст: {normal_text} чанков ({normal_text/len(texts)*100:.1f}%)")
    print(f"  Технические данные: {technical_data} чанков ({technical_data/len(texts)*100:.1f}%)")
    
    print("\n" + "=" * 60)
    print("OK: ПРОСМОТР ЗАВЕРШЕН")
    print(f"Всего проиндексировано: {len(texts)} чанков из {len(files_count)} файлов")
    print("=" * 60)

except FileNotFoundError:
    print("ERROR: Файлы индекса не найдены!")
    print("Убедитесь что индексация завершена успешно")
except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()
