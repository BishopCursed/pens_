"""Главный файл Telegram бота"""
import sys
from loguru import logger
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ConversationHandler,
    CallbackQueryHandler,
    filters
)
from telegram import Update

from bot.config import settings
from bot.handlers.start import (
    start_command, help_command, reset_command, handle_back_to_start,
    clear_all_command, handle_confirm_clear_all, handle_cancel_clear_all
)
from bot.handlers.message_router import (
    route_message, handle_scenario_selection
)
from bot.handlers.scenario_consultation import (
    handle_privacy_consent
)
from bot.handlers.profile_fill import (
    start_fill_profile, collect_name, collect_age, collect_region_living,
    collect_work_regions, collect_work_started_age, collect_non_insurance_periods,
    collect_disability, handle_button_choice, finish_fill_profile, cancel_fill_profile,
    NAME, AGE, REGION_LIVING, WORK_REGIONS, WORK_STARTED_AGE,
    NON_INSURANCE_PERIODS, DISABILITY
)
from bot.handlers.document_handler import handle_document as handle_sfr_document

from rag.vector_store import VectorStore
from rag.retriever import PensionRetriever
from llm.gigachat_client import GigaChatClient, PensionAssistant
from db import Database, UserRepository

# Настройка логирования
logger.remove()
logger.add(sys.stderr, level=settings.log_level)
logger.add(f"{settings.log_dir}/bot.log", rotation="1 day", retention="7 days")


async def initialize_bot(application: Application):
    """Инициализация компонентов бота при старте"""
    logger.info("=" * 60)
    logger.info("ИНИЦИАЛИЗАЦИЯ БОТА")
    logger.info("=" * 60)
    
    try:
        # Инициализация базы данных
        logger.info("Инициализация базы данных...")
        db = Database('data/users.db')
        user_repo = UserRepository(db)
        application.bot_data['db'] = db
        application.bot_data['user_repo'] = user_repo
        logger.info("✅ База данных инициализирована")
        
        # Инициализация GigaChat клиента
        logger.info("Инициализация GigaChat клиента...")
        llm_client = GigaChatClient(
            credentials=settings.gigachat_credentials,
            scope=settings.gigachat_scope,
            model=settings.gigachat_model,
            ca_bundle=settings.gigachat_ca_bundle
        )
        logger.info("✅ GigaChat клиент инициализирован")
        
        # Инициализация векторного хранилища
        logger.info("Инициализация векторного хранилища FAISS...")
        vector_store = VectorStore(
            collection_name=settings.faiss_collection_name,
            persist_directory=settings.faiss_persist_dir,
            embedding_model=settings.gigachat_embedding_model,
            embedding_provider=settings.embedding_provider,
            gigachat_credentials=settings.gigachat_credentials,
            gigachat_scope=settings.gigachat_scope,
            gigachat_ca_bundle=settings.gigachat_ca_bundle
        )
        
        doc_count = vector_store.get_collection_count()
        logger.info(f"Документов в базе: {doc_count}")
        
        if doc_count == 0:
            logger.warning("⚠️ База знаний пуста! Запустите индексацию: python smart_index.py")
        
        # Инициализация ретривера
        logger.info("Инициализация ретривера...")
        retriever = PensionRetriever(
            vector_store=vector_store,
            top_k=settings.top_k_results
        )
        
        # Инициализация ассистента (со встроенным веб-поиском GigaChat)
        logger.info("Инициализация пенсионного ассистента...")
        assistant = PensionAssistant(
            gigachat_client=llm_client,
            retriever=retriever
        )
        
        # Сохранение в bot_data для доступа из хендлеров
        application.bot_data['assistant'] = assistant
        application.bot_data['vector_store'] = vector_store
        application.bot_data['retriever'] = retriever
        
        logger.info("=" * 60)
        logger.info("✅ БОТ УСПЕШНО ИНИЦИАЛИЗИРОВАН")
        logger.info("=" * 60)
        
    except Exception as e:
        logger.error(f"❌ Ошибка при инициализации бота: {e}", exc_info=True)
        raise


async def error_handler(update: Update, context):
    """Обработчик ошибок"""
    logger.error(f"Ошибка при обработке update: {context.error}", exc_info=context.error)
    
    if update and update.effective_message:
        await update.effective_message.reply_text(
            "😔 Произошла ошибка при обработке вашего запроса. "
            "Пожалуйста, попробуйте позже или обратитесь к администратору."
        )


def main():
    """Главная функция запуска бота"""
    logger.info("Запуск пенсионного бота...")
    
    # Создание приложения
    application = Application.builder().token(settings.telegram_bot_token).build()
    
    # Инициализация при старте
    application.post_init = initialize_bot
    
    # ========================================================================
    # НОВАЯ СТРУКТУРА ОБРАБОТЧИКОВ
    # ========================================================================
    
    # Регистрация обработчиков команд
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("reset", reset_command))
    application.add_handler(CommandHandler("clear_all", clear_all_command))
    
    # Обработчик выбора сценария (кнопки scenario_1, scenario_2, scenario_3)
    application.add_handler(CallbackQueryHandler(
        handle_scenario_selection, 
        pattern='^scenario_[123]$'
    ))
    
    # Обработчик возврата к началу
    application.add_handler(CallbackQueryHandler(
        handle_back_to_start,
        pattern='^back_to_start$'
    ))
    
    # Обработчики полной очистки данных
    application.add_handler(CallbackQueryHandler(
        handle_confirm_clear_all,
        pattern='^confirm_clear_all$'
    ))
    application.add_handler(CallbackQueryHandler(
        handle_cancel_clear_all,
        pattern='^cancel_clear_all$'
    ))
    
    # Обработчик согласия на обработку данных
    application.add_handler(CallbackQueryHandler(
        handle_privacy_consent,
        pattern='^(privacy_agree|privacy_decline)$'
    ))
    
    # ConversationHandler для дозаполнения профиля (сценарий 3)
    profile_fill_handler = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(start_fill_profile, pattern='^fill_profile_start$')
        ],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, collect_name)],
            AGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, collect_age)],
            REGION_LIVING: [MessageHandler(filters.TEXT & ~filters.COMMAND, collect_region_living)],
            WORK_REGIONS: [MessageHandler(filters.TEXT & ~filters.COMMAND, collect_work_regions)],
            WORK_STARTED_AGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, collect_work_started_age)],
            NON_INSURANCE_PERIODS: [MessageHandler(filters.TEXT & ~filters.COMMAND, collect_non_insurance_periods)],
            DISABILITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, collect_disability)],
        },
        fallbacks=[
            CallbackQueryHandler(cancel_fill_profile, pattern='^cancel_consultation$'),
            CallbackQueryHandler(handle_button_choice, pattern='^fill_')
        ],
        name='profile_fill',
        persistent=False,
        per_message=False,
        per_chat=True,
        per_user=True
    )
    application.add_handler(profile_fill_handler)
    
    # Обработчик PDF документов (выписки СФР)
    application.add_handler(MessageHandler(
        filters.Document.PDF & ~filters.COMMAND,
        handle_sfr_document
    ))
    
    # ГЛАВНЫЙ РОУТЕР - обрабатывает ВСЕ текстовые сообщения
    # Должен быть последним, чтобы не перехватывать команды
    application.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND,
        route_message
    ))
    
    # Обработчик ошибок
    application.add_error_handler(error_handler)
    
    # Запуск бота
    logger.info("🤖 Бот запущен и готов к работе!")
    logger.info(f"LLM Provider: GigaChat ({settings.gigachat_model})")
    logger.info(f"Embeddings: GigaChat ({settings.gigachat_embedding_model})")
    
    # Запуск polling
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}", exc_info=True)
        sys.exit(1)
