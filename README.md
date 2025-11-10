# Telegram Digest Bot с DeepSeek

Бот для автоматического сбора сообщений из выбранных Telegram каналов, создания дневного дайджеста с помощью нейросети DeepSeek и публикации в целевой чат.

## 🎯 Возможности

- ✅ Мониторинг нескольких Telegram каналов
- ✅ Автоматическая пересылка сообщений в целевой чат
- ✅ Создание умных дайджестов с помощью **DeepSeek** через Open Router
- ✅ Публикация по расписанию (один раз в день)
- ✅ Обработка ошибок и retry логика
- ✅ Полное логирование всех операций

## 📋 Требования

- Python 3.8+
- Linux, macOS или Windows
- Интернет соединение

## 🚀 Быстрый старт

### Шаг 1: Установка зависимостей

```bash
pip install -r requirements.txt
```

### Шаг 2: Получение Telegram API ключей

1. Перейдите на https://my.telegram.org/
2. Авторизуйтесь с помощью вашего номера телефона
3. Выберите "API Development Tools"
4. Создайте приложение (если его еще нет)
5. Скопируйте `api_id` и `api_hash`

### Шаг 3: Получение Bot Token

1. Найдите в Telegram пользователя `@BotFather`
2. Отправьте команду `/newbot`
3. Следуйте инструкциям
4. Скопируйте полученный токен

### Шаг 4: Получение Open Router API ключа

1. Перейдите на https://openrouter.ai/
2. Создайте аккаунт (бесплатно)
3. Перейдите в разделе "Keys"
4. Скопируйте ваш API ключ

**Важно:** Open Router дает бесплатно ~100 API запросов в день. Этого достаточно для одного дневного дайджеста!

### Шаг 5: Конфигурация

1. Переименуйте `.env.example` в `.env`:
```bash
mv .env.example .env
```

2. Отредактируйте `.env` и заполните все параметры:

```env
# Telegram API (с шага 2)
TELEGRAM_API_ID=12345678
TELEGRAM_API_HASH=your_api_hash_here

# Bot Token (с шага 3)
BOT_TOKEN=123456789:ABCDefGHIjklmNOPqrsTUVwxyz

# Open Router API (с шага 4)
OPENROUTER_API_KEY=sk-or-v1-your_key_here

# Каналы для мониторинга
SOURCE_CHANNELS=@channel1,@channel2,@channel3

# ID целевого чата (куда публиковать дайджесты)
DEST_CHAT_ID=-123456789

# Время публикации (24-часовой формат)
PUBLISH_TIME=20:00

# Модель DeepSeek
DEEPSEEK_MODEL=deepseek/deepseek-chat
```

### Шаг 6: Первый запуск

```bash
python digest_bot.py
```

При первом запуске Telegram попросит авторизацию. Введите номер телефона и проверочный код, который придет в Telegram.

## 📝 Конфигурация

### Нахождение ID целевого чата

1. Запустите бота и откройте целевой чат в Telegram
2. Отправьте любое сообщение
3. В терминале выполните:
```bash
curl https://api.telegram.org/bot{ВАШ_BOT_TOKEN}/getUpdates | python -m json.tool
```
4. Найдите `"chat": {"id": -123456789}`

### Выбор модели DeepSeek

- `deepseek/deepseek-chat` - быстрая, хороший баланс качества/скорости (рекомендуется)
- `deepseek/deepseek-r1` - более медленная, но лучше понимает сложные задачи

## 🛠️ Развертывание на сервере

### Для Linux VPS (рекомендуется)

1. SSH в сервер
2. Установите Python и зависимости:
```bash
sudo apt update
sudo apt install python3 python3-pip
cd /home/username/digest_bot
pip3 install -r requirements.txt
```

3. Создайте systemd сервис (`/etc/systemd/system/digest_bot.service`):
```ini
[Unit]
Description=Telegram Digest Bot
After=network.target

[Service]
Type=simple
User=username
WorkingDirectory=/home/username/digest_bot
ExecStart=/usr/bin/python3 /home/username/digest_bot/digest_bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

4. Включите сервис:
```bash
sudo systemctl daemon-reload
sudo systemctl enable digest_bot
sudo systemctl start digest_bot
```

5. Проверьте статус:
```bash
sudo systemctl status digest_bot
```

6. Посмотрите логи:
```bash
sudo journalctl -u digest_bot -f
```

## 🐛 Решение проблем

### Ошибка: `telethon.errors.ApiIdPublishedFloodError`

**Причина:** Используется неправильный API ID

**Решение:** Получите API ID с https://my.telegram.org/, не скачивайте откуда-то

### Ошибка: `OPENROUTER_API_KEY не установлен`

**Причина:** Не заполнен OPENROUTER_API_KEY в .env

**Решение:** Перейдите на https://openrouter.ai/ и скопируйте ключ

### Бот не видит сообщения из каналов

**Причина:** 
- Вы не подписаны на канал
- Неправильное имя канала в SOURCE_CHANNELS

**Решение:** 
- Убедитесь, что вы подписаны на все каналы в SOURCE_CHANNELS
- Используйте username без дополнительных символов (например: `@channel1`, не `https://t.me/channel1`)

### Дайджесты не публикуются в нужное время

**Причина:** 
- Неверный формат PUBLISH_TIME
- Неправильная дата/время на сервере

**Решение:**
- Используйте формат HH:MM в 24-часовом формате (например: 20:00)
- Синхронизируйте время на сервере: `sudo ntpdate -s time.nist.gov`

### API Open Router возвращает 429 (лимит)

**Причина:** Превышен дневной лимит (100 запросов)

**Решение:** 
- Попробуйте завтра
- Используйте локальную модель Ollama вместо Open Router (см. альтернативу ниже)

## 🔄 Альтернатива: Использование локальной модели Ollama

Если не хотите использовать Open Router:

1. Установите Ollama: https://ollama.ai
2. Загрузите модель: `ollama pull mistral`
3. Измените функцию `summarize_with_deepseek()` на `summarize_with_ollama()`
4. Запустите: `ollama serve` в отдельном терминале
5. Запустите бота

## 📊 Структура файлов

```
telegram-digest-bot/
├── digest_bot.py          # Основной файл бота
├── .env                   # Конфигурация (не коммитить!)
├── .env.example           # Пример конфигурации
├── requirements.txt       # Зависимости Python
├── README.md              # Этот файл
└── digest_bot_session     # Сессия Telegram (создается автоматически)
```

## 📄 Лицензия

MIT License

## 🤝 Поддержка

Если возникли проблемы, проверьте:
1. Логи: посмотрите вывод консоли или `journalctl -u digest_bot -f`
2. Конфигурация: все ли параметры в .env заполнены правильно
3. Подключение: есть ли интернет соединение
