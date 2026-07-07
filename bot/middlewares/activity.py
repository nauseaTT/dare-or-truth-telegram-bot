"""
میدلور فعالیت و بررسی بلاک
===========================
این میدلور روی هر آپدیت اجرا می‌شود تا:
  1) زمان آخرین فعالیت کاربر را به‌روزرسانی کند.
  2) از پاسخ‌دهی به کاربران بلاک‌شده جلوگیری کند.

بهینه‌سازی همزمانی (رفع گلوگاه قبل از هندلرها):
  • چون این میدلور پیش از هر آپدیت اجرا می‌شود، نوشتنِ last_active در هر
    کلیک، روی اتصال مشترک دیتابیس صف ایجاد می‌کرد و هندلرها را کند می‌کرد.
  • اکنون به‌روزرسانی last_active «throttle» شده (حداکثر هر ۶۰ ثانیه یک‌بار
    برای هر کاربر) و به‌صورت پس‌زمینه (fire-and-forget) انجام می‌شود تا
    هندلر هیچ‌گاه منتظر این UPDATE نماند.
"""

import time
from typing import Callable, Awaitable, Any
from aiogram import BaseMiddleware
from aiogram.types import Update

from ..database import touch_user, get_user, create_user
from ..utils.helpers import fire_and_forget

# حداقل فاصلهٔ زمانی بین دو به‌روزرسانی last_active برای یک کاربر (ثانیه).
_TOUCH_INTERVAL = 60


class ActivityMiddleware(BaseMiddleware):
    """میدلور به‌روزرسانی فعالیت و کنترل بلاک."""

    def __init__(self) -> None:
        # کش زمان آخرین touch برای هر کاربر (در حافظه).
        self._last_touch: dict[int, float] = {}

    async def __call__(
        self,
        handler: Callable[[Update, dict[str, Any]], Awaitable[Any]],
        event: Update,
        data: dict[str, Any],
    ) -> Any:
        # استخراج کاربر از آپدیت
        user = data.get("event_from_user")
        if user is None:
            return await handler(event, data)

        user_id = user.id

        # اطمینان از وجود رکورد کاربر
        db_user = await get_user(user_id)
        if db_user is None:
            await create_user(user_id, user.username or "")
            db_user = await get_user(user_id)

        # کاربران بلاک‌شده نادیده گرفته می‌شوند
        if db_user and db_user["is_banned"]:
            # فقط به کالبک‌ها پاسخ کوتاه می‌دهیم
            if isinstance(event, Update) and event.callback_query:
                try:
                    await event.callback_query.answer(
                        "⛔️ شما توسط مدیریت مسدود شده‌اید.", show_alert=True
                    )
                except Exception:
                    pass
            return  # توقف پردازش

        # به‌روزرسانی زمان فعالیت — throttle + پس‌زمینه.
        now = time.time()
        if now - self._last_touch.get(user_id, 0.0) >= _TOUCH_INTERVAL:
            self._last_touch[user_id] = now
            # در پس‌زمینه اجرا شود تا هندلر منتظر این UPDATE نماند.
            fire_and_forget(touch_user(user_id))
            # جلوگیری از رشد بی‌نهایت کش در ربات‌های پرترافیک.
            if len(self._last_touch) > 50_000:
                self._prune_cache(now)

        # ذخیره کاربر دیتابیس در data برای استفاده هندلرها
        data["db_user"] = db_user

        return await handler(event, data)

    def _prune_cache(self, now: float) -> None:
        """حذف کاربرانی که مدتی است فعالیتی نداشته‌اند، از کش حافظه."""
        cutoff = now - _TOUCH_INTERVAL * 5
        stale = [uid for uid, ts in self._last_touch.items() if ts < cutoff]
        for uid in stale:
            self._last_touch.pop(uid, None)
