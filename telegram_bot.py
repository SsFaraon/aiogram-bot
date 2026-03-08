# telegram_bot.py
import asyncio
import logging
import sys
import os
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# Добавляем текущую директорию в путь для импорта
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Теперь импортируем BotHandler
try:
    from bot import BotHandler
    print("✅ BotHandler успешно импортирован")
except ImportError as e:
    print(f"❌ Ошибка импорта BotHandler: {e}")
    print("Убедитесь, что файл bot.py находится в той же папке")
    sys.exit(1)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

logger = logging.getLogger(__name__)

# Создаем экземпляр бота
bot_handler = BotHandler()
logger.info("BotHandler инициализирован")

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка команды /start"""
    try:
        user = update.effective_user
        logger.info(f"Команда /start от {user.id} (@{user.username})")
        
        response = bot_handler.process_message(user.id, "/start")
        
        if response.get("keyboard"):
            reply_markup = ReplyKeyboardMarkup(
                response["keyboard"],
                resize_keyboard=True,
                one_time_keyboard=False
            )
            await update.message.reply_text(
                response["text"],
                reply_markup=reply_markup,
                parse_mode="Markdown"
            )
        else:
            await update.message.reply_text(
                response["text"],
                parse_mode="Markdown"
            )
            
    except Exception as e:
        logger.error(f"Ошибка в start_command: {e}")
        await update.message.reply_text("❌ Произошла ошибка. Попробуйте еще раз.")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка текстовых сообщений"""
    try:
        user = update.effective_user
        text = update.message.text
        
        logger.info(f"Сообщение от {user.id}: {text}")
        
        response = bot_handler.process_message(user.id, text)
        
        if response.get("keyboard"):
            reply_markup = ReplyKeyboardMarkup(
                response["keyboard"],
                resize_keyboard=True,
                one_time_keyboard=False
            )
            await update.message.reply_text(
                response["text"],
                reply_markup=reply_markup,
                parse_mode="Markdown"
            )
        else:
            await update.message.reply_text(
                response["text"],
                parse_mode="Markdown"
            )
            
    except Exception as e:
        logger.error(f"Ошибка в handle_message: {e}")
        await update.message.reply_text("❌ Произошла ошибка. Попробуйте еще раз.")

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик ошибок"""
    logger.error(f"Ошибка при обработке обновления {update}: {context.error}")

def main():
    """Запуск бота"""
    # ВАЖНО: ЗАМЕНИТЕ ТОКЕН НА НОВЫЙ!
    TOKEN = "8500914780:AAFCcrDR0vhKEUKBaT6WSlXJ8AdNeUSemiY" 
    
    logger.info("Создаю Application...")
    
    try:
        # Создаем приложение
        application = Application.builder().token(TOKEN).build()
        
        # Регистрация обработчиков
        application.add_handler(CommandHandler("start", start_command))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
        application.add_error_handler(error_handler)
        
        logger.info("Бот запускается...")
        
        # Запуск бота
        application.run_polling(
            allowed_updates=Update.ALL_TYPES,
            drop_pending_updates=True,
            timeout=30
        )
        
    except Exception as e:
        logger.error(f"Критическая ошибка запуска бота: {e}")
        logger.error("Проверьте:")
        logger.error("1. Токен бота (возможно, он скомпрометирован)")
        logger.error("2. Интернет соединение")
        logger.error("3. Установлена ли библиотека python-telegram-bot")
        logger.error("4. Файл bot.py находится в той же папке")

if __name__ == "__main__":
    main()