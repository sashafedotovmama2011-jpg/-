import logging
import re
from datetime import datetime, timedelta
from telegram import Update, ChatPermissions
from telegram.ext import Application, MessageHandler, filters, ContextTypes

# ---------- Конфигурация ----------
TOKEN = "YOUR_BOT_TOKEN"  # Замените на свой токен

# Список оскорбительных слов (можно пополнить)
BAD_WORDS = [
    "дурак", "идиот", "дебил", "кретин", "тупица", "урод",
    "сволочь", "гад", "тварь", "мудак", "козёл", "лох",
    # Добавьте свои варианты, в том числе матерные (этот список — для примера)
]

# Настройки наказаний: (количество нарушений, действие)
PUNISHMENTS = [
    (1, "Предупреждение"),          # 1-е нарушение – просто предупреждение
    (2, "Мут на 1 час"),            # 2-е – mute на 1 час
    (3, "Мут на 1 день"),           # 3-е – mute на 24 часа
    (4, "Бан навсегда"),            # 4-е – бан
]

# ---------- Логирование ----------
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ---------- Хранилище нарушений (в памяти) ----------
# Структура: { user_id: {"count": int, "last_ban": datetime или None} }
violations = {}

# ---------- Проверка на запрещённые слова ----------
def contains_bad_words(text: str) -> bool:
    """Возвращает True, если в тексте найдено любое слово из списка."""
    if not text:
        return False
    text_lower = text.lower()
    # Используем границы слова, чтобы не ловить подслова (например, "класс" не заденет "лас")
    for word in BAD_WORDS:
        if re.search(rf"\b{re.escape(word.lower())}\b", text_lower):
            return True
    return False

# ---------- Обработчик сообщений ----------
async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Проверяет каждое сообщение на наличие оскорблений."""
    message = update.message
    # Игнорируем сообщения от ботов и служебные
    if not message or not message.text or message.from_user.is_bot:
        return

    chat_id = message.chat_id
    user_id = message.from_user.id
    username = message.from_user.username or message.from_user.full_name

    # Проверяем, есть ли запрещённые слова
    if not contains_bad_words(message.text):
        return

    # --- Найдено оскорбление ---
    logger.info(f"🚫 Оскорбление от {username} (ID: {user_id}) в чате {chat_id}: {message.text}")

    # Удаляем сообщение
    try:
        await message.delete()
    except Exception as e:
        logger.warning(f"Не удалось удалить сообщение: {e}")

    # Обновляем счётчик нарушений для пользователя
    if user_id not in violations:
        violations[user_id] = {"count": 0, "last_punishment": None}
    violations[user_id]["count"] += 1
    count = violations[user_id]["count"]

    # Определяем, какое наказание применить (по числу нарушений)
    punishment_level = min(count, len(PUNISHMENTS))  # если больше, чем списка, берём последнее
    # Находим подходящее наказание (ближайшее по количеству нарушений)
    action = None
    for limit, desc in PUNISHMENTS:
        if count <= limit:
            action = desc
            break
    if action is None:
        action = PUNISHMENTS[-1][1]  # если превысили все, последнее

    # Отправляем уведомление в чат
    warn_text = (
        f"⚠️ {username}, ваше сообщение удалено за использование оскорбительных слов.\n"
        f"Нарушение #{count}. Наказание: {action}."
    )
    await message.reply_text(warn_text)

    # Применяем наказание в зависимости от уровня
    # (используем count, чтобы решить, что делать)
    try:
        if count >= 4:
            # Бан
            await context.bot.ban_chat_member(chat_id, user_id)
            await message.reply_text(f"🔨 {username} забанен за многократные оскорбления.")
            logger.info(f"🔨 Пользователь {username} (ID: {user_id}) забанен.")
        elif count == 3:
            # Мут на 24 часа
            until_date = datetime.now() + timedelta(hours=24)
            await context.bot.restrict_chat_member(
                chat_id, user_id,
                permissions=ChatPermissions(can_send_messages=False),
                until_date=until_date
            )
            await message.reply_text(f"🔇 {username} замьючен на 24 часа.")
            logger.info(f"🔇 {username} (ID: {user_id}) замьючен на 24 часа.")
        elif count == 2:
            # Мут на 1 час
            until_date = datetime.now() + timedelta(hours=1)
            await context.bot.restrict_chat_member(
                chat_id, user_id,
                permissions=ChatPermissions(can_send_messages=False),
                until_date=until_date
            )
            await message.reply_text(f"🔇 {username} замьючен на 1 час.")
            logger.info(f"🔇 {username} (ID: {user_id}) замьючен на 1 час.")
        # count == 1 – только предупреждение, ничего не делаем
    except Exception as e:
        logger.error(f"Ошибка при применении наказания: {e}")
        await message.reply_text(f"❌ Не удалось применить наказание: {e}")

# ---------- Команда /start (для проверки) ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 Бот-модератор работает!\n"
        "Я слежу за оскорблениями в группах. Добавьте меня как администратора с правом удалять сообщения и банить.\n"
        "При обнаружении мата я удалю сообщение и применю наказание."
    )

# ---------- Главная функция ----------
def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    app.add_handler(CommandHandler("start", start))

    logger.info("Бот запущен, слежу за оскорблениями...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
