"""
هندلر پنل مدیریت پیشرفته
=========================
سناریوها:
  1) دستور /admin (فقط برای ادمین‌ها)
  2) آمار کامل و حرفه‌ای (کاربران، آنلاین، جنسیت، سکه، چت‌ها...)
  3) ارسال همگانی و فوروارد همگانی
  4) جوین اجباری (فعال/غیرفعال + کانال‌های اسپانسر)
  5) قیمت‌گذاری بسته‌های سکه
  6) تنظیمات عمومی (متن خوش‌آمد، پشتیبانی، پاداش‌ها)
  7) مدیریت کاربر (بلاک، تغییر سکه با آیدی عددی)
  8) تایید/رد سوالات کاربران + افزودن سوال توسط ادمین
"""

import asyncio
from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from ..database import (
    count_users, count_online_users, count_active_rooms, count_queue,
    count_questions, get_all_user_ids, get_user, update_user, add_coins,
    set_setting, get_setting, get_pending_questions, approve_question,
    reject_question, count_users_today, count_registered, count_banned,
    sum_coins, count_pending_questions, get_gender_stats, add_question,
)
from ..states.states import AdminStates
from ..keyboards.admin import (
    admin_panel_kb, admin_settings_kb, manage_user_kb, pending_question_kb,
    join_settings_kb, price_settings_kb, add_question_type_kb, add_question_cat_kb,
    welcome_menu_kb, welcome_type_kb,
)
from ..keyboards.ui import ikb, ib, PRIMARY, SUCCESS, DANGER
from ..config import ADMIN_IDS, COIN_PACKAGES, DEFAULT_SETTINGS
from ..utils.helpers import (
    to_persian_digits, safe_edit_text, safe_answer_cb, fire_and_forget,
)
from ..utils.join_check import is_force_join_enabled
from ..utils.welcome import (
    send_welcome, extract_media, parse_welcome_buttons,
    TYPE_LABELS, MEDIA_TYPES, CAPTIONABLE,
)

router = Router()


def is_admin(user_id: int) -> bool:
    """بررسی ادمین بودن کاربر."""
    return user_id in ADMIN_IDS


def _panel_caption() -> str:
    return (
        "🛠 <b>پنل مدیریت حرفه‌ای</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "به پنل مدیریت خوش آمدید. یکی از گزینه‌های زیر را انتخاب کنید 👇"
    )


async def _panel_kb():
    pending = await count_pending_questions()
    return admin_panel_kb(pending)


# ============================================================
#                     ورود به پنل
# ============================================================
@router.message(Command("admin"))
async def admin_panel(message: Message):
    """نمایش پنل مدیریت (فقط ادمین)."""
    if not is_admin(message.from_user.id):
        return
    await message.answer(_panel_caption(), reply_markup=await _panel_kb())


@router.callback_query(F.data == "admin:back")
async def admin_back(call: CallbackQuery, state: FSMContext):
    """بازگشت به منوی اصلی پنل."""
    if not is_admin(call.from_user.id):
        return
    await safe_answer_cb(call)            # ۱) فوری تأیید کن
    await state.clear()
    await safe_edit_text(call, _panel_caption(), reply_markup=await _panel_kb())


# ============================================================
#                     آمار پیشرفته
# ============================================================
@router.callback_query(F.data == "admin:stats")
async def admin_stats(call: CallbackQuery):
    """نمایش آمار کامل و حرفه‌ای ربات."""
    if not is_admin(call.from_user.id):
        return
    # ۱) فوری تأیید کن تا کلیک کاربر منتظر کوئری‌های سنگین نماند.
    await safe_answer_cb(call)

    async def _build_and_show():
        # ۲) همه‌ی کوئری‌های مستقل را به‌صورت موازی اجرا کن (به‌جای پشت‌سرهم).
        #    با WAL این‌ها واقعاً همزمان اجرا می‌شوند و سرعت چند برابر می‌شود.
        (
            total, registered, today, online, banned, rooms,
            queue, questions, pending, coins, gender,
        ) = await asyncio.gather(
            count_users(),
            count_registered(),
            count_users_today(),
            count_online_users(),
            count_banned(),
            count_active_rooms(),
            count_queue(),
            count_questions(),
            count_pending_questions(),
            sum_coins(),
            get_gender_stats(),
        )
        male, female = gender

        text = (
            "📊 <b>آمار و گزارش کامل ربات</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "👥 <b>کاربران</b>\n"
            f"   • کل: <b>{to_persian_digits(total)}</b>\n"
            f"   • ثبت‌نام کامل: <b>{to_persian_digits(registered)}</b>\n"
            f"   • جدید امروز: <b>{to_persian_digits(today)}</b>\n"
            f"   • مسدود: <b>{to_persian_digits(banned)}</b>\n\n"
            "⚧ <b>جنسیت</b>\n"
            f"   • پسر 🙋🏻‍♂️: <b>{to_persian_digits(male)}</b>\n"
            f"   • دختر 🙋🏻‍♀️: <b>{to_persian_digits(female)}</b>\n\n"
            "💬 <b>فعالیت</b>\n"
            f"   • آنلاین (۱۰ دقیقه اخیر): <b>{to_persian_digits(online)}</b>\n"
            f"   • چت‌های فعال: <b>{to_persian_digits(rooms)}</b>\n"
            f"   • در صف انتظار: <b>{to_persian_digits(queue)}</b>\n\n"
            "🎯 <b>محتوا و اقتصاد</b>\n"
            f"   • سوالات تایید‌شده: <b>{to_persian_digits(questions)}</b>\n"
            f"   • سوالات در انتظار: <b>{to_persian_digits(pending)}</b>\n"
            f"   • کل سکه در گردش: <b>{to_persian_digits(coins)}</b>"
        )
        await safe_edit_text(call, text, reply_markup=await _panel_kb())

    # ۳) ساخت آمار را به پس‌زمینه بسپار تا هندلر فوراً برگردد.
    fire_and_forget(_build_and_show())


# ============================================================
#                     ارسال همگانی
# ============================================================
@router.callback_query(F.data == "admin:broadcast")
async def admin_broadcast_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    await call.message.answer("📢 پیام مورد نظر برای ارسال همگانی را بفرستید:")
    await state.set_state(AdminStates.broadcast)
    await call.answer()


@router.message(AdminStates.broadcast)
async def admin_broadcast_send(message: Message, state: FSMContext, bot: Bot):
    """ارسال پیام به همه کاربران."""
    if not is_admin(message.from_user.id):
        return
    await state.clear()
    user_ids = await get_all_user_ids()
    sent, failed = 0, 0
    status_msg = await message.answer(f"⏳ در حال ارسال به {to_persian_digits(len(user_ids))} کاربر...")

    for uid in user_ids:
        try:
            await bot.copy_message(uid, message.chat.id, message.message_id)
            sent += 1
        except Exception:
            failed += 1
        if (sent + failed) % 25 == 0:
            await asyncio.sleep(1)  # جلوگیری از محدودیت تلگرام

    await status_msg.edit_text(
        f"✅ ارسال همگانی تمام شد.\n\n"
        f"موفق: {to_persian_digits(sent)}\nناموفق: {to_persian_digits(failed)}"
    )


# ============================================================
#                     فوروارد همگانی
# ============================================================
@router.callback_query(F.data == "admin:forward")
async def admin_forward_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    await call.message.answer("📬 پیامی که می‌خواهید فوروارد همگانی شود را بفرستید:")
    await state.set_state(AdminStates.forward_broadcast)
    await call.answer()


@router.message(AdminStates.forward_broadcast)
async def admin_forward_send(message: Message, state: FSMContext, bot: Bot):
    """فوروارد پیام به همه کاربران (با حفظ منبع)."""
    if not is_admin(message.from_user.id):
        return
    await state.clear()
    user_ids = await get_all_user_ids()
    sent, failed = 0, 0
    status_msg = await message.answer(f"⏳ در حال فوروارد به {to_persian_digits(len(user_ids))} کاربر...")

    for uid in user_ids:
        try:
            await bot.forward_message(uid, message.chat.id, message.message_id)
            sent += 1
        except Exception:
            failed += 1
        if (sent + failed) % 25 == 0:
            await asyncio.sleep(1)

    await status_msg.edit_text(
        f"✅ فوروارد همگانی تمام شد.\n\nموفق: {to_persian_digits(sent)}\nناموفق: {to_persian_digits(failed)}"
    )


# ============================================================
#                     جوین اجباری
# ============================================================
@router.callback_query(F.data == "admin:join_settings")
async def admin_join_settings(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    enabled = await is_force_join_enabled()
    channels = await get_setting("sponsor_channels", "")
    status = "🟢 فعال" if enabled else "🔴 غیرفعال"
    text = (
        "🔒 <b>تنظیمات جوین اجباری</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"وضعیت قفل: <b>{status}</b>\n"
        f"📢 کانال‌های اسپانسر:\n<code>{channels or 'تنظیم نشده'}</code>\n\n"
        "<i>با فعال‌سازی، کاربران قبل از استفاده باید در کانال‌ها عضو شوند.</i>"
    )
    await safe_answer_cb(call)
    await safe_edit_text(call, text, reply_markup=join_settings_kb(enabled))


@router.callback_query(F.data == "admin:toggle_join")
async def admin_toggle_join(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    enabled = await is_force_join_enabled()
    new_val = "0" if enabled else "1"
    await set_setting("force_join_enabled", new_val)
    new_enabled = not enabled
    status = "🟢 فعال شد" if new_enabled else "🔴 غیرفعال شد"
    channels = await get_setting("sponsor_channels", "")
    text = (
        "🔒 <b>تنظیمات جوین اجباری</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"وضعیت قفل: <b>{status}</b>\n"
        f"📢 کانال‌های اسپانسر:\n<code>{channels or 'تنظیم نشده'}</code>"
    )
    await call.answer(f"قفل عضویت {status}", show_alert=True)
    await safe_edit_text(call, text, reply_markup=join_settings_kb(new_enabled))


@router.callback_query(F.data == "admin:set_sponsor")
async def admin_set_sponsor_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    await call.message.answer(
        "📢 یوزرنیم کانال‌های اسپانسر را با کاما جدا کنید:\n"
        "مثال: <code>@channel1,@channel2</code>\n\n"
        "<i>برای حذف کانال‌ها، عبارت 'none' بفرستید.</i>"
    )
    await state.set_state(AdminStates.set_sponsor)
    await call.answer()


@router.message(AdminStates.set_sponsor)
async def admin_set_sponsor_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    value = message.text.strip()
    if value.lower() in ("none", "-", "خالی"):
        value = ""
    await set_setting("sponsor_channels", value)
    await state.clear()
    await message.answer(
        f"✅ کانال‌های اسپانسر ذخیره شد:\n<code>{value or 'حذف شد'}</code>",
        reply_markup=ikb([[ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)]]),
    )


# ------------------------------------------------------------
#   افزودن کانال با ریپلای/فوروارد پیام کانال یا آیدی عددی
# ------------------------------------------------------------
def _extract_channel_id(message: Message):
    """استخراج آیدی عددی کانال از پیام فورواردشده/ریپلای‌شده یا متن عددی.

    اولویت:
      1) پیامی که ادمین فوروارد کرده (forward_origin.chat یا forward_from_chat)
      2) پیامی که ادمین به آن ریپلای کرده و خودش فورواردِ کانال است
      3) متن عددی که ادمین تایپ کرده (مثل -1001234567890)
    خروجی: (channel_id:str|None, title:str|None)
    """
    candidates = [message]
    if message.reply_to_message:
        candidates.append(message.reply_to_message)

    for msg in candidates:
        # aiogram 3.x: forward_origin
        origin = getattr(msg, "forward_origin", None)
        if origin is not None:
            chat = getattr(origin, "chat", None)
            if chat is not None and getattr(chat, "type", None) == "channel":
                return str(chat.id), (chat.title or getattr(chat, "username", None))
        # سازگاری با نسخه‌های قدیمی‌تر
        fwd_chat = getattr(msg, "forward_from_chat", None)
        if fwd_chat is not None and getattr(fwd_chat, "type", None) == "channel":
            return str(fwd_chat.id), (fwd_chat.title or getattr(fwd_chat, "username", None))

    # متن عددی
    if message.text:
        txt = message.text.strip()
        norm = txt.lstrip("-")
        if norm.isdigit():
            return txt, None
    return None, None


@router.callback_query(F.data == "admin:add_sponsor_fwd")
async def admin_add_sponsor_fwd_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    current = await get_setting("sponsor_channels", "")
    await call.message.answer(
        "➕ <b>افزودن کانال جوین اجباری</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "یکی از روش‌های زیر را انجام دهید:\n"
        "🔹 یک پیام از کانال را به اینجا <b>فوروارد</b> کنید\n"
        "🔹 یا <b>ریپلای</b> روی یک پیام فوروارد‌شده از کانال بزنید\n"
        "🔹 یا <b>آیدی عددی</b> کانال را ارسال کنید (مثال: <code>-1001234567890</code>)\n\n"
        f"📢 کانال‌های فعلی:\n<code>{current or 'تنظیم نشده'}</code>\n\n"
        "<i>برای استفاده از آیدی عددی، ربات باید ادمین آن کانال باشد.</i>"
    )
    await state.set_state(AdminStates.add_sponsor_fwd)
    await call.answer()


@router.message(AdminStates.add_sponsor_fwd)
async def admin_add_sponsor_fwd_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    channel_id, title = _extract_channel_id(message)
    if not channel_id:
        await message.answer(
            "⚠️ نتوانستم آیدی کانال را پیدا کنم.\n"
            "لطفاً یک پیام از کانال فوروارد کنید یا آیدی عددی معتبر بفرستید."
        )
        return

    current = (await get_setting("sponsor_channels", "")).strip()
    existing = [c.strip() for c in current.split(",") if c.strip()]
    if channel_id in existing:
        await state.clear()
        await message.answer(
            "ℹ️ این کانال قبلاً اضافه شده بود.",
            reply_markup=ikb([[ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)]]),
        )
        return

    existing.append(channel_id)
    new_value = ",".join(existing)
    await set_setting("sponsor_channels", new_value)
    await state.clear()
    label = f" (<b>{title}</b>)" if title else ""
    await message.answer(
        f"✅ کانال با موفقیت اضافه شد{label}:\n<code>{channel_id}</code>\n\n"
        f"📢 لیست کامل:\n<code>{new_value}</code>",
        reply_markup=ikb([[ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)]]),
    )


@router.callback_query(F.data == "admin:clear_sponsor")
async def admin_clear_sponsor(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    await set_setting("sponsor_channels", "")
    await call.answer("همه کانال‌ها پاک شدند ✅", show_alert=True)
    enabled = await is_force_join_enabled()
    text = (
        "🔒 <b>تنظیمات جوین اجباری</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"وضعیت قفل: <b>{'🟢 فعال' if enabled else '🔴 غیرفعال'}</b>\n"
        "📢 کانال‌های اسپانسر:\n<code>تنظیم نشده</code>"
    )
    await safe_edit_text(call, text, reply_markup=join_settings_kb(enabled))


# ============================================================
#                     قیمت‌گذاری بسته‌های سکه
# ============================================================
@router.callback_query(F.data == "admin:price_settings")
async def admin_price_settings(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    lines = []
    for coins, _toman_key, star_key in COIN_PACKAGES:
        stars = await get_setting(star_key, "0")
        lines.append(f"💎 {to_persian_digits(coins)} سکه → ⭐️ {to_persian_digits(stars)} استارز")
    text = (
        "💎 <b>قیمت‌گذاری بسته‌های سکه (استارز ⭐️)</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        + "\n".join(lines)
        + "\n\nبرای ویرایش قیمت استارز هر بسته، روی آن کلیک کنید 👇"
    )
    await safe_answer_cb(call)
    await safe_edit_text(call, text, reply_markup=price_settings_kb(COIN_PACKAGES))


@router.callback_query(F.data.startswith("admin:set_price:"))
async def admin_set_price_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    amount = call.data.split(":")[2]
    await state.update_data(price_key=f"star_price_{amount}", amount=amount)
    await call.message.answer(
        f"⭐️ قیمت جدید بسته {to_persian_digits(amount)} سکه را بر حسب «استارز تلگرام» وارد کنید:"
    )
    await state.set_state(AdminStates.set_price)
    await call.answer()


@router.message(AdminStates.set_price)
async def admin_set_price_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    if not message.text.isdigit():
        await message.answer("⚠️ لطفاً فقط عدد وارد کنید.")
        return
    data = await state.get_data()
    await set_setting(data["price_key"], message.text.strip())
    await state.clear()
    await message.answer(
        f"✅ قیمت بسته {to_persian_digits(data['amount'])} سکه به‌روزرسانی شد.",
        reply_markup=ikb([[ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)]]),
    )


# ============================================================
#                     تنظیمات عمومی
# ============================================================
@router.callback_query(F.data == "admin:settings")
async def admin_settings(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    welcome = await get_setting("welcome_text", "")
    support = await get_setting("support_username", "@Support")
    daily = await get_setting("daily_coin_reward", "5")
    referral = await get_setting("referral_coin_reward", "4")
    star_shop = await get_setting("star_shop_url", "")
    text = (
        "⚙️ <b>تنظیمات عمومی</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"✍️ متن خوش‌آمد: <i>{(welcome[:40] + '...') if welcome else 'پیش‌فرض'}</i>\n"
        f"☎️ پشتیبانی: <code>{support}</code>\n"
        f"🎁 پاداش روزانه: {to_persian_digits(daily)} سکه\n"
        f"👥 پاداش دعوت: {to_persian_digits(referral)} سکه\n"
        f"🛒 لینک تهیهٔ استارز: <code>{star_shop or 'تنظیم نشده'}</code>"
    )
    await safe_answer_cb(call)
    await safe_edit_text(call, text, reply_markup=admin_settings_kb())


# ============================================================
#           مدیریت پیام خوش‌آمد (چندرسانه‌ای + کاستوم)
# ============================================================
async def _welcome_menu_text() -> str:
    """متن نمایشی وضعیت فعلی پیام خوش‌آمد."""
    wtype = (await get_setting("welcome_type", "text")).strip().lower()
    if wtype not in MEDIA_TYPES:
        wtype = "text"
    media_id = (await get_setting("welcome_media_id", "")).strip()
    caption = (await get_setting("welcome_caption", "")).strip()
    legacy = (await get_setting("welcome_text", "")).strip()
    buttons = (await get_setting("welcome_buttons", "")).strip()
    show_menu = (await get_setting("welcome_show_menu", "1")).strip() != "0"

    body = caption or legacy
    body_preview = (body[:50] + "…") if len(body) > 50 else (body or "پیش‌فرض")
    n_buttons = len([l for l in buttons.splitlines() if "|" in l]) if buttons else 0
    media_state = "✅ تنظیم‌شده" if (wtype != "text" and media_id) else "—"

    return (
        "💌 <b>مدیریت پیام خوش‌آمد</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🎨 نوع پیام: <b>{TYPE_LABELS.get(wtype, wtype)}</b>\n"
        f"📁 رسانه: {media_state}\n"
        f"✍️ متن/کپشن: <i>{body_preview}</i>\n"
        f"🔘 دکمه‌های دلخواه: <b>{to_persian_digits(n_buttons)}</b> دکمه\n"
        f"📋 نمایش منوی اصلی: {'🟢 بله' if show_menu else '🔴 خیر'}\n\n"
        "برای هر بخش از دکمه‌های زیر استفاده کنید 👇"
    )


@router.callback_query(F.data == "admin:welcome_menu")
async def admin_welcome_menu(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    await state.clear()
    show_menu = (await get_setting("welcome_show_menu", "1")).strip() != "0"
    await safe_answer_cb(call)
    await safe_edit_text(call, await _welcome_menu_text(), reply_markup=welcome_menu_kb(show_menu))


# ---------- انتخاب نوع پیام ----------
@router.callback_query(F.data == "admin:welcome_type")
async def admin_welcome_type(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    await safe_answer_cb(call)
    await safe_edit_text(
        call,
        "🎨 <b>نوع پیام خوش‌آمد را انتخاب کنید:</b>\n\n"
        "پس از انتخاب یک نوع رسانه‌ای، ربات از شما می‌خواهد فایل نمونه را بفرستید.",
        reply_markup=welcome_type_kb(),
    )


@router.callback_query(F.data.startswith("admin:wtype:"))
async def admin_welcome_set_type(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    wtype = call.data.split(":", 2)[2]
    if wtype not in MEDIA_TYPES:
        await safe_answer_cb(call, "نوع نامعتبر!", show_alert=True)
        return

    if wtype == "text":
        # نوع متنی: رسانه پاک می‌شود و مستقیم ذخیره
        await set_setting("welcome_type", "text")
        await set_setting("welcome_media_id", "")
        await safe_answer_cb(call, "✅ نوع پیام روی «متن» تنظیم شد.")
        show_menu = (await get_setting("welcome_show_menu", "1")).strip() != "0"
        await safe_edit_text(call, await _welcome_menu_text(), reply_markup=welcome_menu_kb(show_menu))
        return

    # انواع رسانه‌ای: منتظر دریافت فایل می‌مانیم
    await state.update_data(pending_wtype=wtype)
    await state.set_state(AdminStates.set_welcome_media)
    label = TYPE_LABELS.get(wtype, wtype)
    await safe_answer_cb(call)
    await call.message.answer(
        f"📤 لطفاً یک <b>{label}</b> بفرستید تا به‌عنوان پیام خوش‌آمد ذخیره شود.\n\n"
        "<i>همان فایلی که اینجا می‌فرستید، عیناً به کاربران نمایش داده می‌شود.</i>"
    )


@router.message(AdminStates.set_welcome_media)
async def admin_welcome_media_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    data = await state.get_data()
    expected = data.get("pending_wtype", "")
    extracted = extract_media(message)
    if extracted is None:
        await message.answer("⚠️ پیام ارسالی رسانه ندارد. لطفاً یک فایل معتبر بفرستید.")
        return
    got_type, file_id = extracted
    # اگر ادمین نوع دیگری فرستاد، همان نوع واقعی فایل را می‌پذیریم (انعطاف‌پذیر)
    final_type = got_type
    await set_setting("welcome_type", final_type)
    await set_setting("welcome_media_id", file_id)
    # اگر کپشنی همراه فایل بود، آن را هم به‌عنوان کپشن ذخیره کن
    if message.caption:
        await set_setting("welcome_caption", message.caption)
    await state.clear()
    note = ""
    if expected and expected != got_type:
        note = f"\n<i>(نوع فایل ارسالی «{TYPE_LABELS.get(got_type, got_type)}» تشخیص داده شد.)</i>"
    await message.answer(
        f"✅ رسانهٔ خوش‌آمد از نوع <b>{TYPE_LABELS.get(final_type, final_type)}</b> ذخیره شد.{note}",
        reply_markup=ikb([
            [ib("👁 پیش‌نمایش", "admin:welcome_preview", SUCCESS)],
            [ib("🔙 بازگشت", "admin:welcome_menu", PRIMARY)],
        ]),
    )


# ---------- ویرایش متن/کپشن ----------
@router.callback_query(F.data == "admin:set_welcome_caption")
async def admin_set_welcome_caption_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    await call.message.answer(
        "✍️ <b>متن/کپشن پیام خوش‌آمد را بفرستید.</b>\n\n"
        "• برای درج نام کاربر از <code>{name}</code> استفاده کنید.\n"
        "• برای پاک کردن و بازگشت به متن پیش‌فرض، کلمهٔ <b>حذف</b> را بفرستید.\n"
        "• برای انواع ویس/ویدیو-نوت/استیکر این متن به‌صورت پیام جدا ارسال می‌شود."
    )
    await state.set_state(AdminStates.set_welcome_caption)
    await call.answer()


@router.message(AdminStates.set_welcome_caption)
async def admin_set_welcome_caption_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    val = (message.text or "").strip()
    if val in ("حذف", "خالی", "-"):
        await set_setting("welcome_caption", "")
        await set_setting("welcome_text", "")
        msg = "✅ متن پاک شد؛ متن پیش‌فرض استفاده خواهد شد."
    else:
        await set_setting("welcome_caption", message.text)
        # همگام‌سازی با کلید قدیمی برای سازگاری
        await set_setting("welcome_text", message.text)
        msg = "✅ متن/کپشن پیام خوش‌آمد ذخیره شد."
    await state.clear()
    await message.answer(
        msg,
        reply_markup=ikb([
            [ib("👁 پیش‌نمایش", "admin:welcome_preview", SUCCESS)],
            [ib("🔙 بازگشت", "admin:welcome_menu", PRIMARY)],
        ]),
    )


# ---------- دکمه‌های شیشه‌ای دلخواه ----------
@router.callback_query(F.data == "admin:set_welcome_buttons")
async def admin_set_welcome_buttons_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    current = (await get_setting("welcome_buttons", "")).strip()
    await call.message.answer(
        "🔘 <b>دکمه‌های شیشه‌ای دلخواه</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "هر خط یک ردیف دکمه است. قالب هر دکمه:\n"
        "<code>عنوان | لینک</code>\n\n"
        "برای دو دکمه در یک ردیف از <code>&&</code> استفاده کنید:\n"
        "<code>کانال | https://t.me/xxx && سایت | https://site.com</code>\n\n"
        "لینک می‌تواند http(s)، t.me یا <code>@username</code> باشد.\n"
        "برای حذف همهٔ دکمه‌ها کلمهٔ <b>حذف</b> را بفرستید.\n\n"
        f"🔗 مقدار فعلی:\n<code>{current or 'خالی'}</code>"
    )
    await state.set_state(AdminStates.set_welcome_buttons)
    await call.answer()


@router.message(AdminStates.set_welcome_buttons)
async def admin_set_welcome_buttons_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    val = (message.text or "").strip()
    if val in ("حذف", "خالی", "-"):
        await set_setting("welcome_buttons", "")
        await state.clear()
        await message.answer(
            "✅ همهٔ دکمه‌های دلخواه حذف شدند.",
            reply_markup=ikb([[ib("🔙 بازگشت", "admin:welcome_menu", PRIMARY)]]),
        )
        return
    # اعتبارسنجی: حداقل یک دکمهٔ معتبر ساخته شود
    kb = parse_welcome_buttons(val)
    if kb is None:
        await message.answer(
            "⚠️ هیچ دکمهٔ معتبری یافت نشد. قالب درست: <code>عنوان | لینک</code>"
        )
        return
    await set_setting("welcome_buttons", val)
    await state.clear()
    n = sum(len(r) for r in kb.inline_keyboard)
    await message.answer(
        f"✅ {to_persian_digits(n)} دکمه ذخیره شد.",
        reply_markup=ikb([
            [ib("👁 پیش‌نمایش", "admin:welcome_preview", SUCCESS)],
            [ib("🔙 بازگشت", "admin:welcome_menu", PRIMARY)],
        ]),
    )


# ---------- روشن/خاموش کردن منوی اصلی ----------
@router.callback_query(F.data == "admin:toggle_welcome_menu")
async def admin_toggle_welcome_menu(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    current = (await get_setting("welcome_show_menu", "1")).strip() != "0"
    new_val = "0" if current else "1"
    await set_setting("welcome_show_menu", new_val)
    await safe_answer_cb(call, "✅ به‌روزرسانی شد.")
    await safe_edit_text(
        call, await _welcome_menu_text(), reply_markup=welcome_menu_kb(new_val == "1")
    )


# ---------- پیش‌نمایش ----------
@router.callback_query(F.data == "admin:welcome_preview")
async def admin_welcome_preview(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    await safe_answer_cb(call, "👁 پیش‌نمایش ارسال شد.")
    name = call.from_user.first_name or "کاربر"
    await call.message.answer("👇 <b>پیش‌نمایش پیام خوش‌آمد کاربران:</b>")
    try:
        await send_welcome(call.message, name)
    except Exception as exc:
        await call.message.answer(f"⚠️ خطا در پیش‌نمایش: <code>{exc}</code>")


# ---------- بازگردانی به پیش‌فرض ----------
@router.callback_query(F.data == "admin:welcome_reset")
async def admin_welcome_reset(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return
    for key in ("welcome_type", "welcome_media_id", "welcome_caption",
                "welcome_text", "welcome_buttons", "welcome_show_menu"):
        await set_setting(key, DEFAULT_SETTINGS.get(key, ""))
    await safe_answer_cb(call, "♻️ به حالت پیش‌فرض بازگشت.")
    await safe_edit_text(call, await _welcome_menu_text(), reply_markup=welcome_menu_kb(True))


@router.callback_query(F.data == "admin:set_support")
async def admin_set_support_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    await call.message.answer("☎️ یوزرنیم پشتیبانی را بفرستید (مثال: @Support):")
    await state.set_state(AdminStates.set_support)
    await call.answer()


@router.message(AdminStates.set_support)
async def admin_set_support_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    val = message.text.strip()
    if not val.startswith("@"):
        val = "@" + val
    await set_setting("support_username", val)
    await state.clear()
    await message.answer(
        f"✅ یوزرنیم پشتیبانی ذخیره شد: <code>{val}</code>",
        reply_markup=ikb([[ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)]]),
    )


# ---------- ویرایش لینک سایت تهیهٔ استارز (درخواست کارفرما) ----------
@router.callback_query(F.data == "admin:set_star_shop")
async def admin_set_star_shop_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    current = await get_setting("star_shop_url", "")
    await call.message.answer(
        "🛒 <b>لینک سایت تهیهٔ استارز</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "لینک سایتی که در منوی «خرید سکه» به کاربر پیشنهاد می‌شود را بفرستید.\n"
        "مثال: <code>https://subtg.com/</code>\n\n"
        f"🔗 لینک فعلی: <code>{current or 'تنظیم نشده'}</code>\n\n"
        "<i>برای حذف/پنهان کردن دکمه، عبارت <b>حذف</b> را بفرستید.</i>"
    )
    await state.set_state(AdminStates.set_star_shop)
    await call.answer()


@router.message(AdminStates.set_star_shop)
async def admin_set_star_shop_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    val = (message.text or "").strip()
    if val in ("حذف", "خالی", "-"):
        await set_setting("star_shop_url", "")
        await state.clear()
        await message.answer(
            "✅ دکمهٔ تهیهٔ استارز حذف شد (دیگر نمایش داده نمی‌شود).",
            reply_markup=ikb([[ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)]]),
        )
        return
    # اعتبارسنجی سادهٔ لینک
    if not (val.startswith("http://") or val.startswith("https://")):
        await message.answer(
            "⚠️ لینک نامعتبر است. باید با <code>http://</code> یا <code>https://</code> شروع شود.\n"
            "دوباره بفرستید یا «حذف» را ارسال کنید."
        )
        return
    await set_setting("star_shop_url", val)
    await state.clear()
    await message.answer(
        f"✅ لینک تهیهٔ استارز ذخیره شد:\n<code>{val}</code>",
        reply_markup=ikb([[ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)]]),
    )


@router.callback_query(F.data == "admin:set_daily")
async def admin_set_daily_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    await call.message.answer("🎁 مقدار سکه پاداش روزانه را وارد کنید (عدد):")
    await state.set_state(AdminStates.set_daily)
    await call.answer()


@router.message(AdminStates.set_daily)
async def admin_set_daily_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    if not message.text.strip().isdigit():
        await message.answer("⚠️ فقط عدد وارد کنید.")
        return
    await set_setting("daily_coin_reward", message.text.strip())
    await state.clear()
    await message.answer(
        "✅ پاداش روزانه به‌روزرسانی شد.",
        reply_markup=ikb([[ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)]]),
    )


@router.callback_query(F.data == "admin:set_referral")
async def admin_set_referral_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    await call.message.answer("👥 مقدار سکه پاداش دعوت را وارد کنید (عدد):")
    await state.set_state(AdminStates.set_referral)
    await call.answer()


@router.message(AdminStates.set_referral)
async def admin_set_referral_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    if not message.text.strip().isdigit():
        await message.answer("⚠️ فقط عدد وارد کنید.")
        return
    await set_setting("referral_coin_reward", message.text.strip())
    await state.clear()
    await message.answer(
        "✅ پاداش دعوت به‌روزرسانی شد.",
        reply_markup=ikb([[ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)]]),
    )


@router.callback_query(F.data == "admin:set_qreward")
async def admin_set_qreward_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    current = await get_setting("question_coin_reward", "5")
    await call.message.answer(
        f"📝 مقدار سکه پاداش ثبت سوال را وارد کنید (عدد):\n"
        f"<i>مقدار فعلی: {to_persian_digits(current)} سکه</i>"
    )
    await state.set_state(AdminStates.set_question_reward)
    await call.answer()


@router.message(AdminStates.set_question_reward)
async def admin_set_qreward_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    if not message.text.strip().isdigit():
        await message.answer("⚠️ فقط عدد وارد کنید.")
        return
    await set_setting("question_coin_reward", message.text.strip())
    await state.clear()
    await message.answer(
        "✅ پاداش ثبت سوال به‌روزرسانی شد.",
        reply_markup=ikb([[ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)]]),
    )


# ============================================================
#                     پیام مستقیم به کاربر
# ============================================================
@router.callback_query(F.data == "admin:direct_msg")
async def admin_direct_msg_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    await call.message.answer("✉️ آیدی عددی کاربری که می‌خواهید به او پیام بفرستید را وارد کنید:")
    await state.set_state(AdminStates.direct_message_id)
    await call.answer()


@router.message(AdminStates.direct_message_id)
async def admin_direct_msg_get_id(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    if not message.text.strip().isdigit():
        await message.answer("⚠️ آیدی باید عدد باشد.")
        return
    target_id = int(message.text.strip())
    user = await get_user(target_id)
    if not user:
        await message.answer("❌ کاربری با این آیدی یافت نشد.")
        await state.clear()
        return
    await state.update_data(dm_target=target_id)
    await message.answer(
        f"✍️ متن پیام برای کاربر <b>{user['name'] or target_id}</b> را بنویسید.\n"
        "<i>می‌توانید عکس، ویدیو یا هر نوع پیامی ارسال کنید.</i>"
    )
    await state.set_state(AdminStates.direct_message_text)


@router.callback_query(F.data.startswith("admin_dm:"))
async def admin_dm_from_manage(call: CallbackQuery, state: FSMContext):
    """شروع پیام مستقیم از صفحه مدیریت کاربر (آیدی از قبل مشخص است)."""
    if not is_admin(call.from_user.id):
        return
    target_id = int(call.data.split(":")[1])
    await state.update_data(dm_target=target_id)
    await call.message.answer(
        f"✍️ متن پیام مستقیم برای کاربر <code>{target_id}</code> را بنویسید:"
    )
    await state.set_state(AdminStates.direct_message_text)
    await call.answer()


@router.message(AdminStates.direct_message_text)
async def admin_direct_msg_send(message: Message, state: FSMContext, bot: Bot):
    if not is_admin(message.from_user.id):
        return
    data = await state.get_data()
    target_id = data.get("dm_target")
    await state.clear()
    if not target_id:
        await message.answer("❌ خطا: کاربر هدف مشخص نیست.")
        return
    try:
        await bot.copy_message(
            chat_id=target_id,
            from_chat_id=message.chat.id,
            message_id=message.message_id,
        )
        await message.answer(
            f"✅ پیام شما با موفقیت برای کاربر <code>{target_id}</code> ارسال شد.",
            reply_markup=ikb([[ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)]]),
        )
    except Exception as e:
        await message.answer(
            f"❌ ارسال پیام ناموفق بود.\n"
            f"<i>ممکن است کاربر ربات را بلاک کرده یا استارت نزده باشد.</i>\n"
            f"<code>{e}</code>",
            reply_markup=ikb([[ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)]]),
        )


# ============================================================
#                     مدیریت کاربر
# ============================================================
@router.callback_query(F.data == "admin:manage_user")
async def admin_manage_user_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    await call.message.answer("👤 آیدی عددی کاربر مورد نظر را وارد کنید:")
    await state.set_state(AdminStates.manage_user_id)
    await call.answer()


@router.message(AdminStates.manage_user_id)
async def admin_manage_user_show(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    if not message.text.strip().isdigit():
        await message.answer("⚠️ آیدی باید عدد باشد.")
        return
    target_id = int(message.text.strip())
    user = await get_user(target_id)
    if not user:
        await message.answer("❌ کاربری با این آیدی یافت نشد.")
        await state.clear()
        return
    await state.clear()
    text = (
        f"👤 <b>اطلاعات کاربر</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🆔 آیدی: <code>{user['user_id']}</code>\n"
        f"📛 نام: {user['name'] or 'ندارد'}\n"
        f"💰 سکه: {to_persian_digits(user['coins'])}\n"
        f"🏆 امتیاز: {to_persian_digits(user['score'])}\n"
        f"🚫 بلاک: {'بله' if user['is_banned'] else 'خیر'}"
    )
    await message.answer(text, reply_markup=manage_user_kb(target_id, bool(user["is_banned"])))


@router.callback_query(F.data.startswith("admin_ban:"))
async def admin_toggle_ban(call: CallbackQuery):
    """تغییر وضعیت بلاک کاربر."""
    if not is_admin(call.from_user.id):
        return
    target_id = int(call.data.split(":")[1])
    user = await get_user(target_id)
    new_ban = 0 if user["is_banned"] else 1
    await update_user(target_id, is_banned=new_ban)
    status = "بلاک شد 🚫" if new_ban else "رفع بلاک شد ✅"
    await call.answer(f"کاربر {status}", show_alert=True)
    try:
        await call.message.edit_reply_markup(reply_markup=manage_user_kb(target_id, bool(new_ban)))
    except Exception:
        pass


@router.callback_query(F.data.startswith("admin_coins:"))
async def admin_change_coins_start(call: CallbackQuery, state: FSMContext):
    """شروع تغییر سکه کاربر."""
    if not is_admin(call.from_user.id):
        return
    target_id = int(call.data.split(":")[1])
    await state.update_data(target_id=target_id)
    await call.message.answer(
        "💰 مقدار سکه را وارد کنید:\n"
        "<i>(عدد مثبت برای افزایش، منفی برای کاهش. مثال: 50 یا -20)</i>"
    )
    await state.set_state(AdminStates.change_coins)
    await call.answer()


@router.message(AdminStates.change_coins)
async def admin_change_coins_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    text = message.text.strip()
    try:
        amount = int(text)
    except ValueError:
        await message.answer("⚠️ لطفاً عدد صحیح وارد کنید.")
        return
    data = await state.get_data()
    target_id = data["target_id"]
    await add_coins(target_id, amount)
    user = await get_user(target_id)
    await state.clear()
    await message.answer(
        f"✅ سکه کاربر تغییر کرد.\nموجودی جدید: <b>{to_persian_digits(user['coins'])}</b> سکه"
    )


# ============================================================
#                     سوالات در انتظار تایید
# ============================================================
@router.callback_query(F.data == "admin:pending_q")
async def admin_pending_questions(call: CallbackQuery):
    """نمایش سوالات در انتظار تایید."""
    if not is_admin(call.from_user.id):
        return
    pending = await get_pending_questions()
    if not pending:
        await call.answer("✅ هیچ سوالی در انتظار تایید نیست.", show_alert=True)
        return
    await safe_answer_cb(call)            # فوری تأیید، سپس ارسال پیام‌ها

    async def _send_pending():
        for q in pending[:10]:  # حداکثر ۱۰ تا در یک بار
            q_type_fa = "حقیقت 🤫" if q["q_type"] == "truth" else "جرأت 😈"
            cat_fa = "🔞 +18" if q["category"] == "plus18" else "😇 عادی"
            try:
                await call.message.answer(
                    f"📝 <b>سوال در انتظار</b>\n\n"
                    f"نوع: {q_type_fa}\n"
                    f"دسته: {cat_fa}\n"
                    f"متن: {q['text']}",
                    reply_markup=pending_question_kb(q["id"]),
                )
            except Exception:
                pass
    fire_and_forget(_send_pending())


@router.callback_query(F.data.startswith("approve_q:"))
async def admin_approve_question(call: CallbackQuery, bot: Bot):
    """تایید سوال و دادن پاداش به ثبت‌کننده."""
    if not is_admin(call.from_user.id):
        return
    await call.answer("تایید شد")                  # فوری تأیید
    q_id = int(call.data.split(":")[1])
    submitter = await approve_question(q_id)
    await safe_edit_text(call, "✅ سوال تایید شد.")

    # ارسال پاداش و اطلاع‌رسانی به کاربر را به پس‌زمینه بسپار
    # (تا اگر کاربر ربات را بلاک کرده بود، ادمین معطل نشود).
    if submitter:
        async def _reward():
            reward = int(await get_setting("question_coin_reward", "5"))
            await add_coins(submitter, reward)
            try:
                await bot.send_message(
                    submitter,
                    f"✅ سوال شما تایید شد و <b>{reward} سکه</b> دریافت کردید!"
                )
            except Exception:
                pass
        fire_and_forget(_reward())


@router.callback_query(F.data.startswith("reject_q:"))
async def admin_reject_question(call: CallbackQuery):
    """رد و حذف سوال."""
    if not is_admin(call.from_user.id):
        return
    await call.answer("رد شد")                      # فوری تأیید
    q_id = int(call.data.split(":")[1])
    await reject_question(q_id)
    await safe_edit_text(call, "❌ سوال رد و حذف شد.")


# ============================================================
#                     افزودن سوال توسط ادمین
# ============================================================
@router.callback_query(F.data == "admin:add_question")
async def admin_add_question_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    await safe_answer_cb(call)            # فوری تأیید
    await call.message.answer("➕ <b>افزودن سوال جدید</b>\n\nنوع سوال را انتخاب کنید:",
                              reply_markup=add_question_type_kb())


@router.callback_query(F.data.startswith("aq_type:"))
async def admin_add_question_type(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    await safe_answer_cb(call)            # فوری تأیید
    q_type = call.data.split(":")[1]
    await state.update_data(aq_type=q_type)
    await safe_edit_text(call, "📂 دسته سوال را انتخاب کنید:", reply_markup=add_question_cat_kb())


@router.callback_query(F.data.startswith("aq_cat:"))
async def admin_add_question_cat(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return
    await safe_answer_cb(call)            # فوری تأیید
    parts = call.data.split(":")
    category, gender = parts[1], parts[2]
    await state.update_data(aq_cat=category, aq_gender=gender)
    await state.set_state(AdminStates.add_question_text)
    await safe_edit_text(call, "✍️ اکنون متن سوال را بنویسید:")


@router.message(AdminStates.add_question_text)
async def admin_add_question_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    text = message.text.strip()
    if len(text) < 5:
        await message.answer("⚠️ متن سوال خیلی کوتاه است.")
        return
    data = await state.get_data()
    await add_question(
        q_type=data["aq_type"],
        text=text,
        category=data["aq_cat"],
        gender=data["aq_gender"],
        is_approved=1,  # سوال ادمین مستقیماً تایید می‌شود
    )
    await state.clear()
    await message.answer(
        "✅ سوال جدید با موفقیت به بانک سوالات اضافه شد.",
        reply_markup=ikb([[ib("🔙 بازگشت به پنل", "admin:back", PRIMARY)]]),
    )
