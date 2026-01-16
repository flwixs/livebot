import asyncio
import aiosqlite

from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage

# ─── настройки ───
TOKEN = "7846145097:AAF2IyL7V_F7vOB5PosUYOx_vZgupu2742k"
ADMIN_ID = 5052246675
DB_NAME = "database.db"

# ─── бот ───
bot = Bot(token=TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# ─── состояния ───
class NoteState(StatesGroup):
    waiting_for_text = State()

class BroadcastState(StatesGroup):
    waiting_for_text = State()

class CalcState(StatesGroup):
    waiting_for_expression = State()

class DeleteNoteState(StatesGroup):
    waiting_for_number = State()

# ─── клавиатуры ───
def main_keyboard(is_admin=False):
    kb = [
        [KeyboardButton(text="📋 Профиль"), KeyboardButton(text="📝 Заметка")],
        [KeyboardButton(text="🧮 Калькулятор")],
        [KeyboardButton(text="ℹ️ Помощь")]
    ]
    if is_admin:
        kb.append([KeyboardButton(text="🛠 Админ-панель")])
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

def admin_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📊 Статистика"), KeyboardButton(text="📢 Рассылка")],
            [KeyboardButton(text="⬅️ Назад")]
        ],
        resize_keyboard=True
    )

# ─── БД инициализация ───
async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE,
            name TEXT
        )
        """)
        await db.execute("""
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            text TEXT
        )
        """)
        await db.commit()

# ─── /start ───
@dp.message(Command("start"))
async def start(message: types.Message):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (user_id, name) VALUES (?, ?)",
            (message.from_user.id, message.from_user.first_name)
        )
        await db.commit()

    await message.answer(
        "👋 Добро пожаловать!",
        reply_markup=main_keyboard(message.from_user.id == ADMIN_ID)
    )

# ─── помощь ───
@dp.message(Command("help"))
@dp.message(lambda m: m.text == "ℹ️ Помощь")
async def help_cmd(message: types.Message):
    await message.answer(
        "/start — старт\n"
        "/help — помощь\n"
        "/shownotes — мои заметки\n"
        "/delnote — удалить заметку\n\n"
        "🧮 Есть калькулятор\n"
        "📝 Можно сохранять заметки"
    )

# ─── профиль ───
@dp.message(lambda m: m.text == "📋 Профиль")
async def profile(message: types.Message):
    await message.answer(
        f"🆔 ID: {message.from_user.id}\n"
        f"👤 Имя: {message.from_user.first_name}"
    )

# ─── заметки ───
@dp.message(lambda m: m.text == "📝 Заметка")
async def note_start(message: types.Message, state: FSMContext):
    await message.answer("✏ Напиши текст заметки:")
    await state.set_state(NoteState.waiting_for_text)

@dp.message(NoteState.waiting_for_text)
async def note_save(message: types.Message, state: FSMContext):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT INTO notes (user_id, text) VALUES (?, ?)",
            (message.from_user.id, message.text)
        )
        await db.commit()

    await message.answer("✅ Заметка сохранена")
    await state.clear()

@dp.message(Command("shownotes"))
async def show_notes(message: types.Message):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT text FROM notes WHERE user_id = ?",
            (message.from_user.id,)
        )
        rows = await cursor.fetchall()

    if not rows:
        await message.answer("📭 У тебя нет заметок")
        return

    text = "📝 Твои заметки:\n\n"
    for i, (note,) in enumerate(rows, 1):
        text += f"{i}. {note}\n"

    await message.answer(text)

@dp.message(Command("delnote"))
async def delete_note_start(message: types.Message, state: FSMContext):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT id, text FROM notes WHERE user_id = ?",
            (message.from_user.id,)
        )
        notes = await cursor.fetchall()

    if not notes:
        await message.answer("❌ У тебя нет заметок")
        return

    text = "🗑 Введи номер заметки для удаления:\n\n"
    for i, (_, note) in enumerate(notes, 1):
        text += f"{i}. {note}\n"

    await message.answer(text)
    await state.set_state(DeleteNoteState.waiting_for_number)

@dp.message(DeleteNoteState.waiting_for_number)
async def delete_note_confirm(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Введи номер цифрой")
        return

    index = int(message.text) - 1

    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT id FROM notes WHERE user_id = ?",
            (message.from_user.id,)
        )
        notes = await cursor.fetchall()

        if index < 0 or index >= len(notes):
            await message.answer("❌ Неверный номер")
            return

        note_id = notes[index][0]
        await db.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        await db.commit()

    await message.answer("✅ Заметка удалена")
    await state.clear()

# ─── калькулятор ───
@dp.message(lambda m: m.text == "🧮 Калькулятор")
async def calc_start(message: types.Message, state: FSMContext):
    await message.answer("🧮 Введи выражение (пример: 2+2*5):")
    await state.set_state(CalcState.waiting_for_expression)

@dp.message(CalcState.waiting_for_expression)
async def calc_compute(message: types.Message, state: FSMContext):
    try:
        result = eval(message.text, {"__builtins__": {}})
        await message.answer(f"✅ Результат: {result}")
    except:
        await message.answer("❌ Ошибка в выражении")

    await state.clear()

# ─── админка ───
@dp.message(lambda m: m.text == "🛠 Админ-панель")
async def admin_panel(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("🛠 Админ-панель", reply_markup=admin_keyboard())

@dp.message(lambda m: m.text == "📊 Статистика")
async def admin_stats(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return

    async with aiosqlite.connect(DB_NAME) as db:
        users = (await (await db.execute("SELECT COUNT(*) FROM users")).fetchone())[0]
        notes = (await (await db.execute("SELECT COUNT(*) FROM notes")).fetchone())[0]

    await message.answer(
        f"📊 Статистика:\n"
        f"👥 Пользователей: {users}\n"
        f"📝 Заметок: {notes}"
    )

@dp.message(lambda m: m.text == "📢 Рассылка")
async def broadcast_start(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return

    await message.answer("✉️ Введи текст рассылки:")
    await state.set_state(BroadcastState.waiting_for_text)

@dp.message(BroadcastState.waiting_for_text)
async def broadcast_send(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return

    async with aiosqlite.connect(DB_NAME) as db:
        users = await (await db.execute("SELECT user_id FROM users")).fetchall()

    sent = 0
    for (uid,) in users:
        try:
            await bot.send_message(uid, message.text)
            sent += 1
        except:
            pass

    await message.answer(f"✅ Рассылка отправлена: {sent}")
    await state.clear()

@dp.message(lambda m: m.text == "⬅️ Назад")
async def back(message: types.Message):
    await start(message)

# ─── запуск ───
async def main():
    await init_db()
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Бот остановлен вручную")