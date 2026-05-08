import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")

# Превращаем строку из .env в список чисел
admin_str = os.getenv("ADMIN_IDS", "")
ADMIN_IDS = [int(i.strip()) for i in admin_str.split(",") if i.strip()]

main_channel = os.getenv("MAIN_CHANNEL_ID", "").strip()
MAIN_CHANNEL_ID = int(main_channel) if main_channel.lstrip("-").isdigit() else None

# Константы для путей (если пригодятся)
DB_NAME = "database.db"
