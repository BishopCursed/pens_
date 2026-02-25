"""Репозиторий для работы с пользовательскими профилями"""
import json
from datetime import datetime
from typing import Optional, Dict, List
from loguru import logger

from .database import Database


class UserRepository:
    """Класс для работы с профилями пользователей"""
    
    def __init__(self, db: Database):
        """
        Инициализация репозитория
        
        Args:
            db: Экземпляр Database
        """
        self.db = db
    
    # ========================================================================
    # РАБОТА С ПРОФИЛЕМ
    # ========================================================================
    
    def save_profile(self, telegram_id: int, profile_data: dict) -> bool:
        """
        Сохранить/обновить профиль пользователя
        
        Args:
            telegram_id: Telegram ID пользователя
            profile_data: Данные профиля
                {
                    'name': str,
                    'age': int,
                    'birth_year': int,
                    'gender': 'М'|'Ж',
                    'region_living': str,
                    'work_regions': [
                        {'region': 'Москва', 'start_date': '2020-01-15', 'end_date': '2023-05-20'},
                        ...
                    ],
                    'marital_status': str,
                    'work_status': str,
                    'maternity_leave': {'active': bool, 'start_date': str, 'end_date': str, 'duration_months': int},
                    'work_experience_start_age': int,
                    'has_special_experience': bool,
                    'non_insurance_periods': [{'type': 'army|childcare|maternity', 'start_date': str, 'end_date': str, 'duration_months': int}],
                    'disability_status': str,
                    'phone_number': str
                }
        
        Returns:
            bool: True если успешно
        """
        try:
            # Подготовка JSON полей
            work_regions_json = json.dumps(profile_data.get('work_regions', []), ensure_ascii=False)
            work_history_json = json.dumps(profile_data.get('work_history', []), ensure_ascii=False)
            maternity_leave_json = json.dumps(profile_data.get('maternity_leave'), ensure_ascii=False) \
                if profile_data.get('maternity_leave') else None
            non_insurance_periods_json = json.dumps(profile_data.get('non_insurance_periods', []), ensure_ascii=False)
            
            query = '''
                INSERT OR REPLACE INTO user_profiles 
                (telegram_id, name, age, birth_year, gender, region_living, 
                 work_regions, marital_status, work_status, maternity_leave,
                 work_history, has_special_experience, special_experience_details, special_experience_years,
                 non_insurance_periods, disability_status, ipk_current,
                 army_service_details, maternity_details, phone_number,
                 updated_at, last_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            '''
            
            params = (
                telegram_id,
                profile_data.get('name'),
                profile_data.get('age'),
                profile_data.get('birth_year'),
                profile_data.get('gender'),
                profile_data.get('region_living'),
                work_regions_json,
                profile_data.get('marital_status'),
                profile_data.get('work_status'),
                maternity_leave_json,
                work_history_json,
                1 if profile_data.get('has_special_experience') else 0,
                profile_data.get('special_experience_details'),
                profile_data.get('special_experience_years'),
                non_insurance_periods_json,
                profile_data.get('disability_status'),
                profile_data.get('ipk_current'),
                profile_data.get('army_service_details'),
                profile_data.get('maternity_details'),
                profile_data.get('phone_number')
            )
            
            self.db.execute_update(query, params)
            logger.info(f"Профиль пользователя {telegram_id} сохранен")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка при сохранении профиля {telegram_id}: {e}")
            return False
    
    def get_profile(self, telegram_id: int) -> Optional[dict]:
        """
        Получить профиль пользователя
        
        Args:
            telegram_id: Telegram ID пользователя
        
        Returns:
            dict: Профиль пользователя или None
        """
        try:
            query = '''
                SELECT telegram_id, name, age, birth_year, gender, region_living,
                       work_regions, marital_status, work_status, maternity_leave,
                       work_history, has_special_experience, special_experience_details, special_experience_years,
                       non_insurance_periods, disability_status, ipk_current,
                       army_service_details, maternity_details, phone_number,
                       created_at, updated_at, last_active, is_active
                FROM user_profiles
                WHERE telegram_id = ?
            '''
            
            results = self.db.execute_query(query, (telegram_id,))
            
            if not results:
                return None
            
            row = results[0]
            
            # Преобразуем в dict
            profile = {
                'telegram_id': row['telegram_id'],
                'name': row['name'],
                'age': row['age'],
                'birth_year': row['birth_year'],
                'gender': row['gender'],
                'region_living': row['region_living'],
                'work_regions': json.loads(row['work_regions']) if row['work_regions'] else [],
                'marital_status': row['marital_status'],
                'work_status': row['work_status'],
                'maternity_leave': json.loads(row['maternity_leave']) if row['maternity_leave'] else None,
                'work_history': json.loads(row['work_history']) if row['work_history'] else [],
                'has_special_experience': bool(row['has_special_experience']),
                'special_experience_details': row['special_experience_details'],
                'special_experience_years': row['special_experience_years'],
                'non_insurance_periods': json.loads(row['non_insurance_periods']) if row['non_insurance_periods'] else [],
                'disability_status': row['disability_status'],
                'ipk_current': row['ipk_current'],
                'army_service_details': row['army_service_details'],
                'maternity_details': row['maternity_details'],
                'phone_number': row['phone_number'],
                'created_at': row['created_at'],
                'updated_at': row['updated_at'],
                'last_active': row['last_active'],
                'is_active': bool(row['is_active'])
            }
            
            return profile
            
        except Exception as e:
            logger.error(f"Ошибка при загрузке профиля {telegram_id}: {e}")
            return None
    
    def update_last_active(self, telegram_id: int) -> bool:
        """
        Обновить время последней активности
        
        Args:
            telegram_id: Telegram ID пользователя
        
        Returns:
            bool: True если успешно
        """
        try:
            query = '''
                UPDATE user_profiles 
                SET last_active = CURRENT_TIMESTAMP 
                WHERE telegram_id = ?
            '''
            
            self.db.execute_update(query, (telegram_id,))
            return True
            
        except Exception as e:
            logger.error(f"Ошибка при обновлении last_active {telegram_id}: {e}")
            return False
    
    def delete_profile(self, telegram_id: int) -> bool:
        """
        Удалить профиль пользователя (и все связанные данные через CASCADE)
        
        Args:
            telegram_id: Telegram ID пользователя
        
        Returns:
            bool: True если успешно
        """
        try:
            query = 'DELETE FROM user_profiles WHERE telegram_id = ?'
            self.db.execute_update(query, (telegram_id,))
            logger.info(f"Профиль пользователя {telegram_id} удален")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка при удалении профиля {telegram_id}: {e}")
            return False
    
    # ========================================================================
    # РАБОТА С ДАННЫМИ ПОЛЬЗОВАТЕЛЯ (анализ выписки + сообщения)
    # ========================================================================
    
    def save_user_messages(self, telegram_id: int, messages: List[dict]) -> bool:
        """
        Сохранить последние 10 сообщений пользователя
        
        Args:
            telegram_id: Telegram ID пользователя
            messages: Список последних 10 сообщений
                [
                    {'content': 'текст', 'timestamp': '2026-01-27T12:30:00'},
                    ...
                ]
        
        Returns:
            bool: True если успешно
        """
        try:
            # Ограничиваем 10 последними
            last_10 = messages[-10:] if len(messages) > 10 else messages
            
            messages_json = json.dumps(last_10, ensure_ascii=False)
            
            query = '''
                INSERT OR REPLACE INTO user_data 
                (telegram_id, last_user_messages, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
            '''
            
            self.db.execute_update(query, (telegram_id, messages_json))
            logger.debug(f"Сообщения пользователя {telegram_id} сохранены ({len(last_10)} шт.)")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка при сохранении сообщений {telegram_id}: {e}")
            return False
    
    def get_user_messages(self, telegram_id: int) -> List[dict]:
        """
        Получить последние 10 сообщений пользователя
        
        Args:
            telegram_id: Telegram ID пользователя
        
        Returns:
            List[dict]: Список сообщений
        """
        try:
            query = '''
                SELECT last_user_messages 
                FROM user_data 
                WHERE telegram_id = ?
            '''
            
            results = self.db.execute_query(query, (telegram_id,))
            
            if not results or not results[0]['last_user_messages']:
                return []
            
            messages = json.loads(results[0]['last_user_messages'])
            return messages
            
        except Exception as e:
            logger.error(f"Ошибка при загрузке сообщений {telegram_id}: {e}")
            return []
    
    def add_user_message(self, telegram_id: int, content: str) -> bool:
        """
        Добавить новое сообщение пользователя (сохраняет последние 10)
        
        Args:
            telegram_id: Telegram ID пользователя
            content: Текст сообщения
        
        Returns:
            bool: True если успешно
        """
        try:
            # Проверяем существование профиля (нужно для FOREIGN KEY)
            profile = self.get_profile(telegram_id)
            
            if not profile:
                # Создаем минимальный профиль для сохранения сообщений
                try:
                    query = '''
                        INSERT OR IGNORE INTO user_profiles 
                        (telegram_id, created_at, updated_at, last_active, is_active)
                        VALUES (?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 1)
                    '''
                    self.db.execute_update(query, (telegram_id,))
                    logger.info(f"Создан минимальный профиль для пользователя {telegram_id}")
                except Exception as e:
                    logger.error(f"Ошибка создания минимального профиля {telegram_id}: {e}")
                    return False
            
            # Получаем текущие сообщения
            messages = self.get_user_messages(telegram_id)
            
            # Добавляем новое
            new_message = {
                'content': content,
                'timestamp': datetime.now().isoformat()
            }
            messages.append(new_message)
            
            # Сохраняем (автоматически ограничит до 10)
            return self.save_user_messages(telegram_id, messages)
            
        except Exception as e:
            logger.error(f"Ошибка при добавлении сообщения {telegram_id}: {e}")
            return False
    
    def save_sfr_analysis(self, telegram_id: int, analysis_data: dict) -> bool:
        """
        Сохранить анализ выписки СФР
        
        Args:
            telegram_id: Telegram ID пользователя
            analysis_data: Данные анализа
                {
                    'upload_date': '2026-01-27',
                    'stazh_years': 15,
                    'stazh_months': 3,
                    'ipk_total': 45.5,
                    'retirement_date': '2045-08-15',
                    'estimated_pension': 18500,
                    ...
                }
        
        Returns:
            bool: True если успешно
        """
        try:
            analysis_json = json.dumps(analysis_data, ensure_ascii=False)
            
            query = '''
                INSERT OR REPLACE INTO user_data 
                (telegram_id, sfr_analysis, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
            '''
            
            self.db.execute_update(query, (telegram_id, analysis_json))
            logger.info(f"Анализ СФР для пользователя {telegram_id} сохранен")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка при сохранении анализа СФР {telegram_id}: {e}")
            return False
    
    def get_sfr_analysis(self, telegram_id: int) -> Optional[dict]:
        """
        Получить анализ выписки СФР
        
        Args:
            telegram_id: Telegram ID пользователя
        
        Returns:
            dict: Данные анализа или None
        """
        try:
            query = '''
                SELECT sfr_analysis 
                FROM user_data 
                WHERE telegram_id = ?
            '''
            
            results = self.db.execute_query(query, (telegram_id,))
            
            if not results or not results[0]['sfr_analysis']:
                return None
            
            analysis = json.loads(results[0]['sfr_analysis'])
            return analysis
            
        except Exception as e:
            logger.error(f"Ошибка при загрузке анализа СФР {telegram_id}: {e}")
            return None
    
    def get_user_data(self, telegram_id: int) -> Optional[dict]:
        """
        Получить все данные пользователя (анализ СФР и сообщения)
        
        Args:
            telegram_id: Telegram ID пользователя
        
        Returns:
            dict: Данные пользователя или None
        """
        try:
            query = '''
                SELECT sfr_analysis, last_user_messages, updated_at
                FROM user_data 
                WHERE telegram_id = ?
            '''
            
            results = self.db.execute_query(query, (telegram_id,))
            
            if not results:
                return None
            
            row = results[0]
            
            user_data = {
                'sfr_analysis': json.loads(row['sfr_analysis']) if row['sfr_analysis'] else None,
                'last_user_messages': json.loads(row['last_user_messages']) if row['last_user_messages'] else [],
                'updated_at': row['updated_at']
            }
            
            return user_data
            
        except Exception as e:
            logger.error(f"Ошибка при загрузке данных пользователя {telegram_id}: {e}")
            return None
    
    # ========================================================================
    # ПОЛНАЯ ИСТОРИЯ СООБЩЕНИЙ (опционально)
    # ========================================================================
    
    def add_message_to_history(self, telegram_id: int, role: str, content: str) -> bool:
        """
        Добавить сообщение в полную историю (для аналитики)
        
        Args:
            telegram_id: Telegram ID пользователя
            role: 'user' или 'assistant'
            content: Текст сообщения
        
        Returns:
            bool: True если успешно
        """
        try:
            query = '''
                INSERT INTO message_history (telegram_id, role, content)
                VALUES (?, ?, ?)
            '''
            
            self.db.execute_update(query, (telegram_id, role, content))
            return True
            
        except Exception as e:
            logger.error(f"Ошибка при добавлении в историю {telegram_id}: {e}")
            return False
    
    def get_message_history(self, telegram_id: int, limit: int = 50) -> List[dict]:
        """
        Получить полную историю сообщений
        
        Args:
            telegram_id: Telegram ID пользователя
            limit: Максимальное количество сообщений
        
        Returns:
            List[dict]: История сообщений
        """
        try:
            query = '''
                SELECT role, content, timestamp 
                FROM message_history 
                WHERE telegram_id = ? 
                ORDER BY timestamp DESC 
                LIMIT ?
            '''
            
            results = self.db.execute_query(query, (telegram_id, limit))
            
            messages = [
                {
                    'role': row['role'],
                    'content': row['content'],
                    'timestamp': row['timestamp']
                }
                for row in results
            ]
            
            # Возвращаем в хронологическом порядке
            return list(reversed(messages))
            
        except Exception as e:
            logger.error(f"Ошибка при загрузке истории {telegram_id}: {e}")
            return []
    
    # ========================================================================
    # СТАТИСТИКА И АНАЛИТИКА
    # ========================================================================
    
    def get_all_users(self, active_only: bool = False) -> List[dict]:
        """
        Получить список всех пользователей
        
        Args:
            active_only: Только активные пользователи (за последние 30 дней)
        
        Returns:
            List[dict]: Список пользователей
        """
        try:
            if active_only:
                query = '''
                    SELECT telegram_id, name, gender, region_living, last_active
                    FROM user_profiles
                    WHERE is_active = 1 AND last_active >= datetime('now', '-30 days')
                    ORDER BY last_active DESC
                '''
            else:
                query = '''
                    SELECT telegram_id, name, gender, region_living, last_active
                    FROM user_profiles
                    ORDER BY created_at DESC
                '''
            
            results = self.db.execute_query(query)
            
            users = [
                {
                    'telegram_id': row['telegram_id'],
                    'name': row['name'],
                    'gender': row['gender'],
                    'region_living': row['region_living'],
                    'last_active': row['last_active']
                }
                for row in results
            ]
            
            return users
            
        except Exception as e:
            logger.error(f"Ошибка при получении списка пользователей: {e}")
            return []
    
    def get_user_count(self) -> dict:
        """
        Получить статистику по пользователям
        
        Returns:
            dict: Статистика
        """
        try:
            stats = {}
            
            # Всего пользователей
            query = 'SELECT COUNT(*) as cnt FROM user_profiles'
            result = self.db.execute_query(query)
            stats['total'] = result[0]['cnt'] if result else 0
            
            # Активных за последние 30 дней
            query = '''
                SELECT COUNT(*) as cnt FROM user_profiles 
                WHERE last_active >= datetime('now', '-30 days')
            '''
            result = self.db.execute_query(query)
            stats['active_30d'] = result[0]['cnt'] if result else 0
            
            # С анализом выписки
            query = '''
                SELECT COUNT(*) as cnt FROM user_data 
                WHERE sfr_analysis IS NOT NULL
            '''
            result = self.db.execute_query(query)
            stats['with_sfr_analysis'] = result[0]['cnt'] if result else 0
            
            # По полу
            query = 'SELECT gender, COUNT(*) as cnt FROM user_profiles GROUP BY gender'
            results = self.db.execute_query(query)
            stats['by_gender'] = {row['gender']: row['cnt'] for row in results}
            
            return stats
            
        except Exception as e:
            logger.error(f"Ошибка при получении статистики: {e}")
            return {}
    
    def save_sfr_analysis(self, telegram_id: int, sfr_data: dict) -> bool:
        """
        Сохранить анализ выписки СФР
        
        Args:
            telegram_id: Telegram ID пользователя
            sfr_data: Данные анализа выписки
            
        Returns:
            bool: True если успешно
        """
        try:
            conn = self.db.get_connection()
            cursor = conn.cursor()
            
            # Проверяем существует ли запись user_data
            cursor.execute('SELECT telegram_id FROM user_data WHERE telegram_id = ?', (telegram_id,))
            exists = cursor.fetchone()
            
            sfr_json = json.dumps(sfr_data, ensure_ascii=False)
            
            if exists:
                # Обновляем
                cursor.execute('''
                    UPDATE user_data 
                    SET sfr_analysis = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE telegram_id = ?
                ''', (sfr_json, telegram_id))
            else:
                # Создаем
                cursor.execute('''
                    INSERT INTO user_data (telegram_id, sfr_analysis)
                    VALUES (?, ?)
                ''', (telegram_id, sfr_json))
            
            conn.commit()
            conn.close()
            
            logger.info(f"Анализ СФР сохранен для пользователя {telegram_id}")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка при сохранении анализа СФР: {e}")
            return False
    
    # ========================================================================
    # РАБОТА С ЗАЯВКАМИ НА КОНСУЛЬТАЦИЮ
    # ========================================================================
    
    def create_consultation_request(self, telegram_id: int, html_file_path: str) -> int:
        """
        Создать заявку на консультацию
        
        Args:
            telegram_id: Telegram ID пользователя
            html_file_path: Путь к HTML файлу с заявкой
            
        Returns:
            int: ID созданной заявки (request_id)
        """
        try:
            conn = self.db.get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO consultation_requests (telegram_id, html_file_path, status)
                VALUES (?, ?, 'pending')
            ''', (telegram_id, html_file_path))
            
            request_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            logger.info(f"Создана заявка на консультацию #{request_id} для пользователя {telegram_id}")
            return request_id
            
        except Exception as e:
            logger.error(f"Ошибка при создании заявки на консультацию: {e}")
            return 0
    
    def get_consultation_request(self, request_id: int) -> Optional[Dict]:
        """
        Получить заявку на консультацию по ID
        
        Args:
            request_id: ID заявки
            
        Returns:
            dict | None: Данные заявки или None
        """
        try:
            query = 'SELECT * FROM consultation_requests WHERE request_id = ?'
            results = self.db.execute_query(query, (request_id,))
            
            if results:
                return dict(results[0])
            return None
            
        except Exception as e:
            logger.error(f"Ошибка при получении заявки: {e}")
            return None
    
    def get_user_consultation_requests(self, telegram_id: int) -> List[Dict]:
        """
        Получить все заявки пользователя
        
        Args:
            telegram_id: Telegram ID пользователя
            
        Returns:
            list: Список заявок
        """
        try:
            query = '''
                SELECT * FROM consultation_requests 
                WHERE telegram_id = ?
                ORDER BY created_at DESC
            '''
            results = self.db.execute_query(query, (telegram_id,))
            
            return [dict(row) for row in results]
            
        except Exception as e:
            logger.error(f"Ошибка при получении заявок пользователя: {e}")
            return []
    
    def update_consultation_status(self, request_id: int, status: str) -> bool:
        """
        Обновить статус заявки
        
        Args:
            request_id: ID заявки
            status: Новый статус (pending/processed/cancelled)
            
        Returns:
            bool: True если успешно
        """
        try:
            query = '''
                UPDATE consultation_requests 
                SET status = ?, processed_at = CURRENT_TIMESTAMP
                WHERE request_id = ?
            '''
            self.db.execute_update(query, (status, request_id))
            
            logger.info(f"Статус заявки #{request_id} обновлен на '{status}'")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка при обновлении статуса заявки: {e}")
            return False
    
    # ========================================================================
    # РАБОТА С ИСТОРИЕЙ СЕССИИ (для текущего диалога)
    # ========================================================================
    
    def get_last_active(self, telegram_id: int) -> Optional[datetime]:
        """
        Получить время последней активности пользователя
        
        Args:
            telegram_id: Telegram ID пользователя
            
        Returns:
            datetime | None: Время последней активности или None
        """
        try:
            query = 'SELECT last_active FROM user_profiles WHERE telegram_id = ?'
            results = self.db.execute_query(query, (telegram_id,))
            
            if results and results[0]['last_active']:
                # Преобразуем строку в datetime
                from datetime import datetime
                return datetime.fromisoformat(results[0]['last_active'])
            
            return None
            
        except Exception as e:
            logger.error(f"Ошибка при получении last_active для {telegram_id}: {e}")
            return None
    
    def get_session_history(self, telegram_id: int, limit: int = 50) -> List[dict]:
        """
        Получить историю текущей сессии
        
        Args:
            telegram_id: Telegram ID пользователя
            limit: Максимальное количество сообщений
            
        Returns:
            List[dict]: История сессии [{"role": "user|assistant", "content": "текст", "timestamp": "..."}]
        """
        try:
            query = '''
                SELECT role, content, timestamp 
                FROM session_history 
                WHERE telegram_id = ? 
                ORDER BY timestamp ASC
                LIMIT ?
            '''
            
            results = self.db.execute_query(query, (telegram_id, limit))
            
            messages = [
                {
                    'role': row['role'],
                    'content': row['content'],
                    'timestamp': row['timestamp']
                }
                for row in results
            ]
            
            return messages
            
        except Exception as e:
            logger.error(f"Ошибка при загрузке истории сессии {telegram_id}: {e}")
            return []
    
    def clear_session_history(self, telegram_id: int) -> bool:
        """
        Очистить историю сессии пользователя
        
        Args:
            telegram_id: Telegram ID пользователя
            
        Returns:
            bool: True если успешно
        """
        try:
            query = 'DELETE FROM session_history WHERE telegram_id = ?'
            self.db.execute_update(query, (telegram_id,))
            logger.debug(f"История сессии для пользователя {telegram_id} очищена")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка при очистке истории сессии {telegram_id}: {e}")
            return False
    
    def add_session_message(self, telegram_id: int, role: str, content: str, session_start: Optional[datetime] = None) -> bool:
        """
        Добавить сообщение в историю сессии
        
        Args:
            telegram_id: Telegram ID пользователя
            role: 'user' или 'assistant'
            content: Текст сообщения
            session_start: Время начала сессии (для группировки)
            
        Returns:
            bool: True если успешно
        """
        try:
            if session_start is None:
                session_start = datetime.now()
            
            query = '''
                INSERT INTO session_history (telegram_id, role, content, session_start)
                VALUES (?, ?, ?, ?)
            '''
            
            self.db.execute_update(query, (telegram_id, role, content, session_start.isoformat()))
            return True
            
        except Exception as e:
            logger.error(f"Ошибка при добавлении сообщения в сессию {telegram_id}: {e}")
            return False
    
    # ========================================================================
    # ПОЛНАЯ ОЧИСТКА ДАННЫХ ПОЛЬЗОВАТЕЛЯ
    # ========================================================================
    
    def delete_all_user_data(self, telegram_id: int) -> bool:
        """
        ПОЛНОЕ УДАЛЕНИЕ всех данных пользователя из всех таблиц БД.
        
        Удаляет:
        - Профиль из user_profiles
        - Данные из user_data (анализ СФР, сообщения)
        - Историю сообщений из message_history
        - Историю сессии из session_history
        - Заявки на консультацию из consultation_requests
        
        Args:
            telegram_id: Telegram ID пользователя
            
        Returns:
            bool: True если успешно удалено
        """
        try:
            logger.warning(f"[DELETE_ALL] Начинаю полное удаление данных пользователя {telegram_id}")
            
            conn = self.db.get_connection()
            cursor = conn.cursor()
            
            # 1. Удаляем из consultation_requests
            cursor.execute('DELETE FROM consultation_requests WHERE telegram_id = ?', (telegram_id,))
            deleted_consultations = cursor.rowcount
            logger.info(f"[DELETE_ALL] Удалено заявок на консультацию: {deleted_consultations}")
            
            # 2. Удаляем из session_history
            cursor.execute('DELETE FROM session_history WHERE telegram_id = ?', (telegram_id,))
            deleted_sessions = cursor.rowcount
            logger.info(f"[DELETE_ALL] Удалено записей из истории сессии: {deleted_sessions}")
            
            # 3. Удаляем из message_history
            cursor.execute('DELETE FROM message_history WHERE telegram_id = ?', (telegram_id,))
            deleted_messages = cursor.rowcount
            logger.info(f"[DELETE_ALL] Удалено сообщений из истории: {deleted_messages}")
            
            # 4. Удаляем из user_data
            cursor.execute('DELETE FROM user_data WHERE telegram_id = ?', (telegram_id,))
            deleted_data = cursor.rowcount
            logger.info(f"[DELETE_ALL] Удалено записей из user_data: {deleted_data}")
            
            # 5. Удаляем из user_profiles (главная таблица)
            cursor.execute('DELETE FROM user_profiles WHERE telegram_id = ?', (telegram_id,))
            deleted_profile = cursor.rowcount
            logger.info(f"[DELETE_ALL] Удалено профилей: {deleted_profile}")
            
            conn.commit()
            conn.close()
            
            logger.warning(f"[DELETE_ALL] ✅ Все данные пользователя {telegram_id} успешно удалены")
            logger.info(f"[DELETE_ALL] Итого удалено: профилей={deleted_profile}, данных={deleted_data}, " +
                       f"сообщений={deleted_messages}, сессий={deleted_sessions}, консультаций={deleted_consultations}")
            
            return True
            
        except Exception as e:
            logger.error(f"[DELETE_ALL] ❌ Ошибка при удалении данных пользователя {telegram_id}: {e}", exc_info=True)
            return False
