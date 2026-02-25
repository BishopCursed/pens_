"""Обработчик загрузки документов (PDF выписки СФР)"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from loguru import logger
from typing import Dict
import os
from datetime import datetime

from .sfr_gigachat_analyzer import SFRGigaChatAnalyzer


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработка загруженного PDF документа (выписка СФР)
    
    Args:
        update: Telegram Update объект
        context: Контекст бота
    """
    user = update.effective_user
    document = update.message.document
    
    logger.info(f"Пользователь {user.id} загрузил документ: {document.file_name}")
    
    # Проверка типа файла
    if document.mime_type != 'application/pdf':
        await update.message.reply_text(
            "⚠️ Пожалуйста, отправьте PDF файл выписки из СФР\n\n"
            "Где получить выписку:\n"
            "🌐 https://www.gosuslugi.ru/10042/1"
        )
        return
    
    # Проверка размера файла (макс 20 МБ)
    if document.file_size > 20 * 1024 * 1024:
        await update.message.reply_text(
            "⚠️ Файл слишком большой (максимум 20 МБ)\n"
            "Попробуйте загрузить файл меньшего размера"
        )
        return
    
    # Уведомление пользователя
    processing_message = await update.message.reply_text(
        "⏳ Получил выписку СФР...\n"
        "📄 Начинаю анализ через нейросеть...\n\n"
        "Это может занять 10-20 секунд ⏱️"
    )
    
    try:
        # Создаем директорию для временных файлов
        temp_dir = 'temp'
        os.makedirs(temp_dir, exist_ok=True)
        
        # Скачиваем файл
        file = await document.get_file()
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        file_path = os.path.join(temp_dir, f"{user.id}_{timestamp}_sfr.pdf")
        await file.download_to_drive(file_path)
        
        logger.info(f"Файл сохранен: {file_path}")
        
        # Получаем GigaChat клиента и репозиторий
        assistant = context.bot_data.get('assistant')
        gigachat = assistant.gigachat if assistant else None
        repo = context.bot_data.get('user_repo')
        
        if not gigachat or not repo:
            await processing_message.edit_text("❌ Ошибка: бот не полностью инициализирован")
            return
        
        # Анализируем через GigaChat
        await processing_message.edit_text(
            "🤖 Анализирую выписку через GigaChat...\n"
            "⏳ Извлекаю данные..."
        )
        
        analyzer = SFRGigaChatAnalyzer(file_path, gigachat)
        analyzed_data = analyzer.analyze()
        
        if not analyzed_data.get('success'):
            await processing_message.edit_text(
                f"❌ Ошибка при анализе выписки:\n{analyzed_data.get('error', 'Неизвестная ошибка')}\n\n"
                "Попробуйте:\n"
                "• Проверить что файл не поврежден\n"
                "• Загрузить файл заново\n"
                "• Связаться с поддержкой"
            )
            return
        
        logger.info(f"Анализ завершен для пользователя {user.id}")
        
        # Сохраняем данные в БД
        await processing_message.edit_text(
            "💾 Сохраняю данные в базу..."
        )
        
        # 1. Сохраняем sfr_analysis в user_data
        sfr_data = analyzer.get_user_data_for_db(analyzed_data)
        repo.save_sfr_analysis(user.id, sfr_data)
        
        # 2. Проверяем и обновляем профиль если нужно
        profile = repo.get_profile(user.id)
        
        if not profile:
            # Профиля нет - создаем из выписки и спросим недостающее
            logger.info(f"Создаем профиль пользователя {user.id} из выписки")
            await _create_profile_from_sfr(update, context, analyzed_data, repo)
        else:
            # Профиль есть - дополняем недостающими данными
            logger.info(f"Обновляем профиль пользователя {user.id} из выписки")
            await _update_profile_from_sfr(update, context, analyzed_data, profile, repo)
        
        # Удаляем временный файл
        try:
            os.remove(file_path)
        except:
            pass
        
        # Отправляем результат пользователю
        await processing_message.delete()
        
        formatted_text = analyzer.format_for_user(analyzed_data)
        
        # Кнопки для дальнейших действий
        keyboard = [
            [InlineKeyboardButton("💡 Получить рекомендации", callback_data='sfr_recommendations')],
            [InlineKeyboardButton("📊 Рассчитать пенсию", callback_data='quick_pension_size')],
            [InlineKeyboardButton("📞 Консультация", callback_data='consultation_book')],
            [InlineKeyboardButton("✅ Понятно, спасибо", callback_data='detail_ok')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            formatted_text,
            parse_mode='Markdown',
            reply_markup=reply_markup
        )
        
        logger.info(f"✅ Выписка успешно обработана для пользователя {user.id}")
        
    except Exception as e:
        logger.error(f"Ошибка при обработке документа: {e}", exc_info=True)
        await processing_message.edit_text(
            "😔 Произошла ошибка при анализе выписки.\n\n"
            "Попробуйте:\n"
            "• Загрузить файл заново\n"
            "• Проверить что файл не поврежден\n"
            "• Связаться с поддержкой"
        )


async def _create_profile_from_sfr(update: Update, context: ContextTypes.DEFAULT_TYPE, 
                                   analyzed_data: Dict, repo):
    """
    Создать профиль пользователя из выписки СФР
    Спросить недостающие данные
    """
    user = update.effective_user
    
    # Извлекаем данные из выписки
    profile_data = {}
    
    personal = analyzed_data.get('personal_info', {})
    
    # Автозаполняем что можем
    if personal.get('full_name'):
        name_parts = personal['full_name'].split()
        if len(name_parts) >= 2:
            profile_data['name'] = name_parts[1]
    
    if personal.get('age'):
        profile_data['age'] = personal['age']
    
    if personal.get('birth_year'):
        profile_data['birth_year'] = personal['birth_year']
    
    # Определяем пол по отчеству
    if personal.get('patronymic'):
        patronymic = personal['patronymic'].lower()
        if 'вич' in patronymic:
            profile_data['gender'] = 'М'
        elif 'вна' in patronymic or 'чна' in patronymic:
            profile_data['gender'] = 'Ж'
    
    # Сохраняем то что есть
    profile_data['telegram_id'] = user.id
    
    # Сохраняем частичный профиль
    repo.save_profile(user.id, profile_data)
    
    # Определяем что еще нужно спросить
    missing_fields = []
    
    if not profile_data.get('name'):
        missing_fields.append('имя')
    if not profile_data.get('gender'):
        missing_fields.append('пол')
    if 'region_living' not in profile_data:
        missing_fields.append('регион проживания')
    if 'work_status' not in profile_data:
        missing_fields.append('рабочий статус')
    if 'marital_status' not in profile_data:
        missing_fields.append('семейный статус')
    
    if missing_fields:
        # Нужно доспросить
        fields_text = ', '.join(missing_fields)
        await update.message.reply_text(
            f"📝 Из выписки получены основные данные!\n\n"
            f"Для полного профиля мне нужно уточнить:\n"
            f"• {fields_text}\n\n"
            f"Используйте команду /start чтобы заполнить профиль полностью"
        )
    else:
        await update.message.reply_text(
            "✅ Ваш профиль полностью создан из выписки!"
        )


async def _update_profile_from_sfr(update: Update, context: ContextTypes.DEFAULT_TYPE,
                                   analyzed_data: Dict, current_profile: Dict, repo):
    """
    Обновить существующий профиль данными из выписки
    """
    user = update.effective_user
    
    personal = analyzed_data.get('personal_info', {})
    
    # Обновляем то чего нет
    updates = {}
    
    if not current_profile.get('birth_year') and personal.get('birth_year'):
        updates['birth_year'] = personal['birth_year']
    
    if not current_profile.get('age') and personal.get('age'):
        updates['age'] = personal['age']
    
    if updates:
        # Обновляем профиль
        full_profile = {**current_profile, **updates}
        repo.save_profile(user.id, full_profile)
        
        logger.info(f"Обновлен профиль пользователя {user.id}: {list(updates.keys())}")
