"""Обработчик анализа пенсионных выписок"""
import os
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from pathlib import Path
import tempfile

from analyzer import (
    extract_text_from_pdf,
    parse_pension_document,
    analyze_pension_data,
    generate_full_report
)

logger = logging.getLogger(__name__)


# Состояния для ConversationHandler
WAITING_FOR_DOCUMENT = 1


async def analyzer_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начало режима анализа выписки"""
    query = update.callback_query
    if query:
        await query.answer()
        user = query.from_user
        message = query.message
    else:
        user = update.effective_user
        message = update.message
    
    logger.info(f"Пользователь {user.id} ({user.username}) начал анализ выписки")
    
    # Устанавливаем режим
    context.user_data['mode'] = 'analyzer'
    context.user_data['analysis_step'] = 'waiting_document'
    
    welcome_text = """Анализ выписки СФР

Загрузите PDF или фото документа."""
    
    keyboard = [[InlineKeyboardButton("◀️ Вернуться в меню", callback_data='back_to_menu')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if query:
        await query.edit_message_text(welcome_text, parse_mode='Markdown', reply_markup=reply_markup)
    else:
        await message.reply_text(welcome_text, parse_mode='Markdown', reply_markup=reply_markup)
    
    return WAITING_FOR_DOCUMENT


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка загруженного документа"""
    user = update.effective_user
    
    # Проверяем режим
    if context.user_data.get('mode') != 'analyzer':
        return
    
    logger.info(f"Пользователь {user.id} загрузил документ")
    
    # Отправляем сообщение о начале обработки
    await update.message.reply_text("Анализирую документ...")
    
    try:
        # Определяем тип файла
        if update.message.document:
            file = await update.message.document.get_file()
            file_name = update.message.document.file_name
            file_extension = Path(file_name).suffix.lower()
        elif update.message.photo:
            file = await update.message.photo[-1].get_file()
            file_extension = '.jpg'
            file_name = f"photo_{user.id}.jpg"
        else:
            await update.message.reply_text("❌ Пожалуйста, отправьте PDF документ или фото выписки.")
            return WAITING_FOR_DOCUMENT
        
        # Создаем временный файл
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_extension) as temp_file:
            temp_path = temp_file.name
            await file.download_to_drive(temp_path)
        
        logger.info(f"Файл сохранен: {temp_path}")
        
        # Извлекаем текст
        await update.message.reply_text("📄 Извлекаю текст из документа...")
        
        if file_extension == '.pdf':
            extraction_result = extract_text_from_pdf(temp_path)
            if not extraction_result['success']:
                await update.message.reply_text(
                    f"❌ Ошибка при извлечении текста из PDF:\n{extraction_result['error']}\n\n"
                    "Попробуйте загрузить документ в другом формате."
                )
                os.unlink(temp_path)
                return WAITING_FOR_DOCUMENT
            
            text = extraction_result['text']
        else:
            # Для изображений используем OCR (пока заглушка)
            await update.message.reply_text(
                "⚠️ Обработка изображений пока в разработке.\n"
                "Пожалуйста, загрузите PDF файл выписки."
            )
            os.unlink(temp_path)
            return WAITING_FOR_DOCUMENT
        
        logger.info(f"Текст извлечен, длина: {len(text)} символов")
        
        # Парсинг через LLM
        await update.message.reply_text("🤖 Анализирую данные с помощью AI...")
        
        parsed_data = parse_pension_document(text)
        
        if not parsed_data or 'error' in parsed_data:
            error_msg = parsed_data.get('error', 'Неизвестная ошибка') if parsed_data else 'Не удалось распарсить документ'
            await update.message.reply_text(
                f"❌ Ошибка при анализе документа:\n{error_msg}\n\n"
                "Попробуйте загрузить более четкий снимок или другой документ."
            )
            os.unlink(temp_path)
            return WAITING_FOR_DOCUMENT
        
        logger.info(f"Данные распарсены: {list(parsed_data.keys())}")
        
        # Анализ пенсионных данных
        await update.message.reply_text("📊 Провожу детальный анализ...")
        
        analysis = analyze_pension_data(parsed_data)
        
        # Генерация отчета
        await update.message.reply_text("📝 Формирую отчет...")
        
        report = generate_full_report(parsed_data, analysis)
        
        # Отправляем результат (разбиваем на части если большой)
        if len(report) > 4000:
            # Разбиваем на части
            parts = [report[i:i+4000] for i in range(0, len(report), 4000)]
            for i, part in enumerate(parts):
                await update.message.reply_text(
                    f"📊 **Результаты анализа** (часть {i+1}/{len(parts)})\n\n{part}",
                    parse_mode='Markdown'
                )
        else:
            await update.message.reply_text(
                f"📊 **Результаты анализа**\n\n{report}",
                parse_mode='Markdown'
            )
        
        # Предлагаем перейти в чат-режим
        keyboard = [
            [InlineKeyboardButton("💬 Задать вопросы о результате", callback_data='switch_to_chat')],
            [InlineKeyboardButton("📊 Анализировать еще одну выписку", callback_data='mode_analyzer')],
            [InlineKeyboardButton("◀️ Главное меню", callback_data='back_to_menu')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "✅ **Анализ завершен!**\n\n"
            "У вас есть вопросы по результатам?\n"
            "Я могу объяснить любую часть анализа или дать дополнительные рекомендации.",
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
        
        # Сохраняем результат в контекст для дальнейшего чата
        context.user_data['last_analysis'] = {
            'parsed_data': parsed_data,
            'analysis': analysis,
            'report': report
        }
        
        # Удаляем временный файл
        os.unlink(temp_path)
        logger.info(f"Анализ завершен для пользователя {user.id}")
        
        # Сбрасываем режим, чтобы можно было задавать вопросы
        context.user_data['analysis_step'] = 'completed'
        
    except Exception as e:
        logger.error(f"Ошибка при анализе документа: {e}", exc_info=True)
        await update.message.reply_text(
            f"😔 Произошла ошибка при анализе документа:\n{str(e)}\n\n"
            "Попробуйте еще раз или обратитесь в поддержку."
        )
        if os.path.exists(temp_path):
            os.unlink(temp_path)
        return WAITING_FOR_DOCUMENT
    
    return WAITING_FOR_DOCUMENT


async def switch_to_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Переключение в режим чата после анализа"""
    query = update.callback_query
    await query.answer()
    
    # Переключаем режим
    context.user_data['mode'] = 'chat'
    
    last_analysis = context.user_data.get('last_analysis')
    
    if last_analysis:
        await query.edit_message_text(
            "💬 **Режим чата активирован!**\n\n"
            "Теперь вы можете задавать вопросы по результатам анализа.\n"
            "Например:\n"
            "• Что означает мой ИПК?\n"
            "• Как увеличить будущую пенсию?\n"
            "• Какие льготы мне положены?\n\n"
            "Задайте ваш вопрос 👇",
            parse_mode='Markdown'
        )
    else:
        await query.edit_message_text(
            "💬 **Режим чата активирован!**\n\n"
            "Задавайте любые вопросы о пенсиях!",
            parse_mode='Markdown'
        )


async def cancel_analyzer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена анализа"""
    context.user_data['mode'] = None
    context.user_data['analysis_step'] = None
    
    await update.message.reply_text(
        "❌ Анализ отменен.\n\n"
        "Используйте /start чтобы вернуться в главное меню."
    )
