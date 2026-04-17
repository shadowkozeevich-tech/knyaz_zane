import asyncio
import logging
import sys
import aiosqlite
import google.generativeai as genai
from aiogram import Bot, Dispatcher, types, F
from aiogram.client.session.aiohttp import AiohttpSession

# === ТВОИ КЛЮЧИ ===
TG_TOKEN = '8728851124:AAFSk3rgNw3KIIdjgSJ2RjfCb61dChEVVew'
GEMINI_KEY = 'AQ.Ab8RN6L_RC-GK6ydgtXhXx4aLxwSDik_jV_1SaMAYefLx92exg'
BOT_NAME = '@Knyaz_Zane_bot'
# ==================

# МАГИЯ ДЛЯ WINDOWS (решает проблему семафора и таймаутов)
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

logging.basicConfig(level=logging.INFO)
genai.configure(api_key=GEMINI_KEY)
model = genai.GenerativeModel(
    model_name="gemini-1.5-flash",
    system_instruction="Ты — князь Зейн, правитель Руси. Используй 'ибо', 'ведаю'."
)

async def main():
    # Создаем чистую сессию без лишних наворотов
    session = AiohttpSession()
    bot = Bot(token=TG_TOKEN, session=session)
    dp = Dispatcher()

    # База данных
    async with aiosqlite.connect("chat_memory.db") as db:
        await db.execute("CREATE TABLE IF NOT EXISTS msg (chat_id INTEGER, role TEXT, content TEXT)")
        await db.commit()

    @dp.message()
    async def hndl(m: types.Message):
        if m.chat.type == "private" or (m.text and BOT_NAME in m.text):
            try:
                # Простейший запрос для теста
                chat = model.start_chat()
                res = chat.send_message(m.text or "Привет")
                await m.answer(res.text)
            except Exception as e:
                logging.error(f"Ошибка ИИ: {e}")
                await m.answer("Ох, беда с мозгами у князя...")

    print(f"Князь {BOT_NAME} пробует зайти в чат...")
    try:
        await dp.start_polling(bot)
    finally:
        await session.close()

if __name__ == "__main__":
    asyncio.run(main())