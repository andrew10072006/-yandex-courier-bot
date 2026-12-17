import os
import sqlite3
import logging
from datetime import datetime, timezone

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

# Configure these as environment variables on your hosting service.
BOT_TOKEN = os.getenv("BOT_TOKEN", "PASTE_NEW_BOT_TOKEN_HERE")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))  # Optional: your numeric Telegram ID

CITY = "Хабаровске"
REFERRAL_URL = "https://ya.cc/t/KYBTqYiUBeNqoM"
DB_PATH = os.getenv("DB_PATH", "courier_bot.sqlite3")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def db():
    return sqlite3.connect(DB_PATH)


def init_db():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT NOT NULL DEFAULT '',
                first_name TEXT NOT NULL DEFAULT '',
                started_at TEXT NOT NULL,
                registration_button_clicks INTEGER NOT NULL DEFAULT 0
            )
        """)
        conn.commit()


def save_user(user):
    with db() as conn:
        conn.execute("""
            INSERT INTO users (user_id, username, first_name, started_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username = excluded.username,
                first_name = excluded.first_name
        """, (
            user.id,
            user.username or "",
            user.first_name or "",
            datetime.now(timezone.utc).isoformat(timespec="seconds"),
        ))
        conn.commit()


def main_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💰 Заработок курьера", callback_data="earnings")],
        [InlineKeyboardButton("🕒 График и режим работы", callback_data="schedule")],
        [InlineKeyboardButton("🚶 Способы доставки", callback_data="transport")],
        [InlineKeyboardButton("📋 Требования и документы", callback_data="documents")],
        [InlineKeyboardButton("📝 Как устроиться", callback_data="how_to_start")],
        [InlineKeyboardButton("❓ Частые вопросы", callback_data="faq")],
        [InlineKeyboardButton("🔗 Регистрация по моей ссылке", callback_data="register")],
    ])


def back_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔗 Перейти к регистрации", callback_data="register")],
        [InlineKeyboardButton("⬅️ Главное меню", callback_data="menu")],
    ])


def faq_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Нужен ли опыт?", callback_data="faq_experience")],
        [InlineKeyboardButton("Можно ли совмещать с учёбой/работой?", callback_data="faq_combine")],
        [InlineKeyboardButton("Когда можно начать?", callback_data="faq_start_time")],
        [InlineKeyboardButton("Как узнать точные условия?", callback_data="faq_exact_terms")],
        [InlineKeyboardButton("⬅️ Главное меню", callback_data="menu")],
    ])


WELCOME = (
    f"Привет! 👋\n\n"
    f"Хочешь работать курьером Яндекс Еды в {CITY} или просто узнать подробности?\n\n"
    "Я собрал здесь основную информацию о доставке, графике, документах и регистрации. "
    "Выбери нужный раздел:"
)

ANSWERS = {
    "earnings": (
        "💰 <b>Заработок курьера</b>\n\n"
        "Доход не фиксированный и зависит от количества выполненных заказов, "
        "времени и района работы, спроса, способа доставки и действующих условий сервиса.\n\n"
        "Точную сумму заранее обещать нельзя. Актуальные расценки, доплаты и доступные "
        "предложения смотри при регистрации и в приложении Яндекс Про."
    ),
    "schedule": (
        "🕒 <b>График и режим работы</b>\n\n"
        "Возможность выбирать свободный режим или выходить на слоты зависит от "
        "действующих правил сервиса и доступности в городе.\n\n"
        "Актуальные варианты графика будут показаны при оформлении и в Яндекс Про. "
        "Перед выходом на линию проверь доступные условия в приложении."
    ),
    "transport": (
        "🚶 <b>Способы доставки</b>\n\n"
        "Можно рассмотреть несколько вариантов:\n\n"
        "• Пеший курьер — доставка пешком.\n"
        "• Велокурьер — доставка на велосипеде.\n"
        "• Автокурьер — доставка на автомобиле.\n\n"
        "Доступность каждого способа и требования к нему в Хабаровске нужно проверить "
        "в анкете регистрации: они могут меняться."
    ),
    "documents": (
        "📋 <b>Требования и документы</b>\n\n"
        "Перечень документов и условия допуска зависят от формата сотрудничества "
        "и выбранного способа доставки.\n\n"
        "Для регистрации подготовь действующие документы и смартфон с интернетом. "
        "Точный список сервис покажет в анкете. Не отправляй паспортные данные "
        "и фотографии документов посторонним людям в Telegram."
    ),
    "how_to_start": (
        "📝 <b>Как начать работать</b>\n\n"
        "1. Нажми кнопку регистрации ниже.\n"
        "2. Перейди по реферальной ссылке и заполни анкету.\n"
        "3. Выбери доступный способ доставки и следуй инструкциям сервиса.\n"
        "4. Дождись проверки и допуска к заказам.\n"
        "5. После активации изучи приложение Яндекс Про и доступные условия.\n\n"
        "Сроки оформления и доступность набора могут отличаться."
    ),
    "faq_experience": (
        "❓ <b>Нужен ли опыт?</b>\n\n"
        "Опыт работы курьером не всегда обязателен. Точные требования и этапы "
        "оформления сервис покажет во время регистрации."
    ),
    "faq_combine": (
        "❓ <b>Можно ли совмещать с учёбой или другой работой?</b>\n\n"
        "Многие рассматривают доставку как подработку. Но доступный график, "
        "слоты и свободный режим зависят от текущих условий в городе. "
        "Проверь варианты в Яндекс Про."
    ),
    "faq_start_time": (
        "❓ <b>Когда можно начать?</b>\n\n"
        "Начать выполнять заказы можно после прохождения необходимых этапов "
        "регистрации, проверки и активации. Точные сроки заранее гарантировать нельзя."
    ),
    "faq_exact_terms": (
        "❓ <b>Где посмотреть точные условия?</b>\n\n"
        "Самая актуальная информация о требованиях, выплатах, графике и доступных "
        "способах доставки будет показана в процессе регистрации и в приложении "
        "Яндекс Про. Условия могут меняться."
    ),
    "register": (
        "🔗 <b>Регистрация курьером в Хабаровске</b>\n\n"
        "Нажми кнопку ниже, чтобы перейти к анкете по моей реферальной ссылке.\n\n"
        "Перед отправкой проверь, что все данные заполнены правильно. "
        "Окончательные условия и доступность регистрации определяет сервис."
    ),
}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user:
        save_user(user)
    await update.effective_message.reply_text(
        WELCOME,
        reply_markup=main_menu(),
    )


async def show_answer(query, key):
    text = ANSWERS[key]
    await query.edit_message_text(
        text,
        parse_mode="HTML",
        reply_markup=back_menu(),
        disable_web_page_preview=True,
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    key = query.data

    if key == "menu":
        await query.edit_message_text(WELCOME, reply_markup=main_menu())
        return

    if key == "faq":
        await query.edit_message_text(
            "❓ <b>Частые вопросы</b>\n\nВыбери вопрос:",
            parse_mode="HTML",
            reply_markup=faq_menu(),
        )
        return

    if key == "register":
        with db() as conn:
            conn.execute(
                """UPDATE users
                   SET registration_button_clicks = registration_button_clicks + 1
                   WHERE user_id = ?""",
                (query.from_user.id,),
            )
            conn.commit()

        await query.edit_message_text(
            ANSWERS["register"],
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Открыть анкету регистрации", url=REFERRAL_URL)],
                [InlineKeyboardButton("⬅️ Главное меню", callback_data="menu")],
            ]),
            disable_web_page_preview=True,
        )
        return

    if key in ANSWERS:
        await show_answer(query, key)


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not ADMIN_ID or update.effective_user.id != ADMIN_ID:
        await update.effective_message.reply_text(
            "Команда доступна только владельцу бота."
        )
        return

    with db() as conn:
        total_users = conn.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]
        clicks = conn.execute(
            "SELECT COALESCE(SUM(registration_button_clicks), 0) FROM users"
        ).fetchone()[0]

    await update.effective_message.reply_text(
        "📊 <b>Статистика бота</b>\n\n"
        f"Запустили бота: <b>{total_users}</b>\n"
        f"Нажатий на кнопку регистрации: <b>{clicks}</b>\n\n"
        "Это статистика бота, а не число подтверждённых регистраций в Яндексе.",
        parse_mode="HTML",
    )


def main():
    if BOT_TOKEN == "PASTE_NEW_BOT_TOKEN_HERE":
        raise RuntimeError(
            "Укажи новый токен через переменную окружения BOT_TOKEN. "
            "Не вставляй токен в публичный код и не отправляй его в чат."
        )

    init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CallbackQueryHandler(button_handler))
    logger.info("Бот запущен")
    app.run_polling()


if __name__ == "__main__":
    main()
