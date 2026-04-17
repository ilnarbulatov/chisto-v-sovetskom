import aiosqlite
from config import DB_PATH

async def init_db():
    """Создаёт все таблицы, если их нет, и добавляет недостающие столбцы."""
    async with aiosqlite.connect(DB_PATH) as db:
        # Пользователи
        await db.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT
            )
        ''')

        # Команды
        await db.execute('''
            CREATE TABLE IF NOT EXISTS teams (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                score INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id),
                UNIQUE(user_id, name)
            )
        ''')

        # Участники команд
        await db.execute('''
            CREATE TABLE IF NOT EXISTS participants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                team_id INTEGER NOT NULL,
                full_name TEXT NOT NULL,
                telegram_username TEXT NOT NULL,
                FOREIGN KEY (team_id) REFERENCES teams(id) ON DELETE CASCADE
            )
        ''')

        # Задания (создаются администратором)
        await db.execute('''
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                description TEXT NOT NULL,
                photo_file_id TEXT,
                scheduled_time TIMESTAMP,
                type TEXT DEFAULT 'main',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Пресеты дополнительных заданий
        await db.execute('''
            CREATE TABLE IF NOT EXISTS task_presets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                photo_file_id TEXT,
                sort_order INTEGER DEFAULT 0
            )
        ''')

        # Ответы команд на задания
        await db.execute('''
            CREATE TABLE IF NOT EXISTS task_responses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL,
                team_id INTEGER NOT NULL,
                status TEXT DEFAULT 'pending',
                photo_before_file_id TEXT,
                photo_after_file_id TEXT,
                responded_at TIMESTAMP,
                submitted_at TIMESTAMP,
                score_awarded INTEGER DEFAULT 0,
                FOREIGN KEY (task_id) REFERENCES tasks(id),
                FOREIGN KEY (team_id) REFERENCES teams(id),
                UNIQUE(task_id, team_id)
            )
        ''')

        # Добавляем столбцы, которых может не быть в старых базах
        try:
            await db.execute("ALTER TABLE tasks ADD COLUMN type TEXT DEFAULT 'main'")
        except:
            pass
        try:
            await db.execute("ALTER TABLE teams ADD COLUMN score INTEGER DEFAULT 0")
        except:
            pass
        try:
            await db.execute("ALTER TABLE task_responses ADD COLUMN score_awarded INTEGER DEFAULT 0")
        except:
            pass

        await db.commit()

async def init_presets():
    presets = [
        (6, "Сдать на переработку", "Сдайте на переработку что-то из: обувь, шины, лекарства, опасные отходы в новый пункт приема вторсырья - \"Точка сбора\" на ул.Родина, 45", None, 5),
        (7, "Вторая жизнь вещам", "Переберите одежду и отнесите в секонд-стор \"Svalka\", в «Приют человека» (https://t.me/priutcheloveka), в БФ «Чуткие сердца», в БФ «БлагоДарим» или обменяйтесь вещами в чате \"Табигать\" (https://t.me/eco_tabiga)", None, 5),
        (8, "Пикник без пластика", "Сходите в парк на прогулку/пикник без одноразового пластика. Сделайте фото.", None, 5),
        (9, "Помощь приюту", "Съездите в приют для собак/кошек или передайте им помощь (корм, лекарства). Сделайте фото.", None, 5),
        (10, "Кофе в свою кружку", "Закажите кофе с собой в свой многоразовый стакан. Сделайте фото.", None, 5),
        (11, "Органика в Вернивгрунт", "Сдайте органику в проект «Вернивгрунт» - https://t.me/vernivgruntTg", None, 5),
        (12, "Желтая сетка", "Сдайте в желтую сетку стеклянные банки/пэт бутылки/алюминиевые банки. Сделайте фото.", None, 5),
        (13, "Батарейки в подъезде", "Поставьте у себя в подъезде коробку для батареек и сдайте их на переработку. Сделайте фото.", None, 5),
        (14, "Субботник во дворе", "Организуйте субботник у себя во дворе. Сделайте фото до/после.", None, 5),
        (15, "Пост ВКонтакте", "Расскажите на своей странице в группе Вконтакте об участии в эко-квесте (в посте обязательно должно быть описание какого-либо задания и фотография с его выполнением с хештегом #ЧистовСоветском)", None, 3),
        (16, "Домашняя сортировка", "Начните у себя дома сортировать мусор. Сделайте фото от каждого члена команды.", None, 3),
        (17, "Многоразовые пакеты", "Сходите в магазин за продуктами с многоразовыми пакетами/авоськами. Сделайте фото.", None, 3),
        (18, "Общее фото команды", "Сделайте общее фото команды во время уборки территорий.", None, 3),
        (19, "Идея для РСО", "Предложите свою идею о том, как привлечь больше людей к раздельному сбору мусора - опубликуйте пост у себя на странице в соц.сетях с этой идеей.", None, 3),
    ]
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT COUNT(*) FROM task_presets")
        count = (await cursor.fetchone())[0]
        if count == 0:
            for pid, title, desc, photo, points in presets:
                await db.execute(
                    "INSERT INTO task_presets (id, title, description, photo_file_id, sort_order) VALUES (?, ?, ?, ?, ?)",
                    (pid, title, desc, photo, points)
                )
            await db.commit()

async def get_extra_tasks():
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT id, title, description, photo_file_id FROM task_presets ORDER BY id"
        )
        presets = await cursor.fetchall()
        cursor = await db.execute(
            "SELECT id, description, description, photo_file_id FROM tasks WHERE type = 'extra' ORDER BY id"
        )
        extra_tasks = await cursor.fetchall()
    tasks = []
    for row in presets:
        tasks.append({"id": row[0], "title": row[1], "description": row[2], "photo_file_id": row[3]})
    for row in extra_tasks:
        tasks.append({"id": row[0], "title": f"Задание #{row[0]}", "description": row[2], "photo_file_id": row[3]})
    return tasks

# ------------------- Команды и участники -------------------
async def get_user_team(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT id, name, score FROM teams WHERE user_id = ?", (user_id,)
        )
        return await cursor.fetchone()

async def get_team_participants(team_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT full_name, telegram_username FROM participants WHERE team_id = ?",
            (team_id,)
        )
        return await cursor.fetchall()

async def create_team(user_id: int, name: str, participants: list):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,)
        )
        cursor = await db.execute(
            "INSERT INTO teams (user_id, name) VALUES (?, ?)",
            (user_id, name)
        )
        team_id = cursor.lastrowid
        for p in participants:
            await db.execute(
                "INSERT INTO participants (team_id, full_name, telegram_username) VALUES (?, ?, ?)",
                (team_id, p["full_name"], p["username"])
            )
        await db.commit()
        return team_id

async def delete_team(team_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM teams WHERE id = ?", (team_id,))
        await db.commit()

async def update_team(team_id: int, name: str, participants: list):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE teams SET name = ? WHERE id = ?", (name, team_id))
        await db.execute("DELETE FROM participants WHERE team_id = ?", (team_id,))
        for p in participants:
            await db.execute(
                "INSERT INTO participants (team_id, full_name, telegram_username) VALUES (?, ?, ?)",
                (team_id, p["full_name"], p["username"])
            )
        await db.commit()

async def get_total_participants():
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT COUNT(*) FROM participants")
        return (await cursor.fetchone())[0]

# ------------------- Задания -------------------
async def create_task(description: str, photo_file_id: str = None, scheduled_time: str = None, task_type: str = 'main'):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "INSERT INTO tasks (description, photo_file_id, scheduled_time, type) VALUES (?, ?, ?, ?)",
            (description, photo_file_id, scheduled_time, task_type)
        )
        await db.commit()
        return cursor.lastrowid

async def get_task(task_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT description, photo_file_id FROM tasks WHERE id = ?", (task_id,)
        )
        row = await cursor.fetchone()
        if row:
            return {"description": row[0], "photo_file_id": row[1]}
        return None

async def get_task_full(task_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT id, description, photo_file_id, type FROM tasks WHERE id = ?", (task_id,)
        )
        row = await cursor.fetchone()
        if row:
            return {"id": row[0], "description": row[1], "photo_file_id": row[2], "type": row[3]}
        return None

async def get_tasks_by_type(task_type: str):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT id, description, photo_file_id FROM tasks WHERE type = ? ORDER BY id",
            (task_type,)
        )
        rows = await cursor.fetchall()
        return [{"id": r[0], "description": r[1], "photo_file_id": r[2]} for r in rows]

async def get_all_teams():
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT id, user_id FROM teams")
        return await cursor.fetchall()

async def create_task_response(task_id: int, team_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO task_responses (task_id, team_id) VALUES (?, ?)",
            (task_id, team_id)
        )
        await db.commit()

async def update_task_response(team_id: int, task_id: int, status: str = None,
                               photo_before: str = None, photo_after: str = None):
    async with aiosqlite.connect(DB_PATH) as db:
        if status:
            await db.execute(
                "UPDATE task_responses SET status = ?, responded_at = CURRENT_TIMESTAMP WHERE team_id = ? AND task_id = ?",
                (status, team_id, task_id)
            )
        if photo_before:
            await db.execute(
                "UPDATE task_responses SET photo_before_file_id = ? WHERE team_id = ? AND task_id = ?",
                (photo_before, team_id, task_id)
            )
        if photo_after:
            await db.execute(
                "UPDATE task_responses SET photo_after_file_id = ?, submitted_at = CURRENT_TIMESTAMP WHERE team_id = ? AND task_id = ?",
                (photo_after, team_id, task_id)
            )
        await db.commit()

async def get_pending_submissions_by_type(task_type: str):
    async with aiosqlite.connect(DB_PATH) as db:
        if task_type == "main":
            cursor = await db.execute('''
                SELECT tr.id, tr.team_id, t.name, tr.task_id,
                       CASE
                           WHEN tr.task_id BETWEEN 1001 AND 1005 THEN 'Участок ' || (tr.task_id - 1000)
                           ELSE 'Задание #' || tr.task_id
                       END AS task_desc,
                       tr.photo_before_file_id, tr.photo_after_file_id, tr.submitted_at
                FROM task_responses tr
                JOIN teams t ON tr.team_id = t.id
                WHERE tr.status = 'submitted'
                  AND (tr.task_id BETWEEN 1001 AND 1005 OR
                       tr.task_id IN (SELECT id FROM tasks WHERE type = 'main'))
                ORDER BY tr.submitted_at DESC
            ''')
        else:
            cursor = await db.execute('''
                SELECT tr.id, tr.team_id, t.name, tr.task_id,
                       CASE
                           WHEN tr.task_id IN (SELECT id FROM task_presets) THEN (SELECT title FROM task_presets WHERE id = tr.task_id)
                           ELSE 'Задание #' || tr.task_id
                       END AS task_desc,
                       tr.photo_before_file_id, tr.photo_after_file_id, tr.submitted_at
                FROM task_responses tr
                JOIN teams t ON tr.team_id = t.id
                WHERE tr.status = 'submitted'
                  AND (tr.task_id IN (SELECT id FROM task_presets) OR
                       tr.task_id IN (SELECT id FROM tasks WHERE type = 'extra'))
                ORDER BY tr.submitted_at DESC
            ''')
        rows = await cursor.fetchall()
        return [{"response_id": r[0], "team_id": r[1], "team_name": r[2],
                 "task_id": r[3], "task_desc": r[4],
                 "photo_before": r[5], "photo_after": r[6],
                 "submitted_at": r[7]} for r in rows]

async def get_submission_by_id(response_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute('''
            SELECT tr.id, tr.team_id, t.name, tr.task_id,
                   tr.photo_before_file_id, tr.photo_after_file_id
            FROM task_responses tr
            JOIN teams t ON tr.team_id = t.id
            WHERE tr.id = ?
        ''', (response_id,))
        row = await cursor.fetchone()
        if not row:
            return None

        task_id = row[3]
        task_desc = ""
        task_type = "extra"  # по умолчанию
        if 1001 <= task_id <= 1005:
            plot_num = task_id - 1000
            task_desc = f"Участок {plot_num}"
            task_type = "main"
        elif 6 <= task_id <= 19:
            cursor = await db.execute("SELECT title FROM task_presets WHERE id = ?", (task_id,))
            preset = await cursor.fetchone()
            task_desc = preset[0] if preset else f"Задание #{task_id}"
            task_type = "extra"
        else:
            # Проверяем, есть ли задание в таблице tasks и его тип
            cursor = await db.execute("SELECT description, type FROM tasks WHERE id = ?", (task_id,))
            task = await cursor.fetchone()
            if task:
                task_desc = task[0][:50]
                task_type = task[1] if task[1] in ('main', 'extra') else 'extra'
            else:
                task_desc = f"Задание #{task_id}"
                task_type = "extra"

        return {
            "response_id": row[0],
            "team_id": row[1],
            "team_name": row[2],
            "task_id": task_id,
            "task_desc": task_desc,
            "photo_before": row[4],
            "photo_after": row[5],
            "task_type": task_type
        }

async def approve_submission(response_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE task_responses SET status = 'approved' WHERE id = ?", (response_id,))
        await db.commit()

async def reject_submission(response_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE task_responses SET status = 'rejected' WHERE id = ?", (response_id,))
        await db.commit()

async def get_all_tasks():
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute('''
            SELECT id, description, photo_file_id, scheduled_time, created_at, type
            FROM tasks ORDER BY created_at DESC
        ''')
        rows = await cursor.fetchall()
        return [{"id": r[0], "description": r[1], "photo_file_id": r[2],
                 "scheduled_time": r[3], "created_at": r[4], "type": r[5]} for r in rows]

async def clear_all_tasks():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM task_responses")
        await db.execute("DELETE FROM tasks")
        await db.commit()

async def get_team_task_responses(team_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute('''
            SELECT tr.task_id, tr.status,
                   CASE
                       WHEN tr.task_id BETWEEN 1001 AND 1005 THEN 'Участок ' || (tr.task_id - 1000)
                       WHEN tr.task_id IN (SELECT id FROM task_presets) THEN (SELECT title FROM task_presets WHERE id = tr.task_id)
                       ELSE 'Задание #' || tr.task_id
                   END AS task_title
            FROM task_responses tr
            WHERE tr.team_id = ? AND tr.status != 'pending'
            ORDER BY tr.responded_at DESC, tr.submitted_at DESC
        ''', (team_id,))
        rows = await cursor.fetchall()
        statuses = {
            'accepted': '✅ Принято (ожидает фото)',
            'submitted': '⏳ На проверке',
            'approved': '🎉 Одобрено!',
            'rejected': '❌ Отклонено'
        }
        return [{"task_id": r[0], "status": r[1], "status_text": statuses.get(r[1], r[1]), "task_title": r[2]} for r in rows]

# ------------------- Счёт -------------------
async def add_team_score(team_id: int, task_id: int):
    """Начисляет баллы команде за одобренное задание, если они ещё не были начислены."""
    points = 0
    if 1001 <= task_id <= 1005:
        points = 10
    elif 6 <= task_id <= 19:
        async with aiosqlite.connect(DB_PATH) as db:
            cursor = await db.execute("SELECT sort_order FROM task_presets WHERE id = ?", (task_id,))
            row = await cursor.fetchone()
            points = row[0] if row else 5
            print(f"[DEBUG] task_presets points for {task_id}: {points}")
    else:
        points = 5

    if points == 0:
        print(f"[WARN] add_team_score: zero points for task_id {task_id}")
        return 0

    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT score_awarded FROM task_responses WHERE team_id = ? AND task_id = ?",
            (team_id, task_id)
        )
        row = await cursor.fetchone()
        if not row:
            print(f"[DEBUG] No task_response record for team {team_id}, task {task_id}")
            return 0
        if row[0] == 0:
            await db.execute(
                "UPDATE task_responses SET score_awarded = 1 WHERE team_id = ? AND task_id = ?",
                (team_id, task_id)
            )
            await db.execute(
                "UPDATE teams SET score = score + ? WHERE id = ?",
                (points, team_id)
            )
            await db.commit()
            print(f"[INFO] Added {points} points to team {team_id} for task {task_id}")
            return points
        else:
            print(f"[INFO] Points already awarded for team {team_id}, task {task_id}")
    return 0

async def get_team_score(team_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT score FROM teams WHERE id = ?", (team_id,))
        row = await cursor.fetchone()
        return row[0] if row else 0

async def get_all_teams_with_score():
    """Возвращает список всех команд с названием и очками, отсортированный по убыванию очков."""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT id, name, score FROM teams ORDER BY score DESC, name"
        )
        rows = await cursor.fetchall()
        return [{"id": r[0], "name": r[1], "score": r[2]} for r in rows]