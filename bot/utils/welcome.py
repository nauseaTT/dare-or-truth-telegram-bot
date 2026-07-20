"""
ماژول پیام خوش‌آمدگویی چندرسانه‌ای و قابل کاستومایز
====================================================
این ماژول منطق ساخت و ارسال «پیام خوش‌آمد» را در یک جای واحد متمرکز می‌کند
تا هم در /start و هم در callback جوین اجباری و هم در پایان ثبت‌نام از آن استفاده شود.

پیام خوش‌آمد می‌تواند یکی از انواع زیر باشد (کلید تنظیم `welcome_type`):
  text        → فقط متن
  photo       → عکس + کپشن
  video       → ویدیو + کپشن
  animation   → GIF/انیمیشن + کپشن
  voice       → پیام صوتی (ویس) + کپشن
  audio       → فایل موسیقی/صوتی + کپشن
  video_note  → ویدیو-نوت (پیام گرد)
  sticker     → استیکر
  document    → فایل/سند + کپشن

کاستومایز بیشتر:
  welcome_caption      → کپشن رسانه (اگر خالی باشد از welcome_text یا متن پیش‌فرض استفاده می‌شود)
  welcome_buttons      → دکمه‌های شیشه‌ای دلخواه لینک‌دار (هر خط: «عنوان | لینک»)
  welcome_show_menu    → نمایش کیبورد Reply منوی اصلی زیر پیام (1/0)

تمام تنظیمات در جدول `settings` ذخیره می‌شوند؛ بنابراین افزودن این قابلیت هیچ
داده‌ای را حذف نمی‌کند و صرفاً چند کلید جدید (با مقدار پیش‌فرض) اضافه می‌کند.

Developed by nauseatt
"""

from __future__ import annotations

import logging

from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton

from ..database import get_setting
from ..keyboards.reply import main_menu_kb
from ..config import BOT_NAME

logger = logging.getLogger(__name__)

# انواع رسانه‌ی مجاز برای پیام خوش‌آمد
MEDIA_TYPES = (
    "text",
    "photo",
    "video",
    "animation",
    "voice",
    "audio",
    "video_note",
    "sticker",
    "document",
)

# برچسب فارسی هر نوع (برای نمایش در پنل ادمین)
TYPE_LABELS = {
    "text": "📝 متن",
    "photo": "🖼 عکس",
    "video": "🎬 ویدیو",
    "animation": "🎞 گیف/انیمیشن",
    "voice": "🎤 ویس (پیام صوتی)",
    "audio": "🎵 موسیقی/فایل صوتی",
    "video_note": "⭕️ ویدیو-نوت (پیام گرد)",
    "sticker": "🌟 استیکر",
    "document": "📎 فایل/سند",
}

# انواعی که کپشن (caption) می‌پذیرند
CAPTIONABLE = {"photo", "video", "animation", "audio", "document"}


def default_welcome(name: str) -> str:
    """متن خوش‌آمد پیش‌فرض و حرفه‌ای."""
    return (
        f"🎉 <b>خوش آمدی {name} عزیز!</b>\n\n"
        f"به ربات <b>«{BOT_NAME}»</b> خوش اومدی 🌹\n\n"
        "در اینجا می‌تونی:\n"
        "🎲 با افراد ناشناس به‌صورت امن چت کنی\n"
        "🚀 با فیلترهای پیشرفته حریف دلخواهت رو پیدا کنی\n"
        "🎳 بازی جرأت یا حقیقت گروهی راه بندازی\n"
        "🏆 امتیاز جمع کنی و جزو کاربران برتر بشی\n\n"
        "👇 از منوی زیر شروع کن:"
    )


def _apply_name(text: str, name: str) -> str:
    """جایگزینی متغیر {name} در متن دلخواه ادمین."""
    return text.replace("{name}", name)


def parse_welcome_buttons(raw: str) -> InlineKeyboardMarkup | None:
    """
    تبدیل متن دکمه‌های دلخواه ادمین به کیبورد اینلاین.

    فرمت ورودی (هر دکمه در یک خط):
        عنوان دکمه | https://example.com
    برای قرار دادن دو دکمه در یک ردیف، آن‌ها را با «&&» جدا کنید:
        عنوان۱ | لینک۱ && عنوان۲ | لینک۲
    """
    raw = (raw or "").strip()
    if not raw:
        return None
    rows: list[list[InlineKeyboardButton]] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        row: list[InlineKeyboardButton] = []
        for cell in line.split("&&"):
            if "|" not in cell:
                continue
            title, _, link = cell.partition("|")
            title, link = title.strip(), link.strip()
            if not title or not link:
                continue
            # نرمال‌سازی لینک: http(s)/tg:// را همان‌طور می‌پذیریم؛
            # @username → لینک t.me؛ t.me/... یا دامنهٔ ساده → پیشوند https اضافه می‌شود.
            if link.startswith(("http://", "https://", "tg://")):
                pass
            elif link.startswith("@"):
                link = f"https://t.me/{link.lstrip('@')}"
            elif link.startswith("t.me/"):
                link = "https://" + link
            elif "." in link and " " not in link:
                # دامنهٔ ساده مثل site.com → https://site.com
                link = "https://" + link
            else:
                continue
            try:
                row.append(InlineKeyboardButton(text=title, url=link, style="primary"))
            except Exception:
                continue
        if row:
            rows.append(row)
    if not rows:
        return None
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def send_welcome(message: Message, name: str) -> None:
    """
    ارسال پیام خوش‌آمد بر اساس تنظیمات ادمین.

    این تابع تمام حالت‌ها را مدیریت می‌کند و در صورت هر خطا (مثلاً file_id
    نامعتبر) به‌صورت امن به پیام متنی پیش‌فرض بازمی‌گردد تا کاربر همیشه چیزی
    ببیند.
    """
    wtype = (await get_setting("welcome_type", "text")).strip().lower()
    if wtype not in MEDIA_TYPES:
        wtype = "text"

    media_id = (await get_setting("welcome_media_id", "")).strip()
    caption_raw = await get_setting("welcome_caption", "")
    legacy_text = await get_setting("welcome_text", "")
    show_menu = (await get_setting("welcome_show_menu", "1")).strip() != "0"
    buttons_raw = await get_setting("welcome_buttons", "")

    # انتخاب متن/کپشن: اولویت با welcome_caption، سپس welcome_text قدیمی، سپس پیش‌فرض
    body = caption_raw.strip() or legacy_text.strip()
    text = _apply_name(body, name) if body else default_welcome(name)

    inline_kb = parse_welcome_buttons(buttons_raw)
    reply_kb = main_menu_kb() if show_menu else None

    # اگر نوع متنی است یا رسانه‌ای تنظیم نشده → پیام متنی
    if wtype == "text" or not media_id:
        await message.answer(
            text,
            reply_markup=inline_kb if inline_kb else reply_kb,
        )
        # اگر دکمه اینلاین داشتیم ولی منوی reply هم لازم بود، جدا بفرست
        if inline_kb and reply_kb:
            await message.answer("👇 از منوی زیر استفاده کن:", reply_markup=reply_kb)
        return

    # کپشن فقط برای انواعی که پشتیبانی می‌کنند
    caption = text if wtype in CAPTIONABLE else None

    try:
        await _dispatch_media(message, wtype, media_id, caption, inline_kb)
    except Exception as exc:  # file_id نامعتبر یا خطای شبکه
        logger.warning("ارسال رسانهٔ خوش‌آمد ناموفق بود (%s): %s", wtype, exc)
        await message.answer(text, reply_markup=inline_kb if inline_kb else reply_kb)
        return

    # برای انواع بدون کپشن (voice/video_note/sticker) متن را جداگانه می‌فرستیم
    if wtype not in CAPTIONABLE and body:
        await message.answer(text)

    # نمایش منوی اصلی (کیبورد Reply) در پیامی جدا اگر لازم بود
    if reply_kb:
        await message.answer("👇 از منوی زیر استفاده کن:", reply_markup=reply_kb)


async def _dispatch_media(
    message: Message,
    wtype: str,
    media_id: str,
    caption: str | None,
    inline_kb: InlineKeyboardMarkup | None,
) -> None:
    """ارسال رسانه بر اساس نوع آن."""
    if wtype == "photo":
        await message.answer_photo(media_id, caption=caption, reply_markup=inline_kb)
    elif wtype == "video":
        await message.answer_video(media_id, caption=caption, reply_markup=inline_kb)
    elif wtype == "animation":
        await message.answer_animation(media_id, caption=caption, reply_markup=inline_kb)
    elif wtype == "voice":
        await message.answer_voice(media_id, reply_markup=inline_kb)
    elif wtype == "audio":
        await message.answer_audio(media_id, caption=caption, reply_markup=inline_kb)
    elif wtype == "video_note":
        await message.answer_video_note(media_id, reply_markup=inline_kb)
    elif wtype == "sticker":
        await message.answer_sticker(media_id, reply_markup=inline_kb)
    elif wtype == "document":
        await message.answer_document(media_id, caption=caption, reply_markup=inline_kb)
    else:
        raise ValueError(f"unknown welcome type: {wtype}")


def extract_media(message: Message) -> tuple[str, str] | None:
    """
    از یک پیام ورودی (که ادمین به‌عنوان نمونهٔ خوش‌آمد فرستاده) نوع و file_id را
    استخراج می‌کند. اگر پیام رسانه نداشت، None برمی‌گرداند.
    """
    if message.photo:
        return "photo", message.photo[-1].file_id
    if message.video:
        return "video", message.video.file_id
    if message.animation:
        return "animation", message.animation.file_id
    if message.voice:
        return "voice", message.voice.file_id
    if message.audio:
        return "audio", message.audio.file_id
    if message.video_note:
        return "video_note", message.video_note.file_id
    if message.sticker:
        return "sticker", message.sticker.file_id
    if message.document:
        return "document", message.document.file_id
    return None
