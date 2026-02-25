"""Генерация embeddings через GigaChat API"""
import requests
import time
from typing import List
from loguru import logger
import sys

# Настройка логирования
logger.remove()
logger.add(sys.stderr, level="INFO")


class GigaChatEmbeddings:
    """Класс для генерации embeddings через GigaChat API"""
    
    def __init__(
        self,
        credentials: str,
        scope: str = "GIGACHAT_API_PERS",
        model: str = "Embeddings",
        verify_ssl: bool = True,
        ca_bundle: str = None
    ):
        """
        Инициализация клиента GigaChat для embeddings
        
        Args:
            credentials: Base64-encoded строка "client_id:client_secret"
            scope: Тип доступа (GIGACHAT_API_PERS / GIGACHAT_API_CORP)
            model: Название модели для embeddings ("Embeddings" или "EmbeddingsGigaR")
            verify_ssl: Проверка SSL сертификатов (если False, отключает проверку)
            ca_bundle: Путь к файлу с CA сертификатами
        """
        self.credentials = credentials
        self.scope = scope
        self.model = model
        
        # Определяем параметр verify для requests
        if ca_bundle:
            self.verify_ssl = ca_bundle  # Путь к bundle сертификатов
        elif verify_ssl:
            self.verify_ssl = True  # Использовать системные сертификаты
        else:
            self.verify_ssl = False  # Отключить проверку SSL
        
        self.base_url = "https://gigachat.devices.sberbank.ru/api/v1"
        self.auth_url = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
        
        self.access_token = None
        self.token_expires_at = 0
        
        # Размерность векторов (будет определена при первом запросе)
        self.dimension = None
        
        # Информация о разбиении текстов (для создания дополнительных чанков)
        self.split_info = None
        
        logger.info(f"Инициализация GigaChat embeddings с моделью {model}")
        
        # Получаем токен при инициализации
        self._get_access_token()
    
    def _get_access_token(self) -> str:
        """
        Получение OAuth токена доступа (действует 30 минут)
        
        Returns:
            Access token
        """
        # Проверяем, не истек ли текущий токен
        if self.access_token and time.time() < self.token_expires_at - 60:
            return self.access_token
        
        logger.info("Запрос нового access token для embeddings...")
        
        try:
            import uuid
            
            headers = {
                'Content-Type': 'application/x-www-form-urlencoded',
                'Accept': 'application/json',
                'RqUID': str(uuid.uuid4()),
                'Authorization': f'Basic {self.credentials}'
            }
            
            data = {
                'scope': self.scope
            }
            
            response = requests.post(
                self.auth_url,
                headers=headers,
                data=data,
                verify=self.verify_ssl,
                timeout=30
            )
            
            if response.status_code == 200:
                token_data = response.json()
                self.access_token = token_data['access_token']
                self.token_expires_at = token_data.get('expires_at', time.time() + 1800)
                
                logger.info(f"✅ Access token получен для embeddings")
                return self.access_token
            else:
                logger.error(f"❌ Ошибка получения токена: {response.status_code} {response.text}")
                raise Exception(f"Не удалось получить access token: {response.status_code}")
                
        except Exception as e:
            logger.error(f"❌ Ошибка при запросе токена: {e}")
            raise
    
    
    def embed_documents(self, texts: List[str], batch_size: int = None) -> List[List[float]]:
        """
        Генерация embeddings для списка документов
        
        Args:
            texts: Список текстов для генерации embeddings
            batch_size: Размер батча (None = автоматический подбор)
            
        Returns:
            Список векторов embeddings
        """
        if not texts:
            return []
        
        # Сбрасываем информацию о разбиении
        self.split_info = None
        
        # Автоматический подбор batch size на основе размера чанков
        if batch_size is None:
            avg_length = sum(len(t) for t in texts) / len(texts)
            if avg_length > 600:
                batch_size = 1  # Очень большие чанки (близко к лимиту 650)
            elif avg_length > 500:
                batch_size = 2  # Большие чанки
            elif avg_length > 350:
                batch_size = 3  # Средние чанки
            else:
                batch_size = 5  # Маленькие чанки
            
            logger.info(f"📊 Автоматический batch_size = {batch_size} (средняя длина: {avg_length:.0f} символов)")
        
        all_embeddings = []
        total_texts = len(texts)
        
        logger.info(f"Генерация embeddings для {total_texts} документов (батчами по {batch_size})...")
        
        # Обрабатываем батчами
        for i in range(0, total_texts, batch_size):
            batch = texts[i:i + batch_size]
            batch_num = i // batch_size + 1
            total_batches = (total_texts + batch_size - 1) // batch_size
            
            # Логируем размер батча для отладки
            batch_total_chars = sum(len(t) for t in batch)
            avg_chars = batch_total_chars // len(batch) if batch else 0
            logger.info(f"Батч {batch_num}/{total_batches} ({len(batch)} текстов, ~{avg_chars} символов/текст)...")
            
            # Retry логика для 429 (Too Many Requests)
            max_retries = 3
            retry_delay = 5.0
            success = False
            
            for retry in range(max_retries):
                try:
                    result = self._generate_embeddings_batch(batch, batch_start_idx=i)
                    
                    # Проверяем, вернулся ли кортеж (текст был разбит) или просто список
                    if isinstance(result, tuple):
                        batch_embeddings, text_mapping, split_texts = result
                        
                        # Сохраняем информацию о разбиении
                        if self.split_info is None:
                            self.split_info = {
                                'embeddings': [],
                                'text_mapping': [],
                                'split_texts': [],
                                'batch_offsets': []
                            }
                        
                        # Сохраняем offset для корректного маппинга
                        current_offset = len(self.split_info['embeddings'])
                        self.split_info['batch_offsets'].append({
                            'original_start': i,
                            'split_start': current_offset,
                            'count': len(batch_embeddings)
                        })
                        
                        self.split_info['embeddings'].extend(batch_embeddings)
                        # Корректируем text_mapping относительно глобальных индексов
                        self.split_info['text_mapping'].extend([idx + i for idx in text_mapping])
                        self.split_info['split_texts'].extend(split_texts)
                        
                        all_embeddings.extend(batch_embeddings)
                    else:
                        batch_embeddings = result
                        all_embeddings.extend(batch_embeddings)
                    
                    # Определяем размерность при первом успешном запросе
                    if self.dimension is None and batch_embeddings:
                        if isinstance(batch_embeddings[0], list):
                            self.dimension = len(batch_embeddings[0])
                            logger.info(f"Размерность embeddings: {self.dimension}")
                    
                    # Успешно обработан
                    success = True
                    break
                    
                except Exception as e:
                    error_msg = str(e)
                    
                    # Проверяем на 429 (Too Many Requests)
                    if '429' in error_msg and retry < max_retries - 1:
                        logger.warning(f"⚠️  429 Too Many Requests. Retry {retry + 1}/{max_retries} через {retry_delay}с...")
                        time.sleep(retry_delay)
                        retry_delay *= 2  # Exponential backoff
                        continue
                    
                    # Для других ошибок или последняя попытка
                    logger.error(f"❌ Ошибка при обработке батча {batch_num}: {e}")
                    break
            
            # Если не удалось обработать батч, добавляем нулевые векторы
            if not success:
                if self.dimension:
                    all_embeddings.extend([[0.0] * self.dimension for _ in batch])
                else:
                    # Если размерность еще не определена, используем стандартную
                    all_embeddings.extend([[0.0] * 1024 for _ in batch])
            
            # Задержка между батчами для защиты от 429 (Too Many Requests)
            if i + batch_size < total_texts:
                time.sleep(2.0)  # Было 0.5с → стало 2.0с для стабильности
        
        logger.info(f"✅ Сгенерировано {len(all_embeddings)} embeddings")
        return all_embeddings
    
    def embed_query(self, text: str) -> List[float]:
        """
        Генерация embedding для одного запроса
        
        Args:
            text: Текст запроса
            
        Returns:
            Вектор embedding
        """
        try:
            result = self._generate_embeddings_batch([text])
            
            # Обрабатываем случай если вернулся кортеж (запрос был разбит)
            if isinstance(result, tuple):
                embeddings, text_mapping, split_texts = result
                # Для запроса берем первую часть
                logger.warning(f"⚠️ Запрос был разбит на {len(embeddings)} частей, используем первую часть")
            else:
                embeddings = result
            
            # Определяем размерность при первом успешном запросе
            if self.dimension is None and embeddings:
                self.dimension = len(embeddings[0])
                logger.debug(f"Размерность embeddings: {self.dimension}")
            
            return embeddings[0] if embeddings else ([0.0] * (self.dimension or 1024))
            
        except Exception as e:
            logger.error(f"❌ Ошибка при генерации embedding для запроса: {e}")
            return [0.0] * (self.dimension or 1024)
    
    def _generate_embeddings_batch(self, texts: List[str], batch_start_idx: int = 0):
        """
        Генерация embeddings для батча текстов
        
        Args:
            texts: Список текстов
            
        Returns:
            Список векторов embeddings
        """
        # КРИТИЧНО: Проверяем размер КАЖДОГО текста
        # GigaChat API лимит: 514 токенов ≈ 650 символов (консервативно)
        MAX_TEXT_CHARS = 650  # Безопасный лимит для одного текста
        MAX_PAYLOAD_CHARS = 6000  # Лимит для всего батча
        
        # Проверяем каждый текст и разбиваем слишком большие
        processed_texts = []
        text_mapping = []  # Маппинг: индекс обработанного текста -> индекс оригинального текста
        
        for i, text in enumerate(texts):
            if len(text) > MAX_TEXT_CHARS:
                logger.warning(
                    f"⚠️ Текст #{i} слишком большой ({len(text)} символов > {MAX_TEXT_CHARS}). "
                    f"Разбиваем на части с overlap для сохранения контекста..."
                )
                
                # Разбиваем текст на части с overlap (чтобы не потерять контекст)
                chunk_size = MAX_TEXT_CHARS - 100  # 550 символов на чанк
                overlap = 50  # Overlap для сохранения контекста
                
                parts = []
                start = 0
                while start < len(text):
                    end = start + chunk_size
                    part = text[start:end]
                    parts.append(part)
                    text_mapping.append(i)  # Запоминаем, что эта часть принадлежит тексту #i
                    
                    # Если это не последняя часть, двигаемся с overlap
                    if end < len(text):
                        start = end - overlap
                    else:
                        break
                
                logger.info(f"   → Разбито на {len(parts)} частей (по ~{chunk_size} символов с overlap {overlap})")
                processed_texts.extend(parts)
            else:
                processed_texts.append(text)
                text_mapping.append(i)
        
        # Проверяем общий размер батча
        total_chars = sum(len(t) for t in processed_texts)
        
        if total_chars > MAX_PAYLOAD_CHARS:
            logger.warning(f"⚠️ Батч слишком большой ({total_chars} символов), разбиваем оригинальные тексты...")
            # Разбиваем ОРИГИНАЛЬНЫЕ тексты на 2 части (не processed!)
            # Это сохранит правильный маппинг
            mid = len(texts) // 2
            result1 = self._generate_embeddings_batch(texts[:mid], batch_start_idx=batch_start_idx)
            result2 = self._generate_embeddings_batch(texts[mid:], batch_start_idx=batch_start_idx + mid)
            
            # Обрабатываем случаи когда результаты - кортежи
            if isinstance(result1, tuple) or isinstance(result2, tuple):
                # Хотя бы один результат - кортеж, значит были разбиения
                emb1, map1, txt1 = result1 if isinstance(result1, tuple) else (result1, list(range(len(result1))), [chunk['content'] for chunk in texts[:mid]])
                emb2, map2, txt2 = result2 if isinstance(result2, tuple) else (result2, [i + mid for i in range(len(result2))], [chunk['content'] for chunk in texts[mid:]])
                
                # Корректируем маппинг для второй части
                map2_adjusted = [idx for idx in map2]
                
                return (emb1 + emb2, map1 + map2_adjusted, txt1 + txt2)
            else:
                # Оба результата - обычные списки
                return result1 + result2
        
        # Обновляем токен если нужно
        self._get_access_token()
        
        try:
            headers = {
                'Content-Type': 'application/json',
                'Accept': 'application/json',
                'Authorization': f'Bearer {self.access_token}'
            }
            
            # GigaChat API принимает массив строк
            payload = {
                'model': self.model,
                'input': processed_texts  # ИСПРАВЛЕНО: используем обработанные тексты
            }
            
            response = requests.post(
                f"{self.base_url}/embeddings",
                headers=headers,
                json=payload,
                verify=self.verify_ssl,
                timeout=120
            )
            
            if response.status_code == 200:
                result = response.json()
                # Извлекаем embeddings из ответа
                # Формат: {"data": [{"embedding": [...], "index": 0}, ...]}
                embeddings = [item['embedding'] for item in sorted(result['data'], key=lambda x: x['index'])]
                
                # Если были разбитые тексты, возвращаем ВСЕ embeddings + маппинг
                # Caller должен создать отдельные чанки для каждой части
                if len(text_mapping) > len(texts):
                    logger.info(f"   → Текст(ы) разбиты: возвращаем {len(embeddings)} embeddings для {len(texts)} оригинальных текстов")
                    # Возвращаем кортеж (embeddings, text_mapping, processed_texts)
                    return (embeddings, text_mapping, processed_texts)
                
                return embeddings
                
            elif response.status_code == 401:
                # Токен истек, обновляем и повторяем запрос
                logger.warning("⚠️ Токен истек, обновляем...")
                self.access_token = None
                self._get_access_token()
                return self._generate_embeddings_batch(texts)
                
            else:
                logger.error(f"❌ Ошибка GigaChat API: {response.status_code} {response.text}")
                raise Exception(f"GigaChat API error: {response.status_code}")
                
        except requests.exceptions.Timeout:
            logger.error("❌ Timeout при запросе к GigaChat embeddings")
            raise
            
        except Exception as e:
            logger.error(f"❌ Ошибка при генерации embeddings: {e}")
            raise
