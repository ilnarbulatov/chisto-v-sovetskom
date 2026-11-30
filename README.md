# EventBot

Telegram-бот для проведения интерактивных квестов и мероприятий: регистрация команд, выдача заданий с медиаматериалами, загрузка фотоотчетов и модерация через встроенную админ-панель.

##  Структура проекта

```text
event_bot/
├── assets/               # Изображения для заданий и интерфейса (0.jpg - 5.jpg)
├── scripts/              # Вспомогательные утилиты для работы с БД
│   ├── dbCHECK.py        # Просмотр таблиц и записей базы данных
│   └── fix_db.py         # Исправление и миграция структуры БД
├── source/               # Основной исходный код бота
│   ├── __init__.py
│   ├── admin.py          # Панель администратора, модерация заявок, рассылки
│   ├── config.py         # Конфигурация, загрузка переменных окружения и пути
│   ├── database.py       # Асинхронная работа с SQLite (aiosqlite)
│   ├── handlers.py       # Обработчики команд, кнопок и сценариев пользователей
│   ├── keyboards.py      # Inline- и Reply-клавиатуры бота
│   ├── states.py         # Состояния диалогов (ConversationHandler)
│   ├── tasks.py          # Логика заданий 
│   └── utils.py          # Вспомогательные функции и фильтрация текста
├── .gitignore            # Список исключений для Git
├── main.py               # Точка входа для запуска бота
├── README.md             # Документация проекта
└── requirements.txt      # Зависимости Python
```

##  Установка и запуск

### 1. Клонирование репозитория
```bash
git clone https://github.com/ilnarbulatov/chisto_v_sovetskom_bot
cd chisto_v_sovetskom_bot/event_bot

```

### 2. Создание и активация виртуального окружения
**Windows:**
```bash
python -m venv venv
venv\Scripts\activate
```

**Linux / macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Установка зависимостей
```bash
pip install -r requirements.txt
```

### 4. Настройка переменных окружения
Создайте файл `.env` в корневой папке `EventBot` и укажите в нем токен бота и Telegram ID администратора:
```env
BOT_TOKEN=ваш_токен_от_BotFather
ADMIN_ID=ваш_telegram_id
```

### 5. Запуск бота
Запускайте бота из корневой директории проекта:
```bash
python main.py
```

##  Утилиты для базы данных

Для проверки содержимого базы данных или исправления таблиц запускайте скрипты из корня проекта как модули:

* **Проверка данных в БД:**
  ```bash
  python -m scripts.dbCHECK
  ```
* **Обновление / исправление структуры БД:**
  ```bash
  python -m scripts.fix_db
  ```

##  Стек технологий
* **Python 3.10+**
* **python-telegram-bot** — фреймворк для работы с Telegram Bot API
* **aiosqlite** — асинхронное взаимодействие с базой данных SQLite
* **python-dotenv** — управление переменными окружения
