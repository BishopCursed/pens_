from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional
import os


class Settings(BaseSettings):
    """Конфигурация приложения"""
    
    # Telegram
    telegram_bot_token: str = Field(..., env='TELEGRAM_BOT_TOKEN')
    
    # LLM Provider Configuration (только GigaChat)
    llm_provider: str = Field(default='gigachat', env='LLM_PROVIDER')
    
    # GigaChat (единственный провайдер)
    gigachat_credentials: Optional[str] = Field(default=None, env='GIGACHAT_CREDENTIALS')
    gigachat_client_id: Optional[str] = Field(default=None, env='GIGACHAT_CLIENT_ID')
    gigachat_client_secret: Optional[str] = Field(default=None, env='GIGACHAT_CLIENT_SECRET')
    gigachat_scope: str = Field(default='GIGACHAT_API_PERS', env='GIGACHAT_SCOPE')
    gigachat_model: str = Field(default='GigaChat', env='GIGACHAT_MODEL')
    gigachat_embedding_model: str = Field(default='Embeddings', env='GIGACHAT_EMBEDDING_MODEL')
    gigachat_verify_ssl: bool = Field(default=True, env='GIGACHAT_VERIFY_SSL')
    gigachat_ca_bundle: Optional[str] = Field(default=None, env='GIGACHAT_CA_BUNDLE')
    gigachat_batch_size: int = Field(default=2, env='GIGACHAT_BATCH_SIZE')
    
    # Embeddings provider (только GigaChat)
    embedding_provider: str = Field(default='gigachat', env='EMBEDDING_PROVIDER')
    
    # FAISS
    faiss_persist_dir: str = Field(default='./faiss_db', env='FAISS_PERSIST_DIR')
    faiss_collection_name: str = Field(default='pension_knowledge', env='FAISS_COLLECTION_NAME')
    
    # Pension API
    pension_api_url: str = Field(default='https://web.my-pension.ru/api/external/', env='PENSION_API_URL')
    pension_api_token: str = Field(..., env='PENSION_API_TOKEN')
    
    # Analyzer Bot
    analyzer_bot_url: Optional[str] = Field(default=None, env='ANALYZER_BOT_URL')
    
    # RAG Configuration
    chunk_size: int = Field(default=800, env='CHUNK_SIZE')
    chunk_overlap: int = Field(default=150, env='CHUNK_OVERLAP')
    top_k_results: int = Field(default=5, env='TOP_K_RESULTS')
    
    # Paths
    data_dir: str = Field(default='./data', env='DATA_DIR')
    log_dir: str = Field(default='./logs', env='LOG_DIR')
    
    # Debug
    debug: bool = Field(default=False, env='DEBUG')
    log_level: str = Field(default='INFO', env='LOG_LEVEL')
    
    class Config:
        env_file = '.env'
        env_file_encoding = 'utf-8'
        case_sensitive = False


# Создаем глобальный экземпляр настроек
settings = Settings()
