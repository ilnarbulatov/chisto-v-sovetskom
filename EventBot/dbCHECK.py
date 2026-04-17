import aiosqlite
import asyncio
from config import DB_PATH

async def view_db():
    async with aiosqlite.connect("bot.db") as db:
        cursor = await db.execute("SELECT * FROM teams")
        print("=== Команды ===")
        async for row in cursor:
            print(row)

        cursor = await db.execute("SELECT * FROM participants")
        print("\n=== Участники ===")
        async for row in cursor:
            print(row)

async def check_preset():
    async with aiosqlite.connect(DB_PATH) as db:
        # Проверяем наличие задания 7
        cursor = await db.execute("SELECT * FROM task_presets WHERE id = 7")
        row = await cursor.fetchone()
        if row:
            print("Задание 7 найдено:")
            print(f"ID: {row[0]}, Title: {row[1]}, Description: {row[2][:50]}..., Photo: {row[3]}, SortOrder: {row[4]}")
        else:
            print("Задание с ID=7 не найдено в таблице task_presets!")

        # Выводим все пресеты
        cursor = await db.execute("SELECT id, title FROM task_presets ORDER BY id")
        rows = await cursor.fetchall()
        print("\nВсе пресеты:")
        for r in rows:
            print(f"ID: {r[0]}, Title: {r[1]}")

if __name__ == "__main__":
    asyncio.run(check_preset())

asyncio.run(view_db())