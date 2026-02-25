-- ====================================================================
-- СХЕМА БАЗЫ ДАННЫХ ДЛЯ ПЕНСИОННОГО БОТА
-- ====================================================================

-- ====================================================================
-- Таблица 1: ПРОФИЛИ ПОЛЬЗОВАТЕЛЕЙ
-- ====================================================================
CREATE TABLE IF NOT EXISTS user_profiles (
    telegram_id INTEGER PRIMARY KEY,
    name TEXT,                              -- Имя пользователя
    age INTEGER,                            -- Возраст
    birth_year INTEGER,                     -- Год рождения (для расчетов)
    gender TEXT CHECK(gender IN ('М', 'Ж')), -- Пол (М/Ж)
    region_living TEXT,                     -- Регион проживания
    
    -- Регионы работы (JSON массив)
    -- Формат: [{"region": "Москва", "start_date": "2020-01-15", "end_date": "2023-05-20"}, ...]
    work_regions JSON,
    
    -- Семейный статус (статус_л)
    marital_status TEXT,                    -- женат/не женат/разведен/вдовец/вдова
    
    -- Рабочий статус (статус_р)
    work_status TEXT,                       -- работает/безработный/пенсионер/студент
    
    -- Декрет (только для женщин, JSON)
    -- Формат: {"active": true, "start_date": "2023-01-15", "end_date": "2024-07-15", "duration_months": 18}
    maternity_leave JSON,
    
    -- НОВЫЕ ПОЛЯ
    -- История работы (JSON массив мест работы с периодами)
    -- Формат: [{"place": "ООО Рога и Копыта", "position": "бухгалтер", "start_year": 2015, "end_year": 2020, "years": 5}, ...]
    work_history JSON,
    
    -- Наличие специального трудового стажа
    has_special_experience BOOLEAN DEFAULT 0,
    
    -- Детали специального стажа (текстовое описание)
    special_experience_details TEXT,
    
    -- Продолжительность специального стажа (годы/месяцы)
    special_experience_years TEXT,
    
    -- Текущее количество баллов ИПК (индивидуальный пенсионный коэффициент)
    ipk_current REAL,
    
    -- Детали службы в армии (текстовое описание: где, когда, сколько)
    army_service_details TEXT,
    
    -- Детали декретов и ухода за детьми (для женщин)
    maternity_details TEXT,
    
    -- Нестраховые периоды (JSON массив)
    -- Формат: [{"type": "army|childcare|maternity", "start_date": "2020-01-15", "end_date": "2021-01-15", "duration_months": 12}, ...]
    non_insurance_periods JSON,
    
    -- Инвалидность (группа инвалидности)
    disability_status TEXT,  -- "группа 1", "группа 2", "группа 3" или NULL
    
    -- Номер телефона
    phone_number TEXT,
    
    -- РАСШИРЕННЫЕ ПОЛЯ ДЛЯ ДЕТАЛЬНОГО РАСЧЕТА ПЕНСИЙ
    -- Группа 2: Работа и стаж
    insurance_experience_years INTEGER,          -- Страховой стаж (полных лет)
    total_work_months INTEGER,                   -- Общий трудовой стаж (месяцев)
    work_continuity BOOLEAN,                     -- Непрерывность стажа
    current_position TEXT,                       -- Текущая должность
    current_employer TEXT,                       -- Текущий работодатель
    work_started_age INTEGER,                    -- Возраст начала работы
    
    -- Группа 3: Тип пенсии и выход
    pension_type TEXT,                           -- Тип пенсии (страховая/социальная/досрочная)
    retirement_age_expected INTEGER,             -- Ожидаемый возраст выхода
    retirement_right BOOLEAN,                    -- Право на пенсию сейчас
    early_retirement_reason TEXT,                -- Причина досрочного выхода
    
    -- Группа 4: ИПК и финансы
    ipk_accumulated REAL,                        -- Накопленный ИПК за все годы
    ipk_per_year_avg REAL,                       -- Средний ИПК в год
    salary_current INTEGER,                      -- Текущая зарплата (руб)
    salary_avg_for_calculation INTEGER,          -- Средняя зарплата для расчета
    
    -- Группа 5: Вредные условия и льготы
    harmful_conditions_list1 BOOLEAN,            -- Список 1 (особо вредные)
    harmful_conditions_list2 BOOLEAN,            -- Список 2 (вредные)
    harmful_years INTEGER,                       -- Лет во вредных условиях
    north_experience BOOLEAN,                    -- Работа на Севере
    north_years INTEGER,                         -- Лет на Севере
    far_north_years INTEGER,                     -- Лет на Крайнем Севере
    
    -- Группа 6: Нестраховые периоды
    childcare_periods JSON,                      -- Уход за детьми (массив)
    childcare_total_months INTEGER,              -- Всего месяцев ухода
    number_of_children INTEGER,                  -- Количество детей
    disabled_care_periods JSON,                  -- Уход за инвалидами
    unemployed_periods JSON,                     -- Периоды безработицы
    
    -- Группа 7: Особые категории
    working_pensioner BOOLEAN,                   -- Работающий пенсионер
    self_employed BOOLEAN,                       -- Самозанятый/ИП
    contract_type TEXT,                          -- Тип занятости (наемный/ИП/самозанятый)
    medical_worker BOOLEAN,                      -- Медработник
    teacher BOOLEAN,                             -- Педагог
    
    -- Группа 8: Документы и расчеты
    sfr_statement_uploaded BOOLEAN,              -- Загружена ли выписка СФР
    sfr_last_update DATE,                        -- Дата последней выписки
    calculation_errors_found BOOLEAN,            -- Найдены ли ошибки в расчете
    missing_periods JSON,                        -- Недостающие периоды в стаже
    
    -- Метаданные
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT 1,
    
    -- Проверка: декрет только для женщин
    CHECK (
        (gender = 'Ж') OR 
        (gender = 'М' AND maternity_leave IS NULL)
    )
);

-- Индексы для быстрого поиска
CREATE INDEX IF NOT EXISTS idx_users_active ON user_profiles(is_active, last_active);
CREATE INDEX IF NOT EXISTS idx_users_gender ON user_profiles(gender);
CREATE INDEX IF NOT EXISTS idx_users_telegram ON user_profiles(telegram_id);


-- ====================================================================
-- Таблица 2: ДАННЫЕ ПОЛЬЗОВАТЕЛЕЙ (анализ выписки + сообщения)
-- ====================================================================
CREATE TABLE IF NOT EXISTS user_data (
    telegram_id INTEGER PRIMARY KEY,
    
    -- Анализ выписки СФР (JSON)
    -- Формат: {"upload_date": "...", "stazh_years": 15, "ipk_total": 45.5, ...}
    sfr_analysis JSON,
    
    -- Последние 10 сообщений ПОЛЬЗОВАТЕЛЯ (без ответов бота)
    -- Формат: [{"content": "текст сообщения", "timestamp": "2026-01-27T12:30:00"}, ...]
    last_user_messages JSON,
    
    -- Метаданные
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (telegram_id) REFERENCES user_profiles(telegram_id) ON DELETE CASCADE
);

-- Индекс для быстрого доступа
CREATE INDEX IF NOT EXISTS idx_user_data_telegram ON user_data(telegram_id);


-- ====================================================================
-- Таблица 3: ПОЛНАЯ ИСТОРИЯ СООБЩЕНИЙ (опционально, для аналитики)
-- ====================================================================
CREATE TABLE IF NOT EXISTS message_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER NOT NULL,
    role TEXT CHECK(role IN ('user', 'assistant')), -- user или assistant
    content TEXT NOT NULL,                           -- Текст сообщения
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (telegram_id) REFERENCES user_profiles(telegram_id) ON DELETE CASCADE
);

-- Индексы для быстрого поиска
CREATE INDEX IF NOT EXISTS idx_messages_user ON message_history(telegram_id, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_messages_role ON message_history(telegram_id, role);


-- ====================================================================
-- Таблица 3.5: ИСТОРИЯ СЕССИИ (для текущего диалога в сценарии)
-- ====================================================================
CREATE TABLE IF NOT EXISTS session_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER NOT NULL,
    role TEXT CHECK(role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    session_start TIMESTAMP,  -- Время начала сессии (для группировки)
    
    FOREIGN KEY (telegram_id) REFERENCES user_profiles(telegram_id) ON DELETE CASCADE
);

-- Индексы для быстрого доступа к сессии
CREATE INDEX IF NOT EXISTS idx_session_user ON session_history(telegram_id, session_start DESC);
CREATE INDEX IF NOT EXISTS idx_session_timestamp ON session_history(telegram_id, timestamp DESC);


-- ====================================================================
-- Таблица 4: ЗАЯВКИ НА КОНСУЛЬТАЦИЮ
-- ====================================================================
CREATE TABLE IF NOT EXISTS consultation_requests (
    request_id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER NOT NULL,
    html_file_path TEXT,                         -- Путь к HTML файлу с заявкой
    status TEXT DEFAULT 'pending',               -- pending/processed/cancelled
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMP,
    
    FOREIGN KEY (telegram_id) REFERENCES user_profiles(telegram_id) ON DELETE CASCADE
);

-- Индексы для быстрого поиска
CREATE INDEX IF NOT EXISTS idx_consultation_requests_telegram ON consultation_requests(telegram_id);
CREATE INDEX IF NOT EXISTS idx_consultation_requests_status ON consultation_requests(status);
CREATE INDEX IF NOT EXISTS idx_consultation_requests_created ON consultation_requests(created_at DESC);


-- ====================================================================
-- ПРЕДСТАВЛЕНИЯ (VIEWS) ДЛЯ УДОБНОГО ДОСТУПА
-- ====================================================================

-- Полный профиль пользователя
CREATE VIEW IF NOT EXISTS v_user_full_profile AS
SELECT 
    up.*,
    ud.sfr_analysis,
    ud.last_user_messages
FROM user_profiles up
LEFT JOIN user_data ud ON up.telegram_id = ud.telegram_id;


-- ====================================================================
-- ТРИГГЕРЫ
-- ====================================================================

-- Автоматическое обновление updated_at при изменении профиля
CREATE TRIGGER IF NOT EXISTS update_profile_timestamp 
AFTER UPDATE ON user_profiles
BEGIN
    UPDATE user_profiles SET updated_at = CURRENT_TIMESTAMP 
    WHERE telegram_id = NEW.telegram_id;
END;

-- Автоматическое обновление updated_at при изменении данных
CREATE TRIGGER IF NOT EXISTS update_user_data_timestamp 
AFTER UPDATE ON user_data
BEGIN
    UPDATE user_data SET updated_at = CURRENT_TIMESTAMP 
    WHERE telegram_id = NEW.telegram_id;
END;

-- Автоматическое обновление last_active при изменении профиля
CREATE TRIGGER IF NOT EXISTS update_last_active 
AFTER UPDATE ON user_profiles
BEGIN
    UPDATE user_profiles SET last_active = CURRENT_TIMESTAMP 
    WHERE telegram_id = NEW.telegram_id;
END;
