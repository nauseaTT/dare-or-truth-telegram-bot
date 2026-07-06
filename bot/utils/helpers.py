"""
توابع کمکی عمومی
=================

Developed by nauseatt
"""

import time
import asyncio
import logging

from aiogram.types import CallbackQuery
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter

logger = logging.getLogger(__name__)


# ============================================================
#        ابزارهای امن برای پاسخ به کالبک و ویرایش پیام
# ============================================================
async def safe_answer_cb(call: CallbackQuery, text: str = "", show_alert: bool = False) -> None:
    """
    پاسخ امن به کالبک‌کوئری.

    اگر کوئری منقضی شده باشد (خطای «query is too old / response timeout expired»)
    یا هر خطای موقت دیگری رخ دهد، آن را بی‌صدا نادیده می‌گیرد تا هندلر crash نکند.
    توصیه: این تابع را در همان ابتدای هندلر صدا بزنید تا کلیک کاربر فوراً تأیید شود.
    """
    try:
        await call.answer(text, show_alert=show_alert)
    except TelegramRetryAfter as e:
        await asyncio.sleep(e.retry_after)
        try:
            await call.answer(text, show_alert=show_alert)
        except TelegramBadRequest:
            pass
    except TelegramBadRequest:
        # query is too old / invalid — دیگر کاری از دست‌مان برنمی‌آید.
        pass


async def safe_edit_text(call: CallbackQuery, text: str, reply_markup=None) -> bool:
    """
    ویرایش امن متن پیام یک کالبک.

    رفتار:
      • اگر متن جدید عیناً برابر متن فعلی باشد، اصلاً درخواست edit نمی‌فرستد
        (رفع کامل خطای «message is not modified»).
      • اگر پیام قابل ویرایش نبود (حذف شده/قدیمی)، یک پیام جدید می‌فرستد.
      • خطای «not modified» را بی‌صدا نادیده می‌گیرد.

    خروجی: True اگر تغییری اعمال/ارسال شد، False اگر چیزی لازم نبود.
    """
    new_markup = reply_markup.model_dump() if reply_markup is not None else None
    current_text = call.message.text or call.message.caption or ""
    current_markup = (
        call.message.reply_markup.model_dump()
        if call.message.reply_markup is not None
        else None
    )

    # اگر هم متن و هم کیبورد دقیقاً مثل قبل باشند، درخواست بیهوده نفرست.
    if current_text == text and current_markup == new_markup:
        return False

    try:
        await call.message.edit_text(text, reply_markup=reply_markup)
        return True
    except TelegramRetryAfter as e:
        await asyncio.sleep(e.retry_after)
        try:
            await call.message.edit_text(text, reply_markup=reply_markup)
            return True
        except TelegramBadRequest:
            return False
    except TelegramBadRequest as e:
        msg = str(e).lower()
        if "message is not modified" in msg:
            return False
        if ("message to edit not found" in msg
                or "can't be edited" in msg
                or "message can't be edited" in msg):
            try:
                await call.message.answer(text, reply_markup=reply_markup)
                return True
            except TelegramBadRequest:
                return False
        # خطای ناشناخته را لاگ کن ولی هندلر را نشکن.
        logger.warning("safe_edit_text unexpected error: %s", e)
        return False


# ============================================================
#        اجرای کار در پس‌زمینه بدون انتظار (fire-and-forget)
# ============================================================
# نگه‌داری رفرنس تسک‌ها تا توسط GC حذف نشوند (نکته‌ی مهم asyncio).
_background_tasks: set[asyncio.Task] = set()


def fire_and_forget(coro) -> asyncio.Task:
    """
    اجرای یک coroutine در پس‌زمینه بدون منتظر ماندن.

    رفرنس تسک را در یک set نگه می‌دارد تا garbage-collect نشود و
    خطاهای احتمالی آن لاگ می‌شوند. برای کارهای سنگین/کندی که نباید
    کاربر منتظرشان بماند (مثل ساخت آمار یا ارسال نوتیفیکیشن) ایده‌آل است.
    """
    task = asyncio.create_task(coro)
    _background_tasks.add(task)

    def _done(t: asyncio.Task) -> None:
        _background_tasks.discard(t)
        if not t.cancelled():
            exc = t.exception()
            if exc is not None:
                logger.exception("background task failed", exc_info=exc)

    task.add_done_callback(_done)
    return task


def gender_fa(gender: str) -> str:
    """تبدیل کد جنسیت به متن فارسی."""
    return {"male": "پسر 🙋🏻‍♂️", "female": "دختر 🙋🏻‍♀️"}.get(gender, "نامشخص")


def gender_icon(gender: str) -> str:
    """فقط آیکون جنسیت."""
    return {"male": "🙋🏻‍♂️", "female": "🙋🏻‍♀️"}.get(gender, "👤")


def to_persian_digits(text) -> str:
    """تبدیل اعداد انگلیسی به فارسی."""
    table = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
    return str(text).translate(table)


def time_ago(ts: int) -> str:
    """نمایش فاصله زمانی به صورت متن فارسی (مثلاً «۵ دقیقه پیش»)."""
    if not ts:
        return "نامشخص"
    diff = int(time.time()) - ts
    if diff < 60:
        return "همین الان"
    if diff < 3600:
        return f"{to_persian_digits(diff // 60)} دقیقه پیش"
    if diff < 86400:
        return f"{to_persian_digits(diff // 3600)} ساعت پیش"
    if diff < 604800:
        return f"{to_persian_digits(diff // 86400)} روز پیش"
    return f"{to_persian_digits(diff // 604800)} هفته پیش"


def fmt_duration(seconds: int) -> str:
    """نمایش مدت‌زمان باقی‌مانده به صورت فارسی (برای سایلنت)."""
    if seconds <= 0:
        return "۰ دقیقه"
    parts = []
    days = seconds // 86400
    hours = (seconds % 86400) // 3600
    minutes = (seconds % 3600) // 60
    if days:
        parts.append(f"{to_persian_digits(days)} روز")
    if hours:
        parts.append(f"{to_persian_digits(hours)} ساعت")
    if minutes and not days:
        parts.append(f"{to_persian_digits(minutes)} دقیقه")
    return " و ".join(parts) if parts else "کمتر از یک دقیقه"


def is_online(ts: int, window: int = 600) -> bool:
    """بررسی آنلاین بودن کاربر (فعال در window ثانیه اخیر)."""
    return (int(time.time()) - (ts or 0)) <= window


def _row_get(user, key, default=None):
    """دسترسی امن به فیلد یک Row یا dict (در صورت نبود ستون)."""
    try:
        return user[key]
    except (KeyError, IndexError):
        return default


def format_profile(user, likes_count: int = 0, show_bio: bool = True,
                   show_id: bool = False) -> str:
    """
    قالب‌بندی متن پروفایل کاربر به صورت کارت زیبا.
    show_bio: آیا بیوگرافی نمایش داده شود؟
    """
    gender = gender_fa(user["gender"])
    if is_online(user["last_active"]):
        status = "🟢 آنلاین"
    else:
        status = f"⚪️ آخرین بازدید: {time_ago(user['last_active'])}"

    lines = [
        "┏━━━━━━━━━━━━━━━━━━",
        f"┃ 👤 <b>نام:</b> {user['name']}",
        f"┃ ⚧ <b>جنسیت:</b> {gender}",
        f"┃ 🎂 <b>سن:</b> {to_persian_digits(user['age'])} سال",
    ]
    bio = _row_get(user, "bio", "")
    if show_bio and bio:
        lines.append(f"┃ 📝 <b>درباره:</b> {bio}")
    lines += [
        f"┃ ❤️ <b>لایک‌ها:</b> {to_persian_digits(likes_count)}",
        f"┃ 🏆 <b>امتیاز:</b> {to_persian_digits(user['score'])}",
        f"┃ 📡 <b>وضعیت:</b> {status}",
    ]
    if show_id:
        lines.append(f"┃ 🆔 <b>آیدی:</b> <code>{user['user_id']}</code>")
    lines.append("┗━━━━━━━━━━━━━━━━━━")
    return "\n".join(lines)
