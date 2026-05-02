from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
import handler1
import handler2
import asyncio
import logging
import db

API_TOKEN = '8650355044:AAH2ClVxmxi3JRfdjY45I3YWt0xmFID_Fg4'

bot = Bot(token=API_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

async def main():
    await db.init_db()
    logging.basicConfig(level=logging.INFO)

    dp.include_router(handler1.router)
    dp.include_router(handler2.router)

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Бот выключен")
