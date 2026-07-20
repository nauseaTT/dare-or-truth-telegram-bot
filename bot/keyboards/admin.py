"""
کیبوردهای پنل مدیریت — بازطراحی حرفه‌ای با رنگ‌بندی
===================================================
طبق قانون پروژه، تمام دکمه‌ها رنگ دارند.

Developed by nauseatt
"""

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from .ui import ib, ikb, PRIMARY, SUCCESS, DANGER


def admin_panel_kb(pending_count: int = 0) -> InlineKeyboardMarkup:
    """منوی اصلی پنل ادمین با چیدمان دو‌ستونه و رنگ‌بندی."""
    pending_label = "📝 سوالات در انتظار"
    if pending_count > 0:
        pending_label = f"📝 سوالات در انتظار ({pending_count})"
    return ikb([
        [ib("📊 آمار و گزارش کامل", "admin:stats", PRIMARY)],
        [
            ib("📢 ارسال همگانی", "admin:broadcast", SUCCESS),
            ib("📬 فوروارد همگانی", "admin:forward", SUCCESS),
        ],
        [ib("✉️ پیام مستقیم به کاربر", "admin:direct_msg", PRIMARY)],
        [
            ib("👤 مدیریت کاربر", "admin:manage_user", PRIMARY),
            ib(pending_label, "admin:pending_q", DANGER if pending_count else PRIMARY),
        ],
        [
            ib("🔒 جوین اجباری", "admin:join_settings", PRIMARY),
            ib("💎 قیمت‌ سکه‌ها", "admin:price_settings", PRIMARY),
        ],
        [ib("⚙️ تنظیمات عمومی", "admin:settings", PRIMARY)],
        [ib("➕ افزودن سوال", "admin:add_question", SUCCESS)],
    ])


def admin_back_kb() -> InlineKeyboardMarkup:
    """دکمه بازگشت به پنل."""
    return ikb([[ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)]])


def join_settings_kb(enabled: bool) -> InlineKeyboardMarkup:
    """زیرمنوی تنظیمات جوین اجباری (افزودن کانال با یوزرنیم/ریپلای/آیدی عددی)."""
    toggle = "🔴 غیرفعال‌سازی قفل" if enabled else "🟢 فعال‌سازی قفل"
    toggle_style = DANGER if enabled else SUCCESS
    return ikb([
        [ib(toggle, "admin:toggle_join", toggle_style)],
        [ib("➕ افزودن کانال (ریپلای پیام یا آیدی عددی)", "admin:add_sponsor_fwd", SUCCESS)],
        [ib("✏️ ویرایش کانال‌ها با یوزرنیم", "admin:set_sponsor", PRIMARY)],
        [ib("🗑 پاک کردن همه کانال‌ها", "admin:clear_sponsor", DANGER)],
        [ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)],
    ])


def broadcast_mode_kb() -> InlineKeyboardMarkup:
    """انتخاب نوع ارسال همگانی (کپی یا فوروارد)."""
    return ikb([
        [ib("📢 ارسال معمولی (کپی)", "admin:bc_copy", SUCCESS)],
        [ib("📬 فوروارد (با حفظ منبع)", "admin:bc_forward", PRIMARY)],
        [ib("🔙 بازگشت به پنل", "admin:back", DANGER)],
    ])


def price_settings_kb(packages: list[tuple]) -> InlineKeyboardMarkup:
    """زیرمنوی ویرایش قیمت استارز بسته‌های سکه."""
    from ..utils.helpers import to_persian_digits
    rows = []
    for pkg in packages:
        coins = pkg[0]
        rows.append([ib(f"⭐️ ویرایش قیمت {to_persian_digits(coins)} سکه", f"admin:set_price:{coins}", PRIMARY)])
    rows.append([ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)])
    return ikb(rows)


def admin_settings_kb() -> InlineKeyboardMarkup:
    """زیرمنوی تنظیمات عمومی."""
    return ikb([
        [ib("💌 مدیریت پیام خوش‌آمد", "admin:welcome_menu", SUCCESS)],
        [ib("☎️ ویرایش یوزرنیم پشتیبانی", "admin:set_support", PRIMARY)],
        [ib("🎁 ویرایش پاداش روزانه", "admin:set_daily", PRIMARY)],
        [ib("💎 ویرایش پاداش دعوت", "admin:set_referral", PRIMARY)],
        [ib("📝 ویرایش پاداش ثبت سوال", "admin:set_qreward", PRIMARY)],
        [ib("🛒 ویرایش لینک تهیهٔ استارز", "admin:set_star_shop", SUCCESS)],
        [ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)],
    ])


def welcome_menu_kb(show_menu: bool) -> InlineKeyboardMarkup:
    """زیرمنوی مدیریت پیام خوش‌آمد (چندرسانه‌ای + کاستوم)."""
    menu_toggle = "🔴 مخفی‌کردن منوی اصلی" if show_menu else "🟢 نمایش منوی اصلی"
    menu_style = DANGER if show_menu else SUCCESS
    return ikb([
        [ib("🎨 تغییر نوع/رسانهٔ پیام", "admin:welcome_type", PRIMARY)],
        [ib("✍️ ویرایش متن/کپشن", "admin:set_welcome_caption", PRIMARY)],
        [ib("🔘 دکمه‌های شیشه‌ای دلخواه", "admin:set_welcome_buttons", PRIMARY)],
        [ib(menu_toggle, "admin:toggle_welcome_menu", menu_style)],
        [ib("👁 پیش‌نمایش پیام خوش‌آمد", "admin:welcome_preview", SUCCESS)],
        [ib("♻️ بازگردانی به حالت پیش‌فرض", "admin:welcome_reset", DANGER)],
        [ib("🔙 بازگشت", "admin:settings", PRIMARY)],
    ])


def welcome_type_kb() -> InlineKeyboardMarkup:
    """انتخاب نوع پیام خوش‌آمد."""
    return ikb([
        [ib("📝 فقط متن", "admin:wtype:text", PRIMARY)],
        [
            ib("🖼 عکس", "admin:wtype:photo", SUCCESS),
            ib("🎬 ویدیو", "admin:wtype:video", SUCCESS),
        ],
        [
            ib("🎞 گیف", "admin:wtype:animation", SUCCESS),
            ib("🎤 ویس", "admin:wtype:voice", SUCCESS),
        ],
        [
            ib("🎵 موسیقی", "admin:wtype:audio", SUCCESS),
            ib("⭕️ ویدیو-نوت", "admin:wtype:video_note", SUCCESS),
        ],
        [
            ib("🌟 استیکر", "admin:wtype:sticker", SUCCESS),
            ib("📎 فایل", "admin:wtype:document", SUCCESS),
        ],
        [ib("🔙 بازگشت", "admin:welcome_menu", PRIMARY)],
    ])


def manage_user_kb(user_id: int, is_banned: bool) -> InlineKeyboardMarkup:
    """دکمه‌های مدیریت یک کاربر خاص."""
    if is_banned:
        ban_btn = ib("✅ رفع مسدودیت", f"admin_ban:{user_id}", SUCCESS)
    else:
        ban_btn = ib("🚫 مسدود کردن", f"admin_ban:{user_id}", DANGER)
    return ikb([
        [ib("💰 تغییر سکه", f"admin_coins:{user_id}", PRIMARY)],
        [ib("✉️ ارسال پیام مستقیم", f"admin_dm:{user_id}", SUCCESS)],
        [ban_btn],
        [ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)],
    ])


def pending_question_kb(q_id: int) -> InlineKeyboardMarkup:
    """دکمه‌های تایید/رد سوال در انتظار."""
    return ikb([
        [
            ib("✅ تایید", f"approve_q:{q_id}", SUCCESS),
            ib("❌ رد", f"reject_q:{q_id}", DANGER),
        ],
    ])


def add_question_type_kb() -> InlineKeyboardMarkup:
    """انتخاب نوع سوال هنگام افزودن توسط ادمین."""
    return ikb([
        [
            ib("🤫 حقیقت", "aq_type:truth", PRIMARY),
            ib("😈 جرأت", "aq_type:dare", PRIMARY),
        ],
        [ib("✖️ انصراف", "admin:back", DANGER)],
    ])


def add_question_cat_kb() -> InlineKeyboardMarkup:
    """انتخاب دسته سوال هنگام افزودن توسط ادمین (عادی / +18، بدون تفکیک جنسیت)."""
    return ikb([
        [ib("😇 عادی", "aq_cat:normal:any", SUCCESS)],
        [ib("🔞 +18", "aq_cat:plus18:any", DANGER)],
        [ib("✖️ انصراف", "admin:back", DANGER)],
    ])
