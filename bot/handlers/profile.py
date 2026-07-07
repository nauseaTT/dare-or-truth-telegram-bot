"""
هندلر پروفایل، سکه رایگان، خرید سکه و کاربران برتر
====================================================
شامل: منوی پروفایل، نمایش/ویرایش پروفایل (نام/سن/جنسیت/عکس/بیو)،
حالت سایلنت، لیست دوستان/لایک‌ها/تاریخچه/بلاک‌ها، لیدربورد،
سکه روزانه، دعوت از دوستان، ثبت سوال، راهنمای سکه رایگان و خرید سکه.

Developed by nauseatt
"""

import time
from aiogram import Router, F, Bot
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    Message, CallbackQuery, LabeledPrice, PreCheckoutQuery,
)

from ..database import (
    get_user, update_user, count_likes, get_top_users, add_coins,
    get_setting, add_question, get_friends, get_liked_by, get_game_history,
    get_blocked_users, unblock_user, add_game_history,
)
from ..states.states import EditProfile, SubmitQuestion
from ..keyboards.reply import main_menu_kb, remove_kb, skip_cancel_kb
from ..keyboards.inline import (
    profile_menu_kb, profile_edit_kb, gender_inline_kb, free_coins_kb, buy_coins_kb,
)
from ..keyboards.ui import ib, ikb, PRIMARY, SUCCESS, DANGER
from ..keyboards.admin import pending_question_kb
from ..utils.helpers import (
    format_profile, gender_fa, gender_icon, to_persian_digits, time_ago,
    is_online, fmt_duration, _row_get, safe_edit_text, safe_answer_cb,
    fire_and_forget,
)
from ..config import (
    BOT_USERNAME, ADMIN_IDS, DAILY_REWARD_INTERVAL, MIN_AGE, MAX_AGE, COIN_PACKAGES,
)

router = Router()


# ============================================================
#                     منوی پروفایل
# ============================================================
@router.message(F.text == "👤 پروفایل شما")
async def profile_menu(message: Message):
    """نمایش منوی اصلی پروفایل (نمایش/ویرایش، لیست‌ها و ...)."""
    user = await get_user(message.from_user.id)
    if not user or not user["is_registered"]:
        await message.answer("⚠️ ابتدا ثبت‌نام کنید. /start")
        return
    likes = await count_likes(user["user_id"])
    text = (
        "👤 <b>پروفایل شما</b>\n" + "━" * 14 + "\n\n"
        f"💰 <b>سکه:</b> {to_persian_digits(user['coins'])}\n"
        f"🏅 <b>امتیاز:</b> {to_persian_digits(user['score'])}\n"
        f"❤️ <b>لایک‌ها:</b> {to_persian_digits(likes)}\n\n"
        "از منوی زیر یکی را انتخاب کن 👇"
    )
    await message.answer(text, reply_markup=profile_menu_kb())


def _is_silent(user) -> bool:
    return (_row_get(user, "silent_until", 0) or 0) > int(time.time())


async def _send_profile_card(target, user, likes: int):
    """ارسال کارت پروفایل (با عکس در صورت وجود) + دکمه‌های ویرایش."""
    text = (
        "👤 <b>پروفایل شما</b>\n\n"
        + format_profile(user, likes, show_bio=True)
        + f"\n💰 <b>سکه:</b> {to_persian_digits(user['coins'])}"
    )
    kb = profile_edit_kb(bool(user["notifications"]), _is_silent(user))
    photo_id = _row_get(user, "photo_id", "")
    if photo_id:
        try:
            await target.answer_photo(photo_id, caption=text, reply_markup=kb)
            return
        except Exception:
            pass
    await target.answer(text, reply_markup=kb)


@router.callback_query(F.data == "profile:show")
async def profile_show(call: CallbackQuery):
    """نمایش کامل پروفایل + دکمه‌های ویرایش."""
    await safe_answer_cb(call)
    user = await get_user(call.from_user.id)
    if not user:
        await safe_answer_cb(call, "⚠️ ابتدا ثبت‌نام کنید.", show_alert=True)
        return
    likes = await count_likes(user["user_id"])
    await _send_profile_card(call.message, user, likes)


@router.callback_query(F.data == "profile:back")
async def profile_back(call: CallbackQuery):
    """بازگشت به منوی پروفایل."""
    await safe_answer_cb(call)
    user = await get_user(call.from_user.id)
    likes = await count_likes(call.from_user.id) if user else 0
    text = (
        "👤 <b>پروفایل شما</b>\n" + "━" * 14 + "\n\n"
        f"💰 <b>سکه:</b> {to_persian_digits(user['coins'] if user else 0)}\n"
        f"🏅 <b>امتیاز:</b> {to_persian_digits(user['score'] if user else 0)}\n"
        f"❤️ <b>لایک‌ها:</b> {to_persian_digits(likes)}\n\n"
        "از منوی زیر یکی را انتخاب کن 👇"
    )
    try:
        await call.message.answer(text, reply_markup=profile_menu_kb())
        await call.message.delete()
    except Exception:
        pass


# ============================================================
#                     ویرایش فیلدها
# ============================================================
@router.callback_query(F.data.startswith("edit:"))
async def edit_field(call: CallbackQuery, state: FSMContext):
    """شروع ویرایش یک فیلد پروفایل."""
    field = call.data.split(":")[1]

    if field == "name":
        await call.message.answer("✏️ نام جدید را وارد کنید:", reply_markup=remove_kb)
        await state.set_state(EditProfile.name)
    elif field == "age":
        await call.message.answer("🎂 سن جدید را وارد کنید:", reply_markup=remove_kb)
        await state.set_state(EditProfile.age)
    elif field == "gender":
        await call.message.answer("⚧ جنسیت جدید:", reply_markup=gender_inline_kb("editgender"))
        await state.set_state(EditProfile.gender)
    elif field == "photo":
        await call.message.answer(
            "🖼 یک عکس برای پروفایلت بفرست.\n"
            "<i>(برای حذف عکس فعلی، «حذف» را ارسال کن)</i>",
            reply_markup=skip_cancel_kb(),
        )
        await state.set_state(EditProfile.photo)
    elif field == "bio":
        await call.message.answer(
            "📝 متن بیوگرافی (درباره‌ی خودت) را بنویس:\n"
            "<i>(برای پاک کردن بیو، «حذف» را ارسال کن)</i>",
            reply_markup=skip_cancel_kb(),
        )
        await state.set_state(EditProfile.bio)
    elif field == "notif":
        user = await get_user(call.from_user.id)
        new_val = 0 if user["notifications"] else 1
        await update_user(call.from_user.id, notifications=new_val)
        status = "روشن 🔔" if new_val else "خاموش 🔕"
        await safe_answer_cb(call, f"اعلان‌ها {status} شد.", show_alert=True)
        try:
            await call.message.edit_reply_markup(
                reply_markup=profile_edit_kb(bool(new_val), _is_silent(user))
            )
        except Exception:
            pass
        return
    await safe_answer_cb(call)


@router.message(EditProfile.name)
async def edit_name(message: Message, state: FSMContext):
    name = message.text.strip()
    if len(name) < 2 or len(name) > 30:
        await message.answer("⚠️ نام باید بین ۲ تا ۳۰ کاراکتر باشد.")
        return
    await update_user(message.from_user.id, name=name)
    await state.clear()
    await message.answer("✅ نام به‌روزرسانی شد.", reply_markup=main_menu_kb())


@router.message(EditProfile.age)
async def edit_age(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("⚠️ فقط عدد وارد کنید.")
        return
    age = int(message.text)
    if age < MIN_AGE or age > MAX_AGE:
        await message.answer(f"⚠️ لطفاً یک سن معتبر وارد کنید (بین {MIN_AGE} تا {MAX_AGE}).")
        return
    await update_user(message.from_user.id, age=age)
    await state.clear()
    await message.answer("✅ سن به‌روزرسانی شد.", reply_markup=main_menu_kb())


@router.callback_query(EditProfile.gender, F.data.startswith("editgender:"))
async def edit_gender(call: CallbackQuery, state: FSMContext):
    await safe_answer_cb(call)
    gender = call.data.split(":")[1]
    await update_user(call.from_user.id, gender=gender)
    await state.clear()
    try:
        await call.message.delete()
    except Exception:
        pass
    await call.message.answer(f"✅ جنسیت به {gender_fa(gender)} تغییر کرد.", reply_markup=main_menu_kb())


@router.message(EditProfile.photo, F.photo)
async def edit_photo(message: Message, state: FSMContext):
    """ذخیره عکس پروفایل."""
    photo_id = message.photo[-1].file_id
    await update_user(message.from_user.id, photo_id=photo_id)
    await state.clear()
    await message.answer("✅ عکس پروفایل به‌روزرسانی شد.", reply_markup=main_menu_kb())


@router.message(EditProfile.photo, F.text)
async def edit_photo_text(message: Message, state: FSMContext):
    """حذف عکس یا انصراف در مرحله عکس."""
    txt = message.text.strip()
    if txt in ("❌ انصراف", "انصراف"):
        await state.clear()
        await message.answer("لغو شد.", reply_markup=main_menu_kb())
        return
    if txt in ("حذف", "⏭ رد کردن این مرحله", "رد کردن"):
        await update_user(message.from_user.id, photo_id="")
        await state.clear()
        await message.answer("✅ عکس پروفایل حذف شد.", reply_markup=main_menu_kb())
        return
    await message.answer("⚠️ لطفاً یک عکس بفرست یا «حذف» را ارسال کن.")


@router.message(EditProfile.bio, F.text)
async def edit_bio(message: Message, state: FSMContext):
    """ذخیره یا حذف بیوگرافی."""
    txt = message.text.strip()
    if txt in ("❌ انصراف", "انصراف"):
        await state.clear()
        await message.answer("لغو شد.", reply_markup=main_menu_kb())
        return
    if txt in ("حذف", "⏭ رد کردن این مرحله", "رد کردن"):
        await update_user(message.from_user.id, bio="")
        await state.clear()
        await message.answer("✅ بیو حذف شد.", reply_markup=main_menu_kb())
        return
    if len(txt) > 200:
        await message.answer("⚠️ بیو باید حداکثر ۲۰۰ کاراکتر باشد.")
        return
    await update_user(message.from_user.id, bio=txt)
    await state.clear()
    await message.answer("✅ بیوگرافی به‌روزرسانی شد.", reply_markup=main_menu_kb())


# ============================================================
#                     حالت سایلنت
# ============================================================
@router.callback_query(F.data.startswith("silent:"))
async def set_silent(call: CallbackQuery):
    """تنظیم یا غیرفعال‌سازی حالت سایلنت (عدم نمایش در جستجوها)."""
    seconds = int(call.data.split(":")[1])
    if seconds <= 0:
        await update_user(call.from_user.id, silent_until=0)
        await safe_answer_cb(call, "🔔 حالت سایلنت غیرفعال شد.", show_alert=True)
    else:
        until = int(time.time()) + seconds
        await update_user(call.from_user.id, silent_until=until)
        await safe_answer_cb(call, f"🔕 حالت سایلنت برای {fmt_duration(seconds)} فعال شد.", show_alert=True)
    user = await get_user(call.from_user.id)
    try:
        await call.message.edit_reply_markup(
            reply_markup=profile_edit_kb(bool(user["notifications"]), _is_silent(user))
        )
    except Exception:
        pass


# ============================================================
#         لیست دوستان / لایک‌ها / تاریخچه بازی / بلاک‌ها
# ============================================================
@router.callback_query(F.data == "list:friends")
async def list_friends(call: CallbackQuery):
    """نمایش لیست دوستان کاربر."""
    friends = await get_friends(call.from_user.id, limit=30)
    if not friends:
        await safe_answer_cb(call, "هنوز دوستی ندارید! 🤝", show_alert=True)
        return
    await safe_answer_cb(call)
    text = f"📇 <b>لیست دوستان شما</b> ({to_persian_digits(len(friends))} نفر)\n\n"
    for i, f in enumerate(friends, 1):
        dot = "🟢" if is_online(f["last_active"]) else "⚪️"
        text += (
            f"{to_persian_digits(i)}. {dot} {gender_icon(f['gender'])} "
            f"<b>{f['name']}</b> · {to_persian_digits(f['age'])} ساله\n"
        )
    await call.message.answer(text, reply_markup=ikb([[ib("🔙 برگشت", "back_main", DANGER)]]))


@router.callback_query(F.data == "list:likes")
async def list_likes(call: CallbackQuery):
    """نمایش کاربرانی که این کاربر را لایک کرده‌اند."""
    likers = await get_liked_by(call.from_user.id, limit=30)
    if not likers:
        await safe_answer_cb(call, "هنوز کسی شما را لایک نکرده! ❤️", show_alert=True)
        return
    await safe_answer_cb(call)
    text = f"❤️ <b>کسانی که شما را لایک کردند</b> ({to_persian_digits(len(likers))} نفر)\n\n"
    for i, u in enumerate(likers, 1):
        dot = "🟢" if is_online(u["last_active"]) else "⚪️"
        text += (
            f"{to_persian_digits(i)}. {dot} {gender_icon(u['gender'])} "
            f"<b>{u['name']}</b> · {to_persian_digits(u['age'])} ساله\n"
        )
    await call.message.answer(text, reply_markup=ikb([[ib("🔙 برگشت", "back_main", DANGER)]]))


@router.callback_query(F.data == "list:history")
async def list_history(call: CallbackQuery):
    """نمایش تاریخچه بازی کاربر."""
    history = await get_game_history(call.from_user.id, limit=15)
    if not history:
        await safe_answer_cb(call, "هنوز بازی‌ای انجام نداده‌اید! 🎮", show_alert=True)
        return
    await safe_answer_cb(call)
    icons = {
        "anonymous": "🎲",
        "advanced": "🚀",
        "inline": "🎳",
        "truth_or_dare": "🎳",
        "truth": "🤫",
        "dare": "😈",
    }
    text = "🎯 <b>تاریخچه بازی شما</b>\n\n"
    for h in history:
        ic = icons.get(h["game_type"], "🎯")
        detail = h["detail"] or ""
        text += f"{ic} {detail} <i>— {time_ago(h['created_at'])}</i>\n"
    await call.message.answer(text, reply_markup=ikb([[ib("🔙 برگشت", "back_main", DANGER)]]))


@router.callback_query(F.data == "list:blocks")
async def list_blocks(call: CallbackQuery):
    """نمایش لیست بلاک‌ها + امکان آنبلاک."""
    blocked = await get_blocked_users(call.from_user.id, limit=30)
    if not blocked:
        await safe_answer_cb(call, "لیست بلاک شما خالی است. 🚫", show_alert=True)
        return
    await safe_answer_cb(call)
    rows = []
    text = f"🚫 <b>لیست بلاک‌های شما</b> ({to_persian_digits(len(blocked))} نفر)\n\n"
    for i, u in enumerate(blocked, 1):
        text += (
            f"{to_persian_digits(i)}. {gender_icon(u['gender'])} "
            f"<b>{u['name']}</b> · {to_persian_digits(u['age'])} ساله\n"
        )
        rows.append([ib(f"♻️ آنبلاک {u['name']}", f"unblock:{u['user_id']}", SUCCESS)])
    rows.append([ib("🔙 برگشت", "back_main", DANGER)])
    await call.message.answer(text, reply_markup=ikb(rows))


@router.callback_query(F.data.startswith("unblock:"))
async def do_unblock(call: CallbackQuery):
    """آنبلاک کردن یک کاربر."""
    target = int(call.data.split(":")[1])
    await unblock_user(call.from_user.id, target)
    await safe_answer_cb(call, "✅ کاربر از لیست بلاک خارج شد.", show_alert=True)
    blocked = await get_blocked_users(call.from_user.id, limit=30)
    if not blocked:
        await safe_edit_text(call, "🚫 لیست بلاک شما اکنون خالی است.",
                             reply_markup=ikb([[ib("🔙 برگشت", "back_main", DANGER)]]))
        return
    rows = []
    text = f"🚫 <b>لیست بلاک‌های شما</b> ({to_persian_digits(len(blocked))} نفر)\n\n"
    for i, u in enumerate(blocked, 1):
        text += (
            f"{to_persian_digits(i)}. {gender_icon(u['gender'])} "
            f"<b>{u['name']}</b> · {to_persian_digits(u['age'])} ساله\n"
        )
        rows.append([ib(f"♻️ آنبلاک {u['name']}", f"unblock:{u['user_id']}", SUCCESS)])
    rows.append([ib("🔙 برگشت", "back_main", DANGER)])
    await safe_edit_text(call, text, reply_markup=ikb(rows))


# ============================================================
#                     کاربران برتر (لیدربورد)
# ============================================================
@router.message(F.text == "🏆 کاربران برتر")
async def top_users(message: Message):
    """نمایش ۱۰ کاربر برتر بر اساس امتیاز."""
    users = await get_top_users(10)
    if not users:
        await message.answer("هنوز کاربری ثبت نشده است.")
        return
    medals = ["🥇", "🥈", "🥉"] + ["🏅"] * 7
    text = "🏆 <b>۱۰ کاربر برتر</b>\n" + "━" * 14 + "\n\n"
    for i, u in enumerate(users):
        medal = medals[i] if i < len(medals) else "▫️"
        likes = await count_likes(u["user_id"])
        text += (
            f"{medal} <b>{u['name']}</b>\n"
            f"     🏅 {to_persian_digits(u['score'])} امتیاز · ❤️ {to_persian_digits(likes)}\n\n"
        )
    await message.answer(text, reply_markup=main_menu_kb())


# ============================================================
#                     دریافت سکه رایگان
# ============================================================
@router.message(F.text == "🔥 دریافت سکه رایگان")
async def free_coins(message: Message):
    """منوی دریافت سکه رایگان."""
    daily = await get_setting("daily_coin_reward", "5")
    ref = await get_setting("referral_coin_reward", "4")
    q_reward = await get_setting("question_coin_reward", "5")
    await message.answer(
        "🔥 <b>دریافت سکه رایگان</b>\n" + "━" * 14 + "\n\n"
        "می‌تونی از راه‌های زیر سکه رایگان بگیری:\n\n"
        f"🎁 <b>سکه روزانه:</b> هر ۲۴ ساعت {to_persian_digits(daily)} سکه\n"
        f"📝 <b>ثبت سوال جدید:</b> {to_persian_digits(q_reward)} سکه (پس از تایید)\n"
        f"💎 <b>دعوت از دوستان:</b> به ازای هر نفر {to_persian_digits(ref)} سکه\n",
        reply_markup=free_coins_kb(),
    )


@router.callback_query(F.data == "help:free_coins")
async def help_free_coins(call: CallbackQuery):
    """راهنمای کامل بخش سکه رایگان."""
    await safe_answer_cb(call)
    daily = await get_setting("daily_coin_reward", "5")
    ref = await get_setting("referral_coin_reward", "4")
    q_reward = await get_setting("question_coin_reward", "5")
    text = (
        "📜 <b>راهنمای دریافت سکه رایگان</b>\n" + "━" * 14 + "\n\n"
        "سکه‌ها برای شروع چت و استفاده از امکانات ویژه لازم‌اند. "
        "برای دریافت رایگان سکه چند راه داری:\n\n"
        f"🎁 <b>سکه روزانه</b>\n"
        f"هر ۲۴ ساعت یک‌بار می‌تونی {to_persian_digits(daily)} سکه رایگان بگیری. "
        "کافیه روی «دریافت سکه روزانه» بزنی. بعد از هر دریافت، باید ۲۴ ساعت صبر کنی.\n\n"
        f"💎 <b>دعوت از دوستان</b>\n"
        f"لینک اختصاصی خودت رو برای دوستانت بفرست. به ازای هر نفری که با لینک تو "
        f"ثبت‌نام کنه، <b>{to_persian_digits(ref)} سکه</b> می‌گیری. هیچ سقفی هم نداره!\n\n"
        f"📝 <b>ثبت سوال جدید</b>\n"
        f"می‌تونی سوال‌های جرأت یا حقیقت پیشنهاد بدی. بعد از تایید ادمین، "
        f"<b>{to_persian_digits(q_reward)} سکه</b> به حسابت اضافه می‌شه.\n\n"
        "💡 <i>نکته: هرچه فعال‌تر باشی، سکه بیشتری جمع می‌کنی!</i>"
    )
    await call.message.answer(text, reply_markup=ikb([
        [ib("💎 دعوت کاربران", "referral_link", PRIMARY)],
        [ib("🎁 دریافت سکه روزانه", "daily_coin", SUCCESS)],
        [ib("🔙 برگشت", "back_main", DANGER)],
    ]))


@router.callback_query(F.data == "daily_coin")
async def daily_coin(call: CallbackQuery):
    """دریافت سکه روزانه (هر ۲۴ ساعت یک بار)."""
    user = await get_user(call.from_user.id)
    now = int(time.time())
    elapsed = now - (user["last_daily"] or 0)

    if elapsed < DAILY_REWARD_INTERVAL:
        remaining = DAILY_REWARD_INTERVAL - elapsed
        hours = remaining // 3600
        minutes = (remaining % 3600) // 60
        await safe_answer_cb(
            call,
            f"⏳ سکه روزانه قبلاً دریافت شده!\n"
            f"زمان باقی‌مانده: {hours} ساعت و {minutes} دقیقه",
            show_alert=True,
        )
        return

    reward = int(await get_setting("daily_coin_reward", "5"))
    await add_coins(call.from_user.id, reward)
    await update_user(call.from_user.id, last_daily=now)
    await safe_answer_cb(call, f"🎁 {reward} سکه روزانه به حساب شما اضافه شد!", show_alert=True)


@router.callback_query(F.data == "referral_link")
async def referral_link(call: CallbackQuery):
    """نمایش لینک دعوت دوستان."""
    await safe_answer_cb(call)
    reward = await get_setting("referral_coin_reward", "4")
    link = f"https://t.me/{BOT_USERNAME}?start={call.from_user.id}"
    await call.message.answer(
        "💎 <b>دعوت از دوستان</b>\n\n"
        f"به ازای هر نفری که با لینک شما ثبت‌نام کند، <b>{reward} سکه</b> دریافت می‌کنید!\n\n"
        f"🔗 لینک دعوت شما:\n<code>{link}</code>",
    )


# ----- ثبت سوال جرأت/حقیقت -----
@router.callback_query(F.data == "submit_question")
async def submit_question_start(call: CallbackQuery, state: FSMContext):
    """شروع ثبت سوال توسط کاربر."""
    kb = ikb([
        [
            ib("🤫 حقیقت", "sq_type:truth", PRIMARY),
            ib("😈 جرأت", "sq_type:dare", DANGER),
        ],
    ])
    await safe_answer_cb(call)
    await call.message.answer("📝 نوع سوال را انتخاب کنید:", reply_markup=kb)
    await state.set_state(SubmitQuestion.q_type)


@router.callback_query(SubmitQuestion.q_type, F.data.startswith("sq_type:"))
async def submit_q_type(call: CallbackQuery, state: FSMContext):
    await safe_answer_cb(call)
    q_type = call.data.split(":")[1]
    await state.update_data(q_type=q_type)
    kb = ikb([
        [ib("😇 عادی", "sq_cat:normal:any", SUCCESS)],
        [ib("🔞 +18", "sq_cat:plus18:any", DANGER)],
    ])
    await safe_edit_text(call, "📂 دسته سوال را انتخاب کنید:", reply_markup=kb)


@router.callback_query(SubmitQuestion.q_type, F.data.startswith("sq_cat:"))
async def submit_q_cat(call: CallbackQuery, state: FSMContext):
    await safe_answer_cb(call)
    parts = call.data.split(":")
    category, gender = parts[1], parts[2]
    await state.update_data(category=category, gender=gender)
    await safe_edit_text(call, "✍️ اکنون متن سوال خود را بنویسید:")
    await state.set_state(SubmitQuestion.text)


@router.message(SubmitQuestion.text)
async def submit_q_text(message: Message, state: FSMContext, bot: Bot):
    """ثبت متن سوال و ارسال برای تایید ادمین."""
    data = await state.get_data()
    text = message.text.strip()
    if len(text) < 5:
        await message.answer("⚠️ متن سوال خیلی کوتاه است.")
        return

    await add_question(
        q_type=data["q_type"],
        text=text,
        category=data["category"],
        gender=data["gender"],
        is_approved=0,
        submitted_by=message.from_user.id,
    )
    await state.clear()
    await message.answer(
        "✅ سوال شما ثبت شد و پس از تایید ادمین، سکه دریافت خواهید کرد.",
        reply_markup=main_menu_kb(),
    )

    # اطلاع‌رسانی به ادمین‌ها در پس‌زمینه تا کاربر منتظر نماند.
    async def _notify_admins():
        from ..database import get_db
        db = await get_db()
        async with db.execute("SELECT id FROM questions ORDER BY id DESC LIMIT 1") as cur:
            row = await cur.fetchone()
        q_id = row["id"] if row else None

        q_type_fa = "حقیقت 🤫" if data["q_type"] == "truth" else "جرأت 😈"
        for admin_id in ADMIN_IDS:
            try:
                await bot.send_message(
                    admin_id,
                    f"📝 <b>سوال جدید برای تایید</b>\n\n"
                    f"نوع: {q_type_fa}\n"
                    f"دسته: {data['category']}\n"
                    f"متن: {text}",
                    reply_markup=pending_question_kb(q_id) if q_id else None,
                )
            except Exception:
                pass

    fire_and_forget(_notify_admins())


# ============================================================
#                خرید سکه با «استارز تلگرام» (⭐️ XTR)
# ============================================================
# پرداخت کاملاً داخل تلگرام و با ارز داخلی «استارز» انجام می‌شود.
# جریان رسمی تلگرام:
#   1) ارسال فاکتور با sendInvoice و currency="XTR" و provider_token="" (کالای دیجیتال)
#   2) دریافت pre_checkout_query و تایید آن ظرف حداکثر ۱۰ ثانیه
#   3) دریافت رویداد successful_payment → افزودن سکه به حساب کاربر
#   payload فاکتور به شکل "coins:<مقدار>:<آیدی کاربر>" کد می‌شود تا
#   هنگام تایید پرداخت دقیقاً همان تعداد سکه به همان کاربر اضافه شود.

# نگاشت تعداد سکه → کلید قیمت استارز (برای اعتبارسنجی مبلغ فاکتور)
_STAR_PRICE_KEYS = {coins: star_key for coins, _toman_key, star_key in COIN_PACKAGES}


async def _star_price_for(coins: int) -> int:
    """قیمت یک بسته بر حسب استارز را از تنظیمات می‌خواند (پیش‌فرض منطقی)."""
    star_key = _STAR_PRICE_KEYS.get(coins)
    if not star_key:
        return 0
    try:
        return int(await get_setting(star_key, "0"))
    except (ValueError, TypeError):
        return 0


@router.message(F.text == "💰 خرید سکه")
async def buy_coins_menu(message: Message):
    """نمایش بسته‌های خرید سکه با قیمت بر حسب استارز تلگرام."""
    packages = []
    for coins, _toman_key, star_key in COIN_PACKAGES:
        stars = await get_setting(star_key, "0")
        packages.append((coins, stars))
    # لینک سایت پیشنهادی برای تهیهٔ استارز (درخواست کارفرما) — از پنل ادمین قابل ویرایش
    star_shop_url = await get_setting("star_shop_url", "")
    shop_hint = (
        "\n🛒 اگر استارز نداری، از دکمهٔ «تهیهٔ استارز» زیر استفاده کن."
        if star_shop_url else ""
    )
    await message.answer(
        "💰 <b>خرید سکه با استارز تلگرام ⭐️</b>\n" + "━" * 14 + "\n\n"
        "یکی از بسته‌های زیر را انتخاب کن. پرداخت مستقیماً و امن "
        "با <b>استارز تلگرام</b> انجام می‌شود و سکه‌ها بلافاصله به حسابت اضافه می‌شوند. 🚀\n\n"
        "<i>برای تهیه استارز کافیست هنگام پرداخت روی دکمه پرداخت بزنی.</i>"
        + shop_hint,
        reply_markup=buy_coins_kb(packages, star_shop_url=star_shop_url),
    )


@router.callback_query(F.data == "buy_back")
async def buy_back(call: CallbackQuery):
    """بستن منوی خرید سکه."""
    await safe_answer_cb(call)
    try:
        await call.message.delete()
    except Exception:
        pass


@router.callback_query(F.data.startswith("buy:"))
async def buy_coin_package(call: CallbackQuery, bot: Bot):
    """ارسال فاکتور پرداخت با استارز تلگرام برای بسته انتخاب‌شده."""
    try:
        coins = int(call.data.split(":")[1])
    except (ValueError, IndexError):
        await safe_answer_cb(call, "⚠️ بسته نامعتبر است.", show_alert=True)
        return

    stars = await _star_price_for(coins)
    if stars <= 0:
        await safe_answer_cb(
            call,
            "⚠️ قیمت این بسته تنظیم نشده است. لطفاً با پشتیبانی هماهنگ کنید.",
            show_alert=True,
        )
        return

    # payload امن برای تطبیق پرداخت با کاربر و بسته
    payload = f"coins:{coins}:{call.from_user.id}"

    try:
        await bot.send_invoice(
            chat_id=call.from_user.id,
            title=f"خرید {coins} سکه",
            description=f"دریافت {coins} سکه برای استفاده در ربات «{BOT_USERNAME}».",
            payload=payload,
            # برای پرداخت با استارز: provider_token خالی و currency برابر XTR
            provider_token="",
            currency="XTR",
            prices=[LabeledPrice(label=f"{coins} سکه", amount=stars)],
            start_parameter="buy-coins",
        )
        await safe_answer_cb(call, "💳 فاکتور پرداخت ارسال شد.")
    except Exception:
        await safe_answer_cb(
            call,
            "⚠️ ارسال فاکتور پرداخت ناموفق بود. بعداً دوباره تلاش کن.",
            show_alert=True,
        )


# ---- مرحله ۲: تایید پیش از پرداخت (باید ظرف ۱۰ ثانیه پاسخ داده شود) ----
@router.pre_checkout_query()
async def process_pre_checkout(pre_checkout: PreCheckoutQuery):
    """تایید همه فاکتورهای معتبر سکه قبل از کسر استارز از کاربر."""
    payload = pre_checkout.invoice_payload or ""
    ok = payload.startswith("coins:")
    await pre_checkout.answer(
        ok=ok,
        error_message=None if ok else "این فاکتور دیگر معتبر نیست. لطفاً دوباره تلاش کن.",
    )


# ---- مرحله ۳: پرداخت موفق → افزودن سکه ----
@router.message(F.successful_payment)
async def process_successful_payment(message: Message):
    """افزودن سکه به حساب کاربر پس از پرداخت موفق با استارز."""
    sp = message.successful_payment
    payload = sp.invoice_payload or ""

    coins = 0
    parts = payload.split(":")
    if len(parts) == 3 and parts[0] == "coins":
        try:
            coins = int(parts[1])
        except ValueError:
            coins = 0

    if coins <= 0:
        await message.answer(
            "⚠️ پرداخت دریافت شد اما در پردازش بسته مشکلی پیش آمد. با پشتیبانی تماس بگیر."
        )
        return

    await add_coins(message.from_user.id, coins)
    user = await get_user(message.from_user.id)
    new_balance = user["coins"] if user else coins

    # ذخیره شناسه تراکنش برای امکان بازگشت وجه (refund) در آینده
    charge_id = getattr(sp, "telegram_payment_charge_id", "") or ""
    if charge_id:
        try:
            await add_game_history(
                message.from_user.id,
                "payment",
                f"خرید {coins} سکه — تراکنش {charge_id}",
            )
        except Exception:
            pass

    await message.answer(
        "✅ <b>پرداخت با موفقیت انجام شد!</b>\n" + "━" * 14 + "\n\n"
        f"💎 <b>{to_persian_digits(coins)} سکه</b> به حسابت اضافه شد.\n"
        f"💰 موجودی فعلی: <b>{to_persian_digits(new_balance)} سکه</b>\n\n"
        "ممنون از خریدت! 🌹",
        reply_markup=main_menu_kb(),
    )
