"""
passenger_wsgi.py — پل اجرای ربات روی هاستینگ‌های Passenger/WSGI (مثل چابکان)
============================================================================
چرا این فایل لازم است؟
----------------------
این پروژه یک «ربات تلگرام دائم‌کار (Long Polling)» است، نه یک وب‌سایت.
اما بعضی هاستینگ‌ها (مثل چابکان در حالت اپ Python) پروژه را به‌صورت یک
اپلیکیشن WSGI اجرا می‌کنند و دنبال فایلی به نام passenger_wsgi.py می‌گردند.

این فایل هر دو نیاز را پوشش می‌دهد:
  1) ربات تلگرام را یک‌بار در یک ترد پس‌زمینه (background thread) روشن می‌کند
     و آن را زنده نگه می‌دارد.
  2) یک اپ WSGI بسیار سادهٔ «سلامت (health)» ارائه می‌دهد تا هاستینگ اپ را
     در حال اجرا و سالم ببیند.

نکتهٔ مهم:
  - توکن و تنظیمات باید از بخش «Environment Variables» پنل هاستینگ ست شوند
    (BOT_TOKEN، ADMIN_IDS، BOT_USERNAME، BOT_NAME، DEMO_MODE).
  - دیتابیس در bot/data/bot.db ساخته می‌شود؛ برای حفظ داده‌ها بین ری‌دیپلوی‌ها
    یک Volume پایدار به مسیر پوشهٔ bot/data وصل کنید.

Developed by nauseatt
"""

import os
import sys
import threading
import asyncio
import logging

# اطمینان از اینکه پوشهٔ پروژه در مسیر ایمپورت باشد
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("passenger_wsgi")

# جلوگیری از روشن‌شدن چند نمونهٔ ربات (Passenger ممکن است چند worker بسازد).
# با یک قفل فایل ساده، فقط اولین worker ربات را اجرا می‌کند.
_LOCK_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tmp", "bot.lock")


def _acquire_single_instance_lock() -> bool:
    """
    تلاش برای گرفتن قفل انحصاری. اگر موفق شد یعنی این worker مسئول اجرای ربات
    است؛ در غیر این صورت worker دیگری ربات را اجرا کرده و ما فقط WSGI می‌شویم.
    """
    try:
        os.makedirs(os.path.dirname(_LOCK_PATH), exist_ok=True)
        # O_CREAT | O_EXCL => اگر فایل از قبل باشد خطا می‌دهد (اتمیک)
        fd = os.open(_LOCK_PATH, os.O_CREAT | os.O_EXCL | os.O_RDWR)
        os.write(fd, str(os.getpid()).encode())
        # فایل باز می‌ماند تا قفل نگه داشته شود
        return True
    except FileExistsError:
        return False
    except Exception as exc:
        logger.warning("خطا در گرفتن قفل تک‌نمونه‌ای: %s", exc)
        # در صورت شک، اجازه اجرا می‌دهیم (بهتر است ربات روشن شود)
        return True


def _run_bot():
    """اجرای حلقهٔ اصلی ربات در ترد پس‌زمینه."""
    try:
        from main import main as bot_main
        asyncio.run(bot_main())
    except Exception as exc:  # noqa: BLE001
        logger.exception("ربات با خطا متوقف شد: %s", exc)


def _start_bot_once():
    """ربات را فقط یک‌بار (در یک worker) روشن می‌کند."""
    if not _acquire_single_instance_lock():
        logger.info("نمونهٔ دیگری از ربات در حال اجراست؛ این worker فقط WSGI می‌ماند.")
        return
    t = threading.Thread(target=_run_bot, name="telegram-bot", daemon=True)
    t.start()
    logger.info("🤖 ربات در ترد پس‌زمینه روشن شد.")


# روشن‌کردن ربات هنگام بارگذاری این ماژول توسط Passenger
_start_bot_once()


def application(environ, start_response):
    """اپ WSGI حداقلی برای پاسخ سلامت به هاستینگ."""
    status = "200 OK"
    body = b"Telegram bot is running (long polling). This WSGI endpoint is only a health check."
    headers = [
        ("Content-Type", "text/plain; charset=utf-8"),
        ("Content-Length", str(len(body))),
    ]
    start_response(status, headers)
    return [body]
