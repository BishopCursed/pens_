"""Скрипт для очистки индексированных данных FAISS"""
from pathlib import Path
import sys

FAISS_DIR = Path('./faiss_db')

print("=" * 60)
print("ОЧИСТКА ИНДЕКСИРОВАННЫХ ДАННЫХ")
print("=" * 60)

# Проверяем существование файлов
index_file = FAISS_DIR / 'pension_knowledge.index'
metadata_file = FAISS_DIR / 'pension_knowledge.pkl'

files_to_delete = []

if index_file.exists():
    files_to_delete.append(index_file)
    print(f"OK: Найден: {index_file}")
else:
    print(f"INFO: Файл не существует: {index_file}")

if metadata_file.exists():
    files_to_delete.append(metadata_file)
    print(f"OK: Найден: {metadata_file}")
else:
    print(f"INFO: Файл не существует: {metadata_file}")

if not files_to_delete:
    print("\nOK: База данных уже пуста!")
    print("   Можно запускать индексацию: python smart_index.py")
    sys.exit(0)

# Подтверждение
print(f"\nWARNING: Будут удалены {len(files_to_delete)} файла(ов):")
for file in files_to_delete:
    print(f"   - {file}")

response = input("\nПродолжить? (yes/no): ").strip().lower()

if response not in ['yes', 'y', 'да', 'д']:
    print("\nОтменено пользователем")
    sys.exit(0)

# Удаление файлов
print("\nУдаление файлов...")
deleted_count = 0

for file in files_to_delete:
    try:
        file.unlink()
        print(f"   OK: Удален: {file}")
        deleted_count += 1
    except Exception as e:
        print(f"   ERROR: Ошибка при удалении {file}: {e}")

print("\n" + "=" * 60)
if deleted_count == len(files_to_delete):
    print("ОЧИСТКА ЗАВЕРШЕНА!")
    print(f"   Удалено файлов: {deleted_count}")
    print("\nТеперь запустите индексацию:")
    print("   python smart_index.py")
else:
    print("ОЧИСТКА ЗАВЕРШЕНА С ОШИБКАМИ")
    print(f"   Удалено: {deleted_count}/{len(files_to_delete)}")
print("=" * 60)
