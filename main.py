"""
نقطه ورود اصلی ربات
===================
این فایل:
  1) دیتابیس را مقداردهی اولیه می‌کند.
  2) سوالات اولیه را در صورت خالی بودن درج می‌کند.
  3) Dispatcher و Bot را می‌سازد.
  4) میدلورها و روترها را ثبت می‌کند.
  5) ربات را به صورت Polling اجرا می‌کند.

ترتیب ثبت روترها مهم است:
  - روترهای منو و بخش‌های مشخص اول ثبت می‌شوند.
  - روتر chat (انتقال پیام ناشناس) آخر ثبت می‌شود چون فیلتر عمومی دارد.

Developed by nauseatt
"""

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from bot.config import BOT_TOKEN
from bot.database import init_db, close_db
from bot.data.seed_questions import seed_questions_if_empty
from bot.data.seed_demo import seed_demo_data_if_empty
from bot.config import DEMO_MODE
from bot.middlewares.activity import ActivityMiddleware

# ایمپورت روترهای هندلرها
from bot.handlers import (
    start, menu, anonymous, profile, inline_game, admin, chat,
)

# تنظیمات لاگ
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def main():
    """تابع اصلی راه‌اندازی ربات."""
    if not BOT_TOKEN:
        raise RuntimeError(
            "❌ توکن ربات تنظیم نشده! لطفاً فایل .env را با مقدار BOT_TOKEN ایجاد کنید."
        )

    # ---------- مقداردهی اولیه دیتابیس ----------
    await init_db()
    await seed_questions_if_empty()
    if DEMO_MODE:
        await seed_demo_data_if_empty()
        logger.info("🎭 داده‌های دموی نمونه بارگذاری شد.")
    logger.info("✅ دیتابیس آماده شد.")

    # ---------- ساخت Bot و Dispatcher ----------
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    # ---------- ثبت میدلورها ----------
    dp.update.middleware(ActivityMiddleware())

    # ---------- ثبت روترها (ترتیب مهم است) ----------
    dp.include_router(start.router)        # شروع، جوین اجباری، ثبت‌نام
    dp.include_router(menu.router)         # منوی اصلی و راهنما
    dp.include_router(admin.router)        # پنل مدیریت
    dp.include_router(profile.router)      # پروفایل، سکه، کاربران برتر
    dp.include_router(inline_game.router)  # بازی اینلاین جرأت یا حقیقت
    dp.include_router(anonymous.router)    # بازی با ناشناس، صف، چت پیشرفته
    dp.include_router(chat.router)         # انتقال پیام چت ناشناس (باید آخر باشد)

    logger.info("🤖 ربات در حال اجرا است...")

    # ---------- اجرا ----------
    try:
        # حذف وبهوک قبلی و شروع polling
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        await close_db()
        await bot.session.close()
        logger.info("🛑 ربات متوقف شد.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("👋 خروج از ربات.")
