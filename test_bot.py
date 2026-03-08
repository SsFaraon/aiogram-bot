# test_bot.py
print("Проверка импортов...")
try:
    from telegram import __version__
    print(f"✅ python-telegram-bot: {__version__}")
except ImportError as e:
    print(f"❌ Ошибка: {e}")

print("\nПроверка BotHandler...")
try:
    from bot import BotHandler
    print("✅ BotHandler загружен")
    bot = BotHandler()
    print(f"✅ Test response: {bot.process_message(123, 'test')}")
except ImportError as e:
    print(f"❌ Ошибка: {e}")

print("\nПроверка запуска...")
try:
    from telegram.ext import Application
    print("✅ Application импортирован")
except ImportError as e:
    print(f"❌ Ошибка: {e}")
    