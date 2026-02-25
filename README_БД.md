# 📚 БАЗА ДАННЫХ - ПОЛНАЯ ИНСТРУКЦИЯ

## ✅ Что создано:

### **1. Схема БД** (`db/schema.sql`)

**3 таблицы:**
- `user_profiles` - Профили пользователей
- `user_data` - Анализ СФР + последние 10 сообщений
- `message_history` - Полная история сообщений (опционально)

---

## 📊 Таблица `user_profiles`:

| Поле | Тип | Описание |
|------|-----|----------|
| `telegram_id` | INTEGER (PK) | Telegram ID пользователя |
| `name` | TEXT | Имя |
| `age` | INTEGER | Возраст |
| `birth_year` | INTEGER | Год рождения |
| `gender` | TEXT | Пол (М/Ж) |
| `region_living` | TEXT | Регион проживания |
| `work_regions` | JSON | **Регионы работы с датами** |
| `marital_status` | TEXT | Семейный статус (женат/не женат/и т.д.) |
| `work_status` | TEXT | Рабочий статус (работает/безработный/и т.д.) |
| `maternity_leave` | JSON | **Декрет (только для женщин)** |
| `created_at` | TIMESTAMP | **ДАТА СОЗДАНИЯ ЗАПИСИ** ⭐ |
| `updated_at` | TIMESTAMP | Дата последнего обновления |
| `last_active` | TIMESTAMP | Последняя активность |
| `is_active` | BOOLEAN | Активен ли пользователь |

### **Формат `work_regions`:**
```json
[
  {"region": "Москва", "start_date": "2015-03-01", "end_date": "2020-08-15"},
  {"region": "СПб", "start_date": "2020-09-01", "end_date": null}
]
```

### **Формат `maternity_leave` (только для женщин):**
```json
{
  "active": false,
  "start_date": "2018-06-01",
  "end_date": "2020-02-01",
  "duration_months": 20
}
```

---

## 📊 Таблица `user_data`:

| Поле | Тип | Описание |
|------|-----|----------|
| `telegram_id` | INTEGER (PK, FK) | Связь с user_profiles |
| `sfr_analysis` | JSON | Анализ выписки СФР |
| `last_user_messages` | JSON | **Последние 10 сообщений ПОЛЬЗОВАТЕЛЯ** (без бота) |
| `updated_at` | TIMESTAMP | Дата обновления |

### **Формат `last_user_messages`:**
```json
[
  {"content": "Когда мне на пенсию?", "timestamp": "2026-01-27T12:30:00"},
  {"content": "Какой размер пенсии?", "timestamp": "2026-01-27T12:35:00"}
]
```

---

## 🚀 КОМАНДЫ:

### **1. Просмотр БД:**
```bash
# Полный просмотр
python view_database.py

# Указать конкретную БД
python view_database.py data/test_users.db
```

### **2. Тестирование:**
```bash
python test_database.py
```

### **3. Очистка БД:**

#### **Полная очистка:**
```bash
python clr_db.py
# Запросит подтверждение: yes/no
```

#### **Удалить конкретного пользователя:**
```bash
python clr_db.py 123456789
# Удалит пользователя с telegram_id = 123456789
```

#### **Удалить старых пользователей:**
```bash
python clr_db.py 12
# Удалит пользователей, созданных более 12 месяцев назад
```

---

## 📝 ПРИМЕРЫ ИСПОЛЬЗОВАНИЯ В КОДЕ:

### **Инициализация:**
```python
from db import Database, UserRepository

db = Database('data/users.db')
repo = UserRepository(db)
```

### **Сохранить профиль:**
```python
profile = {
    'name': 'Анна',
    'age': 41,
    'birth_year': 1985,
    'gender': 'Ж',
    'region_living': 'Москва',
    'work_regions': [
        {'region': 'Москва', 'start_date': '2020-01-15', 'end_date': None}
    ],
    'marital_status': 'замужем',
    'work_status': 'работает',
    'maternity_leave': None
}

repo.save_profile(telegram_id=123456789, profile_data=profile)
```

### **Загрузить профиль:**
```python
profile = repo.get_profile(123456789)
print(f"Имя: {profile['name']}, Возраст: {profile['age']}")
```

### **Сохранить сообщение:**
```python
repo.add_user_message(123456789, "Когда мне на пенсию?")
```

### **Загрузить последние 10 сообщений:**
```python
messages = repo.get_user_messages(123456789)
for msg in messages:
    print(f"[{msg['timestamp']}] {msg['content']}")
```

### **Сохранить анализ СФР:**
```python
analysis = {
    'upload_date': '2026-01-27',
    'stazh_years': 15,
    'ipk_total': 45.5,
    'estimated_pension': 18500
}
repo.save_sfr_analysis(123456789, analysis)
```

---

## 🛠️ ПРОГРАММЫ ДЛЯ ПРОСМОТРА SQLite:

### **1. DB Browser for SQLite** (Лучший вариант)
- Скачать: https://sqlitebrowser.org/dl/
- Windows: portable или installer
- Открыть: File → Open Database → `data/test_users.db`

### **2. SQLite Viewer (расширение VS Code/Cursor)**
- Установить расширение "SQLite Viewer"
- Нажать на файл `.db` в проводнике
- Откроется GUI для просмотра

### **3. Через Python (наши скрипты)**
```bash
python view_database.py          # Полный просмотр
python test_database.py          # Тест + создание тестовых данных
python clr_db.py --help          # Справка по очистке
```

---

## 🗂️ СТРУКТУРА ФАЙЛОВ:

```
penschat/
├── db/
│   ├── __init__.py              - Экспорт модулей
│   ├── schema.sql               - SQL схема
│   ├── database.py              - Класс Database
│   └── user_repository.py       - Класс UserRepository
├── data/
│   ├── test_users.db            - Тестовая БД (53 KB)
│   └── users.db                 - Рабочая БД (создастся при интеграции)
├── test_database.py             - Тестирование БД
├── view_database.py             - Просмотр БД
├── clr_db.py                    - Очистка БД
├── ИСПОЛЬЗОВАНИЕ_БД.md          - Подробная документация
└── ГОТОВО_БД.md                 - Краткий итог
```

---

## 🎯 ВАЖНЫЕ ОСОБЕННОСТИ:

### ✅ **`created_at` - Дата создания записи**
- Автоматически устанавливается при создании профиля
- Используется для удаления старых пользователей
- Формат: `2026-01-27 13:04:30`

### ✅ **Регионы работы друг под другом (JSON массив)**
```
work_regions: [
  {"region": "Москва", "start_date": "2015-03-01", "end_date": "2020-08-15"},
  {"region": "СПб", "start_date": "2020-09-01", "end_date": null}
]
```

### ✅ **Декрет только для женщин (проверка в БД)**
- Для мужчин: `maternity_leave = NULL`
- Для женщин: JSON с данными или NULL

### ✅ **Последние 10 сообщений БЕЗ бота**
- Хранятся только сообщения пользователя
- Автоматически ограничивается до 10 последних

---

## 📈 ТЕСТОВЫЕ ДАННЫЕ:

В `data/test_users.db` созданы 2 пользователя:

**Пользователь 1 (Анна):**
- ID: 123456789
- Возраст: 41 год (1985 г.р.)
- Пол: Ж
- Регион: Москва
- Работала: Москва → СПб (2 региона)
- Декрет: был (20 месяцев)
- Анализ СФР: есть

**Пользователь 2 (Иван):**
- ID: 987654321
- Возраст: 45 лет (1981 г.р.)
- Пол: М
- Регион: Санкт-Петербург
- Работает: СПб (1 регион)
- Декрет: NULL (мужчина)
- Анализ СФР: нет

---

## 🎉 ГОТОВО К ИСПОЛЬЗОВАНИЮ!

**Следующий шаг:** Интеграция в бота

1. ✅ БД создана и протестирована
2. ⏭️ Интегрировать в `bot/main.py`
3. ⏭️ Создать модуль сбора профиля
4. ⏭️ Обновить обработчики для сохранения данных

**Документация:**
- 📄 `ИСПОЛЬЗОВАНИЕ_БД.md` - API и примеры
- 📄 `ГОТОВО_БД.md` - Краткий итог
- 📄 `README_БД.md` - Эта инструкция
