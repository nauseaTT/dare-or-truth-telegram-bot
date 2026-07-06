"""
توابع بررسی عضویت در کانال‌های اسپانسر (جوین اجباری)
====================================================
"""

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest

from ..database import get_setting


async def is_force_join_enabled() -> bool:
    """آیا قفل جوین اجباری فعال است؟"""
    return (await get_setting("force_join_enabled", "1")).strip() == "1"


async def get_sponsor_channels() -> list[str]:
    """خواندن لیست کانال‌های اسپانسر از تنظیمات."""
    raw = await get_setting("sponsor_channels", "")
    if not raw.strip():
        return []
    return [c.strip() for c in raw.split(",") if c.strip()]


async def check_user_joined(bot: Bot, user_id: int) -> bool:
    """
    بررسی عضویت کاربر در همه کانال‌های اسپانسر.
    اگر قفل غیرفعال باشد یا کانالی تنظیم نشده باشد، True برمی‌گرداند.

    نکته دمو: در حالت دمو ممکن است ربات در کانال‌های نمونه ادمین نباشد؛
    در این صورت با خطای TelegramBadRequest مواجه می‌شویم که آن را نادیده
    می‌گیریم تا جریان دمو متوقف نشود.
    """
    if not await is_force_join_enabled():
        return True

    channels = await get_sponsor_channels()
    if not channels:
        return True  # هیچ کانال اجباری‌ای تنظیم نشده

    for ch in channels:
        try:
            member = await bot.get_chat_member(chat_id=ch, user_id=user_id)
            if member.status in ("left", "kicked"):
                return False
        except TelegramBadRequest:
            # ربات در کانال ادمین نیست یا کانال نامعتبر است → نادیده می‌گیریم
            continue
        except Exception:
            continue
    return True
