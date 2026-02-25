"""Интеграция с ботом-анализатором выписок (заглушка)"""
from telegram import Update
from telegram.ext import ContextTypes
from loguru import logger


async def analyze_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /analyze"""
    user = update.effective_user
    logger.info(f"Пользователь {user.id} запросил анализ выписки")
    
    message = """📊 **Анализ выписки из пенсионного счета**

⚠️ Эта функция находится в разработке.

В будущем вы сможете:
✅ Загрузить PDF или фото выписки
✅ Получить детальный анализ вашего пенсионного счета
✅ Узнать прогноз размера будущей пенсии
✅ Получить персональные рекомендации

🔜 **Скоро запустим!**

А пока вы можете задать любые вопросы о пенсиях напрямую мне 😊"""
    
    await update.message.reply_text(message, parse_mode='Markdown')


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик загруженных документов (заглушка)"""
    user = update.effective_user
    logger.info(f"Пользователь {user.id} загрузил документ")
    
    await update.message.reply_text(
        "📄 Спасибо за документ!\n\n"
        "⚠️ Функция анализа выписок пока в разработке.\n\n"
        "Если у вас есть вопросы о пенсии - просто напишите их текстом, "
        "и я постараюсь помочь! 😊"
    )
