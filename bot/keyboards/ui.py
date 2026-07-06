"""
ماژول کمکی رابط کاربری (UI Kit)
================================
این ماژول توابع کمکی برای ساخت دکمه‌های رنگی (Telegram Bot API 9.4+) فراهم می‌کند.

استایل‌های پشتیبانی‌شده توسط تلگرام (فیلد style):
  - "primary" : آبی  (اقدام اصلی / ناوبری)
  - "success" : سبز  (تایید / موفقیت / شروع / مثبت)
  - "danger"  : قرمز (لغو / حذف / هشدار / منفی)

قانون پروژه:
  هیچ دکمه‌ای نباید بدون رنگ باشد. اگر استایلی پاس داده نشود،
  به‌صورت پیش‌فرض «primary» (آبی) اعمال می‌شود تا الگوی رنگی یکدست
  در سراسر ربات حفظ گردد.

سازگاری به عقب: اگر کلاینت کاربر نسخه قدیمی باشد، فیلد style نادیده
گرفته می‌شود و دکمه به‌صورت عادی نمایش داده می‌شود.

Developed by nauseatt
"""

from aiogram.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ReplyKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardRemove,
    SwitchInlineQueryChosenChat,
)

# ---- ثابت‌های استایل برای خوانایی بهتر ----
PRIMARY = "primary"  # آبی
SUCCESS = "success"  # سبز
DANGER = "danger"    # قرمز
# توجه: NEUTRAL حذف شد. طبق قانون پروژه هیچ دکمه‌ای بی‌رنگ نیست.


def _normalize_style(style: str | None) -> str:
    """تضمین می‌کند هر دکمه حتماً یک رنگ معتبر داشته باشد (پیش‌فرض: آبی)."""
    if style in (PRIMARY, SUCCESS, DANGER):
        return style
    return PRIMARY


# ============================================================
#               دکمه‌های اینلاین (شیشه‌ای) رنگی
# ============================================================
def ib(text: str, data: str, style: str | None = None) -> InlineKeyboardButton:
    """ساخت دکمه اینلاین رنگی با callback_data."""
    return InlineKeyboardButton(text=text, callback_data=data, style=_normalize_style(style))


def url_btn(text: str, url: str, style: str | None = None) -> InlineKeyboardButton:
    """ساخت دکمه اینلاین رنگی با لینک."""
    return InlineKeyboardButton(text=text, url=url, style=_normalize_style(style))


def switch_btn(text: str, query: str = "", style: str | None = None) -> InlineKeyboardButton:
    """
    دکمه‌ای که پنجره انتخاب چت تلگرام را باز می‌کند تا کاربر بتواند بازی را
    در یک گپ یا چت خصوصی دلخواه شروع کند (switch_inline_query).
    """
    return InlineKeyboardButton(
        text=text, switch_inline_query=query, style=_normalize_style(style)
    )


def switch_current_btn(text: str, query: str = "", style: str | None = None) -> InlineKeyboardButton:
    """دکمه‌ای که اینلاین را در همان چت جاری فعال می‌کند."""
    return InlineKeyboardButton(
        text=text, switch_inline_query_current_chat=query, style=_normalize_style(style)
    )


def share_to_friend_btn(
    text: str,
    query: str = "",
    *,
    allow_user_chats: bool = True,
    allow_group_chats: bool = True,
    style: str | None = None,
) -> InlineKeyboardButton:
    """
    دکمه‌ای که «انتخاب‌گر چت تلگرام» را باز می‌کند تا کاربر یک «چت خصوصی دوست»
    (یا گروه) را انتخاب کند؛ سپس تلگرام آن چت را باز کرده و یوزرنیم ربات را
    به‌همراه query در کادر ورودی همان چت درج می‌کند.

    این دقیقاً قابلیت «میانبر ارسال @BotUsername به پیوی دوستان» است و هیچ
    پیامی به خود ربات ارسال نمی‌شود (switch_inline_query_chosen_chat).
    منبع رسمی:
      https://core.telegram.org/bots/api#switchinlinequerychosenchat
    """
    return InlineKeyboardButton(
        text=text,
        switch_inline_query_chosen_chat=SwitchInlineQueryChosenChat(
            query=query,
            allow_user_chats=allow_user_chats,
            allow_bot_chats=False,
            allow_group_chats=allow_group_chats,
            allow_channel_chats=False,
        ),
        style=_normalize_style(style),
    )


def ikb(rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    """ساخت کیبورد اینلاین از ردیف‌های دکمه."""
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ============================================================
#               دکمه‌های Reply (پایین صفحه) رنگی
# ============================================================
def rb(text: str, style: str | None = None) -> KeyboardButton:
    """ساخت دکمه Reply رنگی."""
    return KeyboardButton(text=text, style=_normalize_style(style))


def rkb(rows: list[list[KeyboardButton]], placeholder: str | None = None) -> ReplyKeyboardMarkup:
    """ساخت کیبورد Reply از ردیف‌های دکمه."""
    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
        input_field_placeholder=placeholder,
    )


# حذف کیبورد
remove_kb = ReplyKeyboardRemove()
