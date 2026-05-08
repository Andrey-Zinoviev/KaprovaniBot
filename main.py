import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.types import (
    BotCommand,
    BotCommandScopeAllChatAdministrators,
    BotCommandScopeAllGroupChats,
    BotCommandScopeChat,
    BotCommandScopeAllPrivateChats,
    BotCommandScopeDefault,
)
from config import BOT_TOKEN, MAIN_CHANNEL_ID, ADMIN_IDS
from database import db
from handlers import common, groups, admin, registration

async def setup_bot_commands(bot: Bot):
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Запустить бота"),
            BotCommand(command="help", description="Помощь"),
        ],
        scope=BotCommandScopeDefault(),
    )
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Запустить бота"),
            BotCommand(command="help", description="Помощь"),
        ],
        scope=BotCommandScopeAllPrivateChats(),
    )
    await bot.set_my_commands(
        [
            BotCommand(command="help", description="Помощь"),
        ],
        scope=BotCommandScopeAllGroupChats(),
    )
    await bot.set_my_commands(
        [
            BotCommand(command="setmain", description="Сделать чат главным"),
            BotCommand(command="help", description="Помощь"),
        ],
        scope=BotCommandScopeAllChatAdministrators(),
    )

    for admin_id in ADMIN_IDS:
        await bot.set_my_commands(
            [
                BotCommand(command="start", description="Запустить бота"),
                BotCommand(command="menu", description="Админ-меню турниров"),
                BotCommand(command="help", description="Помощь"),
            ],
            scope=BotCommandScopeChat(chat_id=admin_id),
        )

async def setup_main_channel(bot: Bot):
    if not MAIN_CHANNEL_ID:
        return

    try:
        chat = await bot.get_chat(MAIN_CHANNEL_ID)
        db.save_group(chat.id, chat.title or chat.full_name or str(chat.id), chat.type)
        db.set_main_channel(chat.id)
        logging.info("Main channel bound: %s (%s)", chat.title or chat.full_name, chat.id)
    except Exception as exc:
        logging.warning("Could not bind MAIN_CHANNEL_ID=%s: %s", MAIN_CHANNEL_ID, exc)

async def main():
    logging.basicConfig(level=logging.INFO)
    
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    await setup_bot_commands(bot)
    await setup_main_channel(bot)

    dp.include_router(common.router)
    dp.include_router(groups.router)
    dp.include_router(admin.router)
    dp.include_router(registration.router)

    print("Бот запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
