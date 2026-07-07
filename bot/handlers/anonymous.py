"""
هندلر بازی با ناشناس + صف انتظار + چت پیشرفته
==============================================
سناریوها:
  1) منوی انتخاب نوع حریف (فقط دختر / فقط پسر / شانسی)
  2) ورود به صف معمولی + یافتن حریف (با رعایت لیست بلاک)
  3) چت پیشرفته با فیلترهای جنسیت، سن، زمان حضور و اولویت نمایش
  4) لیست کاربران آنلاین واجد شرایط (صفحه‌بندی شده)

Developed by nauseatt
"""

import math
from aiogram import Router, F, Bot
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from ..database import (
    get_user, update_user, add_to_queue, remove_from_queue, find_match,
    create_room, get_queue_entry, search_online_users, get_partner_id,
    is_blocked_either,
)
from ..states.states import AdvancedChat
from ..keyboards.reply import (
    anonymous_game_menu_kb, in_queue_kb, in_chat_kb, main_menu_kb,
)
from ..keyboards.inline import (
    adv_gender_kb, adv_age_kb, adv_last_seen_kb, adv_order_kb, adv_results_kb,
    chat_request_kb,
)
from ..utils.helpers import safe_edit_text, safe_answer_cb
from ..config import USERS_PER_PAGE

router = Router()


# ============================================================
#               ورود به بخش بازی با ناشناس
# ============================================================
@router.message(F.text == "🎲 بازی با ناشناس")
async def anonymous_menu(message: Message, state: FSMContext):
    """نمایش منوی انتخاب نوع حریف."""
    await state.clear()
    user = await get_user(message.from_user.id)

    # اگر کاربر در حال چت است، اجازه ورود نمی‌دهیم
    if user and user["chat_state"] == "chatting":
        await message.answer("⚠️ شما در حال چت هستید. ابتدا چت فعلی را ببندید.")
        return

    await message.answer(
        "🎲 <b>بازی با ناشناس</b>\n\n"
        "نوع حریف خود را انتخاب کنید:",
        reply_markup=anonymous_game_menu_kb(),
    )


# ============================================================
#               انتخاب نوع حریف و ورود به صف
# ============================================================
@router.message(F.text.in_(["🙋🏻‍♀️ فقط دختر", "🙋🏻‍♂️ فقط پسر", "🔍 حریف شانسی"]))
async def join_queue(message: Message, state: FSMContext, bot: Bot):
    """ورود به صف انتظار معمولی بر اساس انتخاب کاربر."""
    user_id = message.from_user.id
    user = await get_user(user_id)

    if not user or not user["is_registered"]:
        await message.answer("⚠️ ابتدا باید ثبت‌نام کنید. /start را بزنید.")
        return

    if user["chat_state"] == "chatting":
        await message.answer("⚠️ شما در حال چت هستید.")
        return

    # تعیین جنسیت هدف بر اساس دکمه
    if "دختر" in message.text:
        want_gender = "female"
    elif "پسر" in message.text:
        want_gender = "male"
    else:
        want_gender = "any"

    # ---------- تلاش برای یافتن حریف از صف ----------
    match = await find_match(user_id, want_gender)
    if match:
        partner_id = match["user_id"]
        # ساخت اتاق و اتصال دو کاربر
        room_id = await create_room(user_id, partner_id)
        await _notify_chat_started(bot, user_id, partner_id)
        return

    # ---------- اگر حریفی نبود، وارد صف می‌شویم ----------
    await add_to_queue(user_id, mode="normal", target_gender=want_gender)
    await update_user(user_id, chat_state="queue")
    await message.answer(
        "🔍 <b>در حال جستجوی حریف...</b>\n\n"
        "لطفاً صبر کنید تا حریفی پیدا شود.\n"
        "می‌توانید از «🚀 چت و بازی پیشرفته» برای جستجوی دقیق‌تر استفاده کنید.",
        reply_markup=in_queue_kb(),
    )


async def _notify_chat_started(bot: Bot, user1: int, user2: int):
    """اطلاع‌رسانی شروع چت به هر دو طرف."""
    text = (
        "✅ <b>حریف پیدا شد!</b>\n\n"
        "💬 اکنون می‌توانید به صورت ناشناس گفتگو کنید.\n"
        "هر پیام، عکس، ویدیو یا ویس برای طرف مقابل ارسال می‌شود.\n\n"
        "برای پایان چت دکمه «❌ پایان چت» را بزنید."
    )
    for uid in (user1, user2):
        try:
            await bot.send_message(uid, text, reply_markup=in_chat_kb())
        except Exception:
            pass


# ============================================================
#               انصراف از صف
# ============================================================
@router.message(F.text == "❌ انصراف از جستجو")
async def cancel_queue(message: Message, state: FSMContext):
    """خروج از صف انتظار."""
    await remove_from_queue(message.from_user.id)
    await update_user(message.from_user.id, chat_state="idle")
    await state.clear()
    await message.answer("❌ جستجو لغو شد.", reply_markup=main_menu_kb())


# ============================================================
#               چت و بازی پیشرفته
# ============================================================
@router.message(F.text == "🚀 چت و بازی پیشرفته")
async def advanced_chat_start(message: Message, state: FSMContext):
    """
    شروع چت پیشرفته:
    جستجوی قبلی لغو شده و مرحله انتخاب جنسیت هدف آغاز می‌شود.
    """
    user_id = message.from_user.id
    # لغو جستجوی معمولی قبلی
    await remove_from_queue(user_id)
    await update_user(user_id, chat_state="idle")

    await message.answer(
        "🚀 <b>چت و بازی پیشرفته</b>\n\n"
        "با استفاده از جستجوی پیشرفته می‌تونی دقیقاً حریف دلخواهت رو پیدا کنی! 🎯\n\n"
        "🔹 <b>مرحله ۱ از ۵</b>: جنسیت حریف مورد نظر را انتخاب کن 👇",
        reply_markup=adv_gender_kb(),
    )
    await state.set_state(AdvancedChat.target_gender)


@router.callback_query(F.data == "adv_cancel")
async def adv_cancel(call: CallbackQuery, state: FSMContext):
    """انصراف از چت پیشرفته."""
    await safe_answer_cb(call)
    await state.clear()
    try:
        await call.message.delete()
    except Exception:
        pass
    await call.message.answer("❌ جستجوی پیشرفته لغو شد.", reply_markup=main_menu_kb())


@router.callback_query(F.data == "adv_restart")
async def adv_restart(call: CallbackQuery, state: FSMContext):
    """شروع مجدد فیلترهای چت پیشرفته."""
    await safe_answer_cb(call)
    await state.clear()
    await safe_edit_text(
        call,
        "🚀 <b>چت و بازی پیشرفته</b>\n\n"
        "🔹 مرحله ۱ از ۵: <b>جنسیت حریف مورد نظر</b> را انتخاب کنید:",
        reply_markup=adv_gender_kb(),
    )
    await state.set_state(AdvancedChat.target_gender)


# ----- مرحله الف: جنسیت هدف -----
@router.callback_query(AdvancedChat.target_gender, F.data.startswith("adv_gender:"))
async def adv_set_gender(call: CallbackQuery, state: FSMContext):
    await safe_answer_cb(call)
    gender = call.data.split(":")[1]
    await state.update_data(target_gender=gender)
    await safe_edit_text(
        call,
        "🚀 <b>چت پیشرفته</b>\n\n"
        "🔹 مرحله ۲ از ۵: <b>حداقل سن</b> حریف را انتخاب کنید:",
        reply_markup=adv_age_kb("adv_minage"),
    )
    await state.set_state(AdvancedChat.min_age)


# ----- مرحله ب: حداقل سن -----
@router.callback_query(AdvancedChat.min_age, F.data.startswith("adv_minage:"))
async def adv_set_min_age(call: CallbackQuery, state: FSMContext):
    await safe_answer_cb(call)
    min_age = int(call.data.split(":")[1])
    await state.update_data(min_age=min_age)
    await safe_edit_text(
        call,
        "🚀 <b>چت پیشرفته</b>\n\n"
        f"🔹 مرحله ۳ از ۵: <b>حداکثر سن</b> حریف را انتخاب کنید:\n"
        f"<i>(حداقل انتخاب‌شده: {min_age} سال)</i>",
        reply_markup=adv_age_kb("adv_maxage"),
    )
    await state.set_state(AdvancedChat.max_age)


# ----- مرحله ج: حداکثر سن -----
@router.callback_query(AdvancedChat.max_age, F.data.startswith("adv_maxage:"))
async def adv_set_max_age(call: CallbackQuery, state: FSMContext):
    max_age = int(call.data.split(":")[1])
    data = await state.get_data()
    min_age = data.get("min_age", 12)
    if max_age < min_age:
        await safe_answer_cb(call, "⚠️ حداکثر سن نباید کمتر از حداقل سن باشد!", show_alert=True)
        return
    await safe_answer_cb(call)
    await state.update_data(max_age=max_age)
    await safe_edit_text(
        call,
        "🚀 <b>چت پیشرفته</b>\n\n"
        "🔹 مرحله ۴ از ۵: <b>آخرین زمان حضور</b> حریف را انتخاب کنید:",
        reply_markup=adv_last_seen_kb(),
    )
    await state.set_state(AdvancedChat.last_seen)


# ----- مرحله د: فیلتر آخرین حضور -----
@router.callback_query(AdvancedChat.last_seen, F.data.startswith("adv_seen:"))
async def adv_set_last_seen(call: CallbackQuery, state: FSMContext):
    await safe_answer_cb(call)
    last_seen = int(call.data.split(":")[1])
    await state.update_data(last_seen_max=last_seen)
    await safe_edit_text(
        call,
        "🚀 <b>چت پیشرفته</b>\n\n"
        "🔹 مرحله ۵ از ۵: <b>اولویت ترتیب نمایش</b> را انتخاب کنید:",
        reply_markup=adv_order_kb(),
    )
    await state.set_state(AdvancedChat.order_by)


# ----- مرحله هـ: اولویت ترتیب و نمایش نتایج -----
@router.callback_query(AdvancedChat.order_by, F.data.startswith("adv_order:"))
async def adv_set_order(call: CallbackQuery, state: FSMContext):
    await safe_answer_cb(call)
    order_by = call.data.split(":")[1]
    await state.update_data(order_by=order_by, page=0)
    await _render_results(call, state, page=0)
    await state.set_state(AdvancedChat.browsing)


# ----- صفحه‌بندی نتایج -----
@router.callback_query(AdvancedChat.browsing, F.data.startswith("adv_page:"))
async def adv_page(call: CallbackQuery, state: FSMContext):
    await safe_answer_cb(call)
    page = int(call.data.split(":")[1])
    await _render_results(call, state, page=page)


async def _render_results(call: CallbackQuery, state: FSMContext, page: int):
    """رندر لیست کاربران آنلاین واجد شرایط (صفحه‌بندی)."""
    data = await state.get_data()
    offset = page * USERS_PER_PAGE
    users, total = await search_online_users(
        exclude_id=call.from_user.id,
        target_gender=data.get("target_gender", "any"),
        min_age=data.get("min_age", 12),
        max_age=data.get("max_age", 99),
        last_seen_max=data.get("last_seen_max", 0),
        order_by=data.get("order_by", "online"),
        offset=offset,
        limit=USERS_PER_PAGE,
    )

    if total == 0:
        await safe_edit_text(
            call,
            "😔 <b>هیچ کاربری با این مشخصات یافت نشد!</b>\n\n"
            "می‌توانید فیلترها را تغییر دهید و دوباره تلاش کنید.",
            reply_markup=adv_order_kb(),
        )
        await state.set_state(AdvancedChat.order_by)
        return

    total_pages = math.ceil(total / USERS_PER_PAGE)
    await state.update_data(page=page)
    await safe_edit_text(
        call,
        f"🔍 <b>کاربران آنلاین واجد شرایط</b> ({total} نفر)\n\n"
        "روی نام هر کاربر کلیک کنید تا درخواست چت ارسال شود:",
        reply_markup=adv_results_kb(users, page, total_pages),
    )


# ============================================================
#               ارسال و مدیریت درخواست چت
# ============================================================
@router.callback_query(F.data.startswith("chatreq:"))
async def send_chat_request(call: CallbackQuery, state: FSMContext, bot: Bot):
    """ارسال درخواست چت به کاربر انتخاب‌شده از لیست."""
    target_id = int(call.data.split(":")[1])
    sender = await get_user(call.from_user.id)
    target = await get_user(target_id)

    if not target:
        await safe_answer_cb(call, "❌ کاربر یافت نشد.", show_alert=True)
        return
    # بررسی بلاک دوطرفه
    if await is_blocked_either(call.from_user.id, target_id):
        await safe_answer_cb(call, "⛔️ امکان ارسال درخواست به این کاربر وجود ندارد.", show_alert=True)
        return
    if target["chat_state"] == "chatting":
        await safe_answer_cb(call, "⚠️ این کاربر در حال حاضر مشغول چت است.", show_alert=True)
        return

    # ارسال درخواست به طرف مقابل
    try:
        await bot.send_message(
            target_id,
            f"💌 <b>یک کاربر مایل است با شما چت کند!</b>\n\n"
            f"⚧ جنسیت: {'دختر 🙋🏻‍♀️' if sender['gender']=='female' else 'پسر 🙋🏻‍♂️'}\n"
            f"🎂 سن: {sender['age']} سال\n\n"
            "آیا می‌پذیرید؟",
            reply_markup=chat_request_kb(call.from_user.id),
        )
        await safe_answer_cb(call, "✅ درخواست چت ارسال شد. منتظر پاسخ بمانید.", show_alert=True)
    except Exception:
        await safe_answer_cb(call, "❌ امکان ارسال درخواست نیست (کاربر ربات را بلاک کرده).", show_alert=True)


@router.callback_query(F.data.startswith("acceptchat:"))
async def accept_chat(call: CallbackQuery, state: FSMContext, bot: Bot):
    """پذیرش درخواست چت."""
    from_id = int(call.data.split(":")[1])
    me_id = call.from_user.id

    from_user = await get_user(from_id)
    me = await get_user(me_id)

    # بررسی اینکه هیچ‌کدام مشغول نباشند
    if not from_user or from_user["chat_state"] == "chatting":
        await safe_answer_cb(call, "⚠️ کاربر دیگر در دسترس نیست.", show_alert=True)
        try:
            await call.message.delete()
        except Exception:
            pass
        return
    if me["chat_state"] == "chatting":
        await safe_answer_cb(call, "⚠️ شما در حال چت هستید.", show_alert=True)
        return
    # بررسی بلاک دوطرفه پیش از اتصال
    if await is_blocked_either(from_id, me_id):
        await safe_answer_cb(call, "⛔️ امکان برقراری چت با این کاربر وجود ندارد.", show_alert=True)
        try:
            await call.message.delete()
        except Exception:
            pass
        return

    # ساخت اتاق
    await create_room(from_id, me_id)
    try:
        await call.message.delete()
    except Exception:
        pass
    await _notify_chat_started(bot, from_id, me_id)
    await safe_answer_cb(call, "✅ چت برقرار شد")


@router.callback_query(F.data.startswith("rejectchat:"))
async def reject_chat(call: CallbackQuery, bot: Bot):
    """رد درخواست چت."""
    await safe_answer_cb(call, "درخواست رد شد")
    from_id = int(call.data.split(":")[1])
    try:
        await call.message.delete()
    except Exception:
        pass
    try:
        await bot.send_message(from_id, "😔 درخواست چت شما رد شد.")
    except Exception:
        pass


@router.callback_query(F.data == "noop")
async def noop_callback(call: CallbackQuery):
    """دکمه بدون عملکرد (مثل شماره صفحه)."""
    await safe_answer_cb(call)
