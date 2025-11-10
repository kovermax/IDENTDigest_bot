import asyncio
import os
import logging
import requests
from datetime import datetime
from typing import List, Dict, Optional
from collections import defaultdict
import schedule
import time

from telethon import TelegramClient, events
from telethon.tl.types import Message
from dotenv import load_dotenv

# Загрузка переменных окружения
load_dotenv()

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Переменные окружения
API_ID = int(os.getenv("TELEGRAM_API_ID", "0"))
API_HASH = os.getenv("TELEGRAM_API_HASH")
BOT_TOKEN = os.getenv("BOT_TOKEN")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
SOURCE_CHANNELS = [ch.strip() for ch in os.getenv("SOURCE_CHANNELS", "").split(",") if ch.strip()]
DEST_CHAT_ID = int(os.getenv("DEST_CHAT_ID", "0"))
PUBLISH_TIME = os.getenv("PUBLISH_TIME", "20:00")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek/deepseek-chat")

# Глобальные переменные
telegram_client = None
news_buffer: Dict[str, List[Dict]] = defaultdict(list)
news_processed_ids = set()

# Константы
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
MAX_RETRIES = 3
RETRY_DELAY = 2


async def init_telegram_client():
    """Инициализация Telegram клиента"""
    global telegram_client
    
    if not API_ID or not API_HASH:
        logger.error("TELEGRAM_API_ID или TELEGRAM_API_HASH не установлены в .env")
        raise ValueError("Отсутствуют API credentials для Telegram")
    
    telegram_client = TelegramClient('digest_bot_session', API_ID, API_HASH)
    await telegram_client.start()
    logger.info("✅ Telegram клиент инициализирован")


def summarize_with_deepseek(messages_text: str) -> str:
    """
    Создание резюме с помощью DeepSeek через Open Router API
    
    Args:
        messages_text: Текст сообщений для суммаризации
        
    Returns:
        Строка с резюме или сообщение об ошибке
    """
    
    if not OPENROUTER_API_KEY:
        logger.error("OPENROUTER_API_KEY не установлен в .env")
        return "❌ API ключ Open Router не настроен"
    
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/yourusername/telegram-digest-bot",
        "X-Title": "Telegram Digest Bot"
    }
    
    payload = {
        "model": DEEPSEEK_MODEL,
        "messages": [
            {
                "role": "system",
                "content": """Ты профессиональный журналист и редактор.
Твоя задача создавать краткие, информативные и увлекательные дайджесты новостей на русском языке.
Требования:
- Суммаризируй самую важную информацию
- Используй простой и понятный язык
- Подчеркивай главное
- Максимум 2-3 предложения
- Не добавляй комментарии, только факты"""
            },
            {
                "role": "user",
                "content": f"Создай краткий дайджест следующих новостей и событий:\n\n{messages_text}"
            }
        ],
        "temperature": 0.7,
        "max_tokens": 250
    }
    
    retry_count = 0
    while retry_count < MAX_RETRIES:
        try:
            response = requests.post(
                OPENROUTER_API_URL,
                headers=headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                summary = result['choices'][0]['message']['content']
                logger.info("✅ Дайджест успешно создан DeepSeek")
                return summary
            
            elif response.status_code == 429:
                logger.warning(f"⏳ Лимит API достигнут (попытка {retry_count + 1}/{MAX_RETRIES})")
                retry_count += 1
                if retry_count < MAX_RETRIES:
                    time.sleep(RETRY_DELAY)
                    continue
                return "⚠️ Превышен дневной лимит API Open Router (100 запросов). Попробуйте завтра."
            
            elif response.status_code == 401:
                logger.error("❌ Неверный API ключ Open Router")
                return "❌ Ошибка аутентификации: проверьте OPENROUTER_API_KEY в .env"
            
            else:
                logger.error(f"❌ DeepSeek API ошибка {response.status_code}: {response.text}")
                return f"❌ Ошибка API: {response.status_code}"
        
        except requests.exceptions.Timeout:
            logger.warning(f"⏱️ Timeout при запросе к DeepSeek (попытка {retry_count + 1}/{MAX_RETRIES})")
            retry_count += 1
            if retry_count < MAX_RETRIES:
                time.sleep(RETRY_DELAY)
                continue
            return "❌ Timeout при обращении к API"
        
        except requests.exceptions.RequestException as e:
            logger.error(f"❌ Ошибка сети: {e}")
            return f"❌ Ошибка сети: {str(e)[:100]}"
        
        except Exception as e:
            logger.error(f"❌ Неожиданная ошибка: {e}")
            return f"❌ Ошибка: {str(e)[:100]}"
    
    return "❌ Не удалось создать дайджест после нескольких попыток"


async def create_digest() -> str:
    """
    Создание дайджеста из буфера новостей
    
    Returns:
        Форматированная строка с дайджестом
    """
    if not news_buffer:
        return ""
    
    digest_parts = [
        "📰 **ДНЕВНОЙ ДАЙДЖЕСТ НОВОСТЕЙ**",
        f"🕐 {datetime.now().strftime('%d.%m.%Y %H:%M')}",
        ""
    ]
    
    total_messages_count = 0
    
    for topic, messages in news_buffer.items():
        if messages:
            total_messages_count += len(messages)
            digest_parts.append(f"📌 **{topic}**")
            
            # Объединяем тексты сообщений для контекста
            messages_text = "\n".join([
                f"• {msg['text'][:300]}" for msg in messages[:10]
            ])
            
            logger.info(f"📊 Обработка темы '{topic}': {len(messages)} сообщений")
            
            # Создаем резюме с помощью DeepSeek
            summary = summarize_with_deepseek(messages_text)
            
            digest_parts.append(summary)
            digest_parts.append(f"_(Всего {len(messages)} сообщений в этой теме)_")
            digest_parts.append("")
    
    digest_parts.append(f"📊 Статистика дня: {total_messages_count} сообщений обработано")
    
    return "\n".join(digest_parts)


async def publish_digest():
    """
    Публикация дайджеста в целевой чат
    Эта функция вызывается по расписанию
    """
    global news_buffer, news_processed_ids
    
    if not telegram_client:
        logger.warning("⚠️ Telegram клиент не инициализирован")
        return
    
    if not DEST_CHAT_ID:
        logger.warning("⚠️ DEST_CHAT_ID не установлен в .env")
        return
    
    try:
        logger.info("🔄 Начинаем создание дайджеста...")
        digest_text = await create_digest()
        
        if digest_text and digest_text.strip():
            await telegram_client.send_message(DEST_CHAT_ID, digest_text, parse_mode='markdown')
            logger.info(f"✅ Дайджест опубликован в чат {DEST_CHAT_ID}")
            
            # Очищаем буфер после успешной публикации
            news_buffer.clear()
            news_processed_ids.clear()
            logger.info("🗑️ Буфер новостей очищен")
        else:
            logger.info("ℹ️ Нет новостей для публикации дайджеста")
            
    except Exception as e:
        logger.error(f"❌ Ошибка при публикации дайджеста: {e}", exc_info=True)


async def monitor_channels():
    """
    Мониторинг исходных каналов и сбор сообщений
    Регистрирует обработчик для новых сообщений из указанных каналов
    """
    
    @telegram_client.on(events.NewMessage(chats=SOURCE_CHANNELS))
    async def handler(event: events.NewMessage.Event):
        try:
            message = event.message
            message_id = f"{event.chat_id}_{message.id}"
            
            # Избегаем дублирования сообщений
            if message_id in news_processed_ids:
                return
            
            # Берем только текст (пропускаем пустые и медиа-контент без текста)
            if message.text and message.text.strip():
                text = message.text.strip()[:500]  # Ограничиваем длину текста
                source = event.chat.title or event.chat.username or str(event.chat_id)
                
                # Добавляем в буфер
                news_buffer["📰 Новости"].append({
                    "text": text,
                    "source": source,
                    "timestamp": message.date.isoformat() if message.date else datetime.now().isoformat(),
                    "message_id": message.id
                })
                
                news_processed_ids.add(message_id)
                
                logger.info(f"✅ Получено сообщение из '{source}': {text[:50]}...")
            
        except Exception as e:
            logger.error(f"❌ Ошибка при обработке сообщения: {e}", exc_info=True)


async def schedule_publisher():
    """
    Планировщик для публикации дайджеста в установленное время
    Работает в фоне и проверяет расписание каждую минуту
    """
    
    try:
        hour, minute = PUBLISH_TIME.split(":")
        schedule.every().day.at(f"{hour}:{minute}").do(
            lambda: asyncio.create_task(publish_digest())
        )
        
        logger.info(f"📅 Планировщик установлен на {PUBLISH_TIME} ежедневно")
    
    except ValueError:
        logger.error(f"❌ Неверный формат PUBLISH_TIME: {PUBLISH_TIME}. Используйте HH:MM (например 20:00)")
        return
    
    # Бесконечный цикл для проверки расписания
    while True:
        try:
            schedule.run_pending()
            await asyncio.sleep(60)  # Проверяем каждую минуту
        except Exception as e:
            logger.error(f"❌ Ошибка в планировщике: {e}", exc_info=True)
            await asyncio.sleep(60)


async def main():
    """
    Главная функция запуска бота
    """
    
    # Проверка необходимых переменных окружения
    if not SOURCE_CHANNELS or SOURCE_CHANNELS == ['']:
        logger.error("❌ SOURCE_CHANNELS не установлены в .env")
        logger.info("💡 Добавьте в .env: SOURCE_CHANNELS=@channel1,@channel2,@channel3")
        return
    
    if not DEST_CHAT_ID:
        logger.error("❌ DEST_CHAT_ID не установлен в .env")
        logger.info("💡 Добавьте в .env: DEST_CHAT_ID=-123456789")
        return
    
    try:
        await init_telegram_client()
    except Exception as e:
        logger.error(f"❌ Ошибка инициализации Telegram клиента: {e}")
        return
    
    logger.info("")
    logger.info("=" * 60)
    logger.info("🚀 TELEGRAM DIGEST BOT ЗАПУЩЕН")
    logger.info("=" * 60)
    logger.info(f"📊 Мониторинг каналов: {', '.join(SOURCE_CHANNELS)}")
    logger.info(f"📤 Целевой чат: {DEST_CHAT_ID}")
    logger.info(f"⏰ Время публикации дайджеста: {PUBLISH_TIME}")
    logger.info(f"🤖 Нейросеть: {DEEPSEEK_MODEL}")
    logger.info("=" * 60)
    logger.info("")
    
    # Запускаем планировщик в фоновой задаче
    scheduler_task = asyncio.create_task(schedule_publisher())
    
    try:
        # Запускаем мониторинг каналов (блокирующая операция)
        await telegram_client.run_until_disconnected()
    except KeyboardInterrupt:
        logger.info("⏹️ Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"❌ Ошибка в основном цикле: {e}", exc_info=True)
    finally:
        scheduler_task.cancel()
        if telegram_client:
            await telegram_client.disconnect()
        logger.info("👋 Telegram Digest Bot завершил работу")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("⏹️ Получен сигнал выхода (Ctrl+C)")
    except Exception as e:
        logger.exception(f"💥 Критическая ошибка: {e}")