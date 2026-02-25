"""
Миграция: Расширение схемы профиля пользователя
Добавление полей для детального расчета пенсий
"""
import sqlite3
import sys
import io

# Настройка вывода UTF-8 для Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

DB_PATH = 'db/users.db'

# Список новых полей для добавления
# Формат: (имя_поля, тип_данных, описание)
NEW_FIELDS = [
    # Группа 2: Работа и стаж
    ('insurance_experience_years', 'INTEGER', 'Страховой стаж (полных лет)'),
    ('total_work_months', 'INTEGER', 'Общий трудовой стаж (месяцев)'),
    ('work_continuity', 'BOOLEAN', 'Непрерывность стажа'),
    ('current_position', 'TEXT', 'Текущая должность'),
    ('current_employer', 'TEXT', 'Текущий работодатель'),
    ('work_started_age', 'INTEGER', 'Возраст начала работы'),
    
    # Группа 3: Тип пенсии и выход
    ('pension_type', 'TEXT', 'Тип пенсии (страховая/социальная/досрочная)'),
    ('retirement_age_expected', 'INTEGER', 'Ожидаемый возраст выхода'),
    ('retirement_right', 'BOOLEAN', 'Право на пенсию сейчас'),
    ('early_retirement_reason', 'TEXT', 'Причина досрочного выхода'),
    
    # Группа 4: ИПК и финансы
    ('ipk_accumulated', 'REAL', 'Накопленный ИПК за все годы'),
    ('ipk_per_year_avg', 'REAL', 'Средний ИПК в год'),
    ('salary_current', 'INTEGER', 'Текущая зарплата (руб)'),
    ('salary_avg_for_calculation', 'INTEGER', 'Средняя зарплата для расчета'),
    
    # Группа 5: Вредные условия и льготы
    ('harmful_conditions_list1', 'BOOLEAN', 'Список 1 (особо вредные)'),
    ('harmful_conditions_list2', 'BOOLEAN', 'Список 2 (вредные)'),
    ('harmful_years', 'INTEGER', 'Лет во вредных условиях'),
    ('north_experience', 'BOOLEAN', 'Работа на Севере'),
    ('north_years', 'INTEGER', 'Лет на Севере'),
    ('far_north_years', 'INTEGER', 'Лет на Крайнем Севере'),
    
    # Группа 6: Нестраховые периоды
    ('childcare_periods', 'JSON', 'Уход за детьми (массив)'),
    ('childcare_total_months', 'INTEGER', 'Всего месяцев ухода'),
    ('number_of_children', 'INTEGER', 'Количество детей'),
    ('disabled_care_periods', 'JSON', 'Уход за инвалидами'),
    ('unemployed_periods', 'JSON', 'Периоды безработицы'),
    
    # Группа 7: Особые категории
    ('working_pensioner', 'BOOLEAN', 'Работающий пенсионер'),
    ('self_employed', 'BOOLEAN', 'Самозанятый/ИП'),
    ('contract_type', 'TEXT', 'Тип занятости (наемный/ИП/самозанятый)'),
    ('medical_worker', 'BOOLEAN', 'Медработник'),
    ('teacher', 'BOOLEAN', 'Педагог'),
    
    # Группа 8: Документы и расчеты
    ('sfr_statement_uploaded', 'BOOLEAN', 'Загружена ли выписка СФР'),
    ('sfr_last_update', 'DATE', 'Дата последней выписки'),
    ('calculation_errors_found', 'BOOLEAN', 'Найдены ли ошибки в расчете'),
    ('missing_periods', 'JSON', 'Недостающие периоды в стаже'),
]


def main():
    print("Начало миграции: Расширение профиля пользователя")
    print("=" * 60)
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Получаем существующие колонки
        cursor.execute("PRAGMA table_info(user_profiles)")
        existing_columns = [row[1] for row in cursor.fetchall()]
        
        print(f"Существующих колонок: {len(existing_columns)}")
        
        added_count = 0
        skipped_count = 0
        
        for field_name, field_type, description in NEW_FIELDS:
            if field_name in existing_columns:
                print(f"Пропуск: {field_name} (уже существует)")
                skipped_count += 1
                continue
            
            try:
                sql = f"ALTER TABLE user_profiles ADD COLUMN {field_name} {field_type}"
                cursor.execute(sql)
                print(f"Добавлено: {field_name} ({field_type}) - {description}")
                added_count += 1
            except sqlite3.OperationalError as e:
                print(f"Ошибка при добавлении {field_name}: {e}")
        
        conn.commit()
        
        print("=" * 60)
        print(f"Миграция завершена успешно!")
        print(f"Добавлено полей: {added_count}")
        print(f"Пропущено (уже существуют): {skipped_count}")
        print(f"Всего полей в таблице: {len(existing_columns) + added_count}")
        
        conn.close()
        
    except Exception as e:
        print(f"Критическая ошибка при миграции: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
