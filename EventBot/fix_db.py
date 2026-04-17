import asyncio
import aiosqlite
from config import DB_PATH

async def fix_database():
    async with aiosqlite.connect(DB_PATH) as db:
        # Добавляем столбец score в teams, если его нет
        try:
            await db.execute("ALTER TABLE teams ADD COLUMN score INTEGER DEFAULT 0")
            print("✅ Столбец 'score' добавлен в таблицу 'teams'")
        except Exception as e:
            print(f"⚠️ Столбец 'score' уже существует или ошибка: {e}")

        # Добавляем столбец score_awarded в task_responses, если его нет
        try:
            await db.execute("ALTER TABLE task_responses ADD COLUMN score_awarded INTEGER DEFAULT 0")
            print("✅ Столбец 'score_awarded' добавлен в таблицу 'task_responses'")
        except Exception as e:
            print(f"⚠️ Столбец 'score_awarded' уже существует или ошибка: {e}")

        # Обновляем баллы в task_presets (если они неверны)
        await db.execute("UPDATE task_presets SET sort_order = 5 WHERE id IN (6,7,8,9,10,11,12,13,14)")
        await db.execute("UPDATE task_presets SET sort_order = 3 WHERE id IN (15,16,17,18,19)")
        print("✅ Баллы в task_presets обновлены (5 для 6-14, 3 для 15-19)")

        await db.commit()
        print("🎉 База данных успешно обновлена!")

if __name__ == "__main__":
    asyncio.run(fix_database())