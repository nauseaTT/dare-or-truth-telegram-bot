"""
کیبوردهای Inline (دکمه‌های شیشه‌ای زیر پیام) — با رنگ‌بندی حرفه‌ای
==================================================================
از استایل‌های رنگی Bot API 9.4+ (primary/success/danger) استفاده شده است.
طبق قانون پروژه، تمام دکمه‌ها رنگ دارند.

Developed by nauseatt
"""

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from .ui import (
    ib, url_btn, switch_btn, share_to_friend_btn, ikb, PRIMARY, SUCCESS, DANGER,
)


# ============================================================
#                     جوین اجباری
# ============================================================
def join_channels_kb(channels: list[str]) -> InlineKeyboardMarkup:
    """
    ساخت کیبورد کانال‌های اسپانسر + دکمه «جوین شدم».
    channels: لیست یوزرنیم یا لینک کانال‌ها.
    کانال‌هایی که با آیدی عددی ذخیره شده‌اند (شروع با - یا عدد) لینک مستقیم ندارند
    و فقط دکمه «عضو شدم» نمایش داده می‌شود.
    """
    rows = []
    idx = 1
    for ch in channels:
        ch = ch.strip()
        if not ch:
            continue
        # اگر یوزرنیم باشد، دکمه لینک می‌سازیم
        if ch.startswith("@"):
            username = ch.lstrip("@")
            rows.append([url_btn(f"📢 عضویت در کانال {idx}", f"https://t.me/{username}", PRIMARY)])
            idx += 1
        elif ch.startswith("https://t.me/") or ch.startswith("t.me/"):
            link = ch if ch.startswith("http") else "https://" + ch
            rows.append([url_btn(f"📢 عضویت در کانال {idx}", link, PRIMARY)])
            idx += 1
        # آیدی عددی (مثل -100...) لینک عمومی ندارد؛ دکمه لینک نمی‌سازیم
    rows.append([ib("✅ عضو شدم", "check_join", SUCCESS)])
    return ikb(rows)


# ============================================================
#               چت پیشرفته - مراحل فیلتر
# ============================================================
def adv_gender_kb() -> InlineKeyboardMarkup:
    """مرحله ۱: انتخاب جنسیت هدف در چت پیشرفته."""
    return ikb([
        [
            ib("🙋🏻‍♀️ دختر", "adv_gender:female", DANGER),
            ib("🙋🏻‍♂️ پسر", "adv_gender:male", PRIMARY),
        ],
        [ib("🤷 فرقی نمی‌کند", "adv_gender:any", SUCCESS)],
        [ib("✖️ انصراف", "adv_cancel", DANGER)],
    ])


def adv_age_kb(prefix: str) -> InlineKeyboardMarkup:
    """
    مرحله ۲/۳: انتخاب سن (حداقل یا حداکثر).
    prefix: 'adv_minage' یا 'adv_maxage'
    """
    rows = []
    ages = [1, 10, 12, 15, 18, 20, 25, 30, 40, 99]
    line = []
    for age in ages:
        line.append(ib(f"{age} سال", f"{prefix}:{age}", PRIMARY))
        if len(line) == 5:
            rows.append(line)
            line = []
    if line:
        rows.append(line)
    rows.append([ib("✖️ انصراف", "adv_cancel", DANGER)])
    return ikb(rows)


def adv_last_seen_kb() -> InlineKeyboardMarkup:
    """مرحله ۴: فیلتر آخرین زمان حضور."""
    return ikb([
        [ib("🟢 تا ۱۰ دقیقه قبل", "adv_seen:600", SUCCESS)],
        [ib("🕐 تا ۱ ساعت قبل", "adv_seen:3600", PRIMARY)],
        [ib("📅 تا ۱ روز قبل", "adv_seen:86400", PRIMARY)],
        [ib("🗓 تا ۱ هفته قبل", "adv_seen:604800", PRIMARY)],
        [ib("♾ بی‌تفاوت", "adv_seen:0", PRIMARY)],
        [ib("✖️ انصراف", "adv_cancel", DANGER)],
    ])


def adv_order_kb() -> InlineKeyboardMarkup:
    """مرحله ۵: اولویت ترتیب نمایش."""
    return ikb([
        [ib("🟢 جدیدترین آنلاین‌ها", "adv_order:online", SUCCESS)],
        [ib("🔽 کمترین سن", "adv_order:age_asc", PRIMARY)],
        [ib("🔼 بیشترین سن", "adv_order:age_desc", PRIMARY)],
        [ib("✖️ انصراف", "adv_cancel", DANGER)],
    ])


def adv_results_kb(users: list, page: int, total_pages: int) -> InlineKeyboardMarkup:
    """لیست کاربران واجد شرایط + صفحه‌بندی."""
    rows = []
    for u in users:
        gender_icon = "🙋🏻‍♀️" if u["gender"] == "female" else "🙋🏻‍♂️"
        online_dot = "🟢" if _is_recent(u["last_active"]) else "⚪️"
        label = f"{online_dot} {gender_icon} {u['name']} · {u['age']} ساله"
        rows.append([ib(label, f"chatreq:{u['user_id']}", PRIMARY)])

    nav = []
    if page > 0:
        nav.append(ib("⬅️ قبلی", f"adv_page:{page-1}", PRIMARY))
    nav.append(ib(f"📄 {page+1}/{total_pages}", "noop", PRIMARY))
    if page < total_pages - 1:
        nav.append(ib("بعدی ➡️", f"adv_page:{page+1}", PRIMARY))
    if nav:
        rows.append(nav)

    rows.append([ib("🔄 تغییر فیلترها", "adv_restart", SUCCESS), ib("✖️ بستن", "adv_cancel", DANGER)])
    return ikb(rows)


def _is_recent(ts: int, window: int = 600) -> bool:
    import time
    return (int(time.time()) - (ts or 0)) <= window


# ============================================================
#               درخواست چت (پذیرش/رد)
# ============================================================
def chat_request_kb(from_id: int) -> InlineKeyboardMarkup:
    """دکمه‌های پذیرش یا رد درخواست چت."""
    return ikb([
        [
            ib("✅ پذیرفتن", f"acceptchat:{from_id}", SUCCESS),
            ib("❌ رد کردن", f"rejectchat:{from_id}", DANGER),
        ],
    ])


# ============================================================
#               مشاهده پروفایل پارتنر در چت
# ============================================================
def partner_profile_kb(partner_id: int) -> InlineKeyboardMarkup:
    """دکمه‌های زیر پروفایل پارتنر: درخواست دوستی، لایک و بلاک."""
    return ikb([
        [
            ib("➕ درخواست دوستی", f"friendreq:{partner_id}", SUCCESS),
            ib("❤️ لایک", f"like:{partner_id}", DANGER),
        ],
        [ib("🚫 بلاک کاربر", f"blockuser:{partner_id}", DANGER)],
    ])


# ============================================================
#               پروفایل و ویرایش
# ============================================================
def profile_menu_kb() -> InlineKeyboardMarkup:
    """منوی اصلی پروفایل و لیست‌ها (مطابق طرح کارفرما)."""
    return ikb([
        [ib("👤 نمایش / ویرایش پروفایل", "profile:show", PRIMARY)],
        [
            ib("📇 لیست دوستان", "list:friends", PRIMARY),
            ib("🎯 تاریخچه بازی", "list:history", PRIMARY),
        ],
        [
            ib("❤️ لایک‌ها", "list:likes", PRIMARY),
            ib("🚫 لیست بلاک‌ها", "list:blocks", PRIMARY),
        ],
        [ib("🔙 برگشت", "back_main", DANGER)],
    ])


def profile_edit_kb(notifications_on: bool = True, is_silent: bool = False) -> InlineKeyboardMarkup:
    """دکمه‌های ویرایش پروفایل (مطابق طرح کارفرما، شامل عکس و بیو و سایلنت)."""
    rows = [
        [
            ib("✍️ تغییر نام", "edit:name", PRIMARY),
            ib("✍️ تغییر سن", "edit:age", PRIMARY),
        ],
        [
            ib("✍️ تغییر جنسیت", "edit:gender", PRIMARY),
            ib("🖼 تغییر عکس", "edit:photo", PRIMARY),
        ],
        [ib("📝 تغییر بیو", "edit:bio", PRIMARY)],
        [
            ib("🔕 سایلنت تا نیم ساعت", "silent:1800", PRIMARY),
            ib("🔕 سایلنت تا یک ساعت", "silent:3600", PRIMARY),
        ],
        [ib("🔕 سایلنت تا سه روز", "silent:259200", PRIMARY)],
    ]
    if is_silent:
        rows.append([ib("🔔 غیرفعال کردن سایلنت", "silent:0", SUCCESS)])
    notif = "🔔 اعلان‌ها: روشن" if notifications_on else "🔕 اعلان‌ها: خاموش"
    rows.append([ib(notif, "edit:notif", SUCCESS if notifications_on else DANGER)])
    rows.append([ib("🔙 برگشت", "profile:back", DANGER)])
    return ikb(rows)


def gender_inline_kb(prefix: str = "setgender") -> InlineKeyboardMarkup:
    """انتخاب جنسیت به صورت اینلاین (برای ویرایش)."""
    return ikb([
        [
            ib("🙋🏻‍♂️ پسر", f"{prefix}:male", PRIMARY),
            ib("🙋🏻‍♀️ دختر", f"{prefix}:female", DANGER),
        ],
    ])


# ============================================================
#               دریافت سکه رایگان
# ============================================================
def free_coins_kb() -> InlineKeyboardMarkup:
    """منوی دریافت سکه رایگان (مطابق طرح کارفرما)."""
    return ikb([
        [
            ib("📝 ثبت سوال", "submit_question", PRIMARY),
            ib("💎 دعوت کاربران", "referral_link", PRIMARY),
        ],
        [ib("🎁 دریافت سکه روزانه", "daily_coin", SUCCESS)],
        [ib("📜 راهنمای سکه رایگان", "help:free_coins", PRIMARY)],
        [ib("🔙 برگشت", "back_main", DANGER)],
    ])


# ============================================================
#               بازی با دوستان
# ============================================================
def play_with_friends_kb(bot_username: str) -> InlineKeyboardMarkup:
    """
    کیبورد «بازی با دوستان».

    دکمه اصلی «🤝 دعوت دوستان» یک میانبر است که انتخاب‌گر چت تلگرام را باز می‌کند؛
    کاربر یکی از دوستانش را انتخاب می‌کند و تلگرام به‌صورت خودکار پیوی همان دوست را
    باز کرده و یوزرنیم ربات (@{bot_username}) را در کادر ورودی آن چت درج می‌کند —
    دقیقاً مثل «ارسال @{bot_username} به پیوی دوست». هیچ پیامی به خود ربات ارسال نمی‌شود.

    دکمه دوم همان حالت قبلی (انتخاب چت/گروه برای شروع کارت بازی) را نگه می‌دارد.
    """
    return ikb([
        [share_to_friend_btn(
            "🤝 دعوت دوستان به ربات",
            query="",  # خالی = فقط یوزرنیم ربات در چت دوست درج می‌شود
            allow_user_chats=True,
            allow_group_chats=True,
            style=SUCCESS,
        )],
        [switch_btn("🎮 شروع کارت بازی در یک چت / گروه", "game", PRIMARY)],
        [ib("📜 راهنمای بازی با دوستان", "help:friends", PRIMARY)],
        [ib("🔙 برگشت", "back_main", DANGER)],
    ])


# ============================================================
#               خرید سکه
# ============================================================
def buy_coins_kb(
    packages: list[tuple[int, int]], star_shop_url: str = ""
) -> InlineKeyboardMarkup:
    """
    منوی خرید سکه با پرداخت «استارز تلگرام» (⭐️).
    packages: لیستی از (تعداد سکه، قیمت بر حسب استارز).
    قیمت‌ها از تنظیمات (پنل ادمین) خوانده می‌شوند.

    star_shop_url: لینک سایت پیشنهادی برای تهیهٔ استارز (درخواست کارفرما).
      اگر مقدار داشته باشد، یک دکمهٔ لینک «🛒 تهیهٔ استارز» نمایش داده می‌شود.
    """
    from ..utils.helpers import to_persian_digits
    rows = []
    for coins, stars in packages:
        fire = " 🔥" if coins >= 4000 else ""
        label = f"💎 {to_persian_digits(coins)} سکه — ⭐️ {to_persian_digits(stars)}{fire}"
        rows.append([ib(label, f"buy:{coins}", PRIMARY)])
    # دکمهٔ لینک تهیهٔ استارز از سایت پیشنهادی (در صورت تنظیم بودن لینک)
    if star_shop_url:
        rows.append([url_btn("🛒 تهیهٔ استارز ⭐️", star_shop_url, SUCCESS)])
    rows.append([ib("🔙 برگشت", "buy_back", DANGER)])
    return ikb(rows)
