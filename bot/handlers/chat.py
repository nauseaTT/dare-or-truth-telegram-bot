"""
هندلر محیط چت ناشناس
=====================
سناریوها:
  1) انتقال انواع پیام (متن، رسانه، ویس، استیکر و...) بین دو طرف
  2) پشتیبانی از ریپلای و ادیت آنی پیام‌ها
  3) دکمه «مشاهده پروفایل حریف» + درخواست دوستی + لایک + بلاک
  4) لغو چت و اطلاع به طرف مقابل

نکته: این هندلر باید با اولویت پایین‌تر (آخرین Router) ثبت شود تا فقط
پیام‌های کاربرانِ در حال چت را بگیرد و با منوها تداخل نکند.

Developed by nauseatt
"""

from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery

from ..database import (
    get_user, get_partner_id, close_room, add_like, count_likes,
    add_friend_request, block_user,
)
from ..keyboards.reply import main_menu_kb, in_chat_kb
from ..keyboards.inline import partner_profile_kb
from ..utils.helpers import format_profile, _row_get, safe_answer_cb, fire_and_forget

router = Router()

# نگهداری نگاشت پیام‌ها برای پشتیبانی از ریپلای و ادیت
# ساختار: { (sender_id, sender_msg_id): (partner_id, partner_msg_id) }
message_map: dict[tuple[int, int], tuple[int, int]] = {}


# ============================================================
#               فیلتر: آیا کاربر در حال چت است؟
# ============================================================
async def _is_chatting(user_id: int) -> bool:
    user = await get_user(user_id)
    return bool(user and user["chat_state"] == "chatting")


# ============================================================
#               مشاهده پروفایل پارتنر
# ============================================================
@router.message(F.text == "👤 مشاهده پروفایل حریف")
async def view_partner_profile(message: Message):
    """نمایش پروفایل پارتنر چت همراه دکمه‌های لایک و دوستی."""
    if not await _is_chatting(message.from_user.id):
        return
    partner_id = await get_partner_id(message.from_user.id)
    if not partner_id:
        await message.answer("⚠️ چت فعالی یافت نشد.", reply_markup=main_menu_kb())
        return
    partner = await get_user(partner_id)
    likes = await count_likes(partner_id)
    text = "👤 <b>پروفایل حریف شما:</b>\n\n" + format_profile(partner, likes, show_bio=True)
    photo_id = _row_get(partner, "photo_id", "")
    if photo_id:
        try:
            await message.answer_photo(photo_id, caption=text,
                                       reply_markup=partner_profile_kb(partner_id))
            return
        except Exception:
            pass
    await message.answer(text, reply_markup=partner_profile_kb(partner_id))


@router.callback_query(F.data.startswith("like:"))
async def like_partner(call: CallbackQuery):
    """ثبت لایک برای پارتنر."""
    target_id = int(call.data.split(":")[1])
    ok = await add_like(call.from_user.id, target_id)
    if ok:
        await safe_answer_cb(call, "❤️ لایک شما ثبت شد!", show_alert=True)

        # افزایش امتیاز و اطلاع‌رسانی در پس‌زمینه (کاربر منتظر نمی‌ماند)
        async def _reward_and_notify():
            from ..database import add_score
            await add_score(target_id, 1)
            try:
                await call.bot.send_message(target_id, "❤️ حریف چت شما را لایک کرد!")
            except Exception:
                pass

        fire_and_forget(_reward_and_notify())
    else:
        await safe_answer_cb(call, "⚠️ شما قبلاً این کاربر را لایک کرده‌اید.", show_alert=True)


@router.callback_query(F.data.startswith("friendreq:"))
async def friend_request(call: CallbackQuery, bot: Bot):
    """ارسال درخواست دوستی به پارتنر."""
    target_id = int(call.data.split(":")[1])
    ok = await add_friend_request(call.from_user.id, target_id)
    if ok:
        await safe_answer_cb(call, "✅ درخواست دوستی ارسال شد!", show_alert=True)

        async def _notify():
            me = await get_user(call.from_user.id)
            try:
                await bot.send_message(
                    target_id,
                    f"➕ <b>حریف چت شما درخواست دوستی داده است!</b>\n"
                    f"یوزرنیم او: @{me['username'] if me['username'] else 'ندارد'}",
                )
            except Exception:
                pass

        fire_and_forget(_notify())
    else:
        await safe_answer_cb(call, "⚠️ قبلاً درخواست داده‌اید.", show_alert=True)


@router.callback_query(F.data.startswith("blockuser:"))
async def block_partner(call: CallbackQuery, bot: Bot):
    """بلاک کردن پارتنر؛ در صورت چت فعال، چت بسته می‌شود."""
    target_id = int(call.data.split(":")[1])
    ok = await block_user(call.from_user.id, target_id)

    # اگر در حال چت با همین کاربر هستیم، چت را ببند
    partner_id = await get_partner_id(call.from_user.id)
    if partner_id == target_id:
        me = await get_user(call.from_user.id)
        room_id = _row_get(me, "current_room", None)
        if room_id:
            await close_room(room_id)
            try:
                await bot.send_message(
                    target_id,
                    "😒 طرف مقابل بازیو کنسول کرد!",
                    reply_markup=main_menu_kb(),
                )
            except Exception:
                pass
            await call.message.answer("🚫 کاربر بلاک شد و چت بسته شد.", reply_markup=main_menu_kb())

    if ok:
        await safe_answer_cb(call, "🚫 کاربر با موفقیت بلاک شد.", show_alert=True)
    else:
        await safe_answer_cb(call, "⚠️ این کاربر از قبل در لیست بلاک شما بود.", show_alert=True)


# ============================================================
#               لغو چت
# ============================================================
@router.message(F.text == "❌ پایان چت")
async def cancel_chat(message: Message, bot: Bot):
    """لغو چت و اطلاع به طرف مقابل."""
    user_id = message.from_user.id
    if not await _is_chatting(user_id):
        await message.answer("⚠️ شما در چتی نیستید.", reply_markup=main_menu_kb())
        return

    partner_id = await get_partner_id(user_id)
    user = await get_user(user_id)
    room_id = user["current_room"]

    # بستن اتاق
    await close_room(room_id)

    # اطلاع به خود کاربر
    await message.answer("✅ چت بسته شد.", reply_markup=main_menu_kb())

    # اطلاع به طرف مقابل با پیام مخصوص
    if partner_id:
        try:
            await bot.send_message(
                partner_id,
                "😒 طرف مقابل بازیو کنسول کرد!",
                reply_markup=main_menu_kb(),
            )
        except Exception:
            pass


# ============================================================
#               انتقال پیام‌ها (متن و رسانه)
# ============================================================
@router.message(F.text & ~F.text.startswith("/"))
async def relay_text(message: Message, bot: Bot):
    """
    انتقال پیام متنی به طرف مقابل (با پشتیبانی از ریپلای).
    این هندلر فقط برای کاربرانِ در حال چت اجرا می‌شود.
    """
    user_id = message.from_user.id
    if not await _is_chatting(user_id):
        return  # اجازه می‌دهیم سایر هندلرها (در صورت وجود) پردازش کنند

    partner_id = await get_partner_id(user_id)
    if not partner_id:
        await message.answer("⚠️ چت فعالی یافت نشد.", reply_markup=main_menu_kb())
        return

    # بررسی ریپلای: اگر روی پیامی ریپلای شده، معادل آن را در سمت پارتنر پیدا می‌کنیم
    reply_to = _resolve_reply(user_id, message)

    sent = await bot.send_message(
        partner_id, message.text, reply_to_message_id=reply_to
    )
    # ذخیره نگاشت برای ادیت و ریپلای بعدی
    _store_map(user_id, message.message_id, partner_id, sent.message_id)


@router.message(~F.text)
async def relay_media(message: Message, bot: Bot):
    """
    انتقال انواع رسانه (عکس، ویدیو، ویس، استیکر، فایل، گیف و...) به طرف مقابل.
    از copy_message برای حفظ نوع رسانه استفاده می‌شود.
    """
    user_id = message.from_user.id
    if not await _is_chatting(user_id):
        return

    partner_id = await get_partner_id(user_id)
    if not partner_id:
        await message.answer("⚠️ چت فعالی یافت نشد.", reply_markup=main_menu_kb())
        return

    reply_to = _resolve_reply(user_id, message)

    try:
        sent = await bot.copy_message(
            chat_id=partner_id,
            from_chat_id=user_id,
            message_id=message.message_id,
            reply_to_message_id=reply_to,
        )
        _store_map(user_id, message.message_id, partner_id, sent.message_id)
    except Exception:
        await message.answer("⚠️ ارسال این نوع پیام ممکن نشد.")


# ============================================================
#               ادیت آنی پیام برای طرف مقابل
# ============================================================
@router.edited_message()
async def relay_edit(message: Message, bot: Bot):
    """وقتی کاربر پیامش را ادیت می‌کند، نسخه طرف مقابل هم ادیت می‌شود."""
    user_id = message.from_user.id
    if not await _is_chatting(user_id):
        return

    key = (user_id, message.message_id)
    if key not in message_map:
        return
    partner_id, partner_msg_id = message_map[key]

    try:
        if message.text:
            await bot.edit_message_text(
                text=message.text, chat_id=partner_id, message_id=partner_msg_id
            )
        elif message.caption is not None:
            await bot.edit_message_caption(
                caption=message.caption, chat_id=partner_id, message_id=partner_msg_id
            )
    except Exception:
        pass


# ============================================================
#               توابع کمکی نگاشت پیام
# ============================================================
def _store_map(sender_id: int, sender_msg_id: int, partner_id: int, partner_msg_id: int):
    """ذخیره نگاشت دوطرفه پیام‌ها."""
    message_map[(sender_id, sender_msg_id)] = (partner_id, partner_msg_id)
    message_map[(partner_id, partner_msg_id)] = (sender_id, sender_msg_id)


def _resolve_reply(user_id: int, message: Message):
    """
    اگر کاربر روی پیامی ریپلای کرده، آیدی معادل آن در سمت پارتنر را برمی‌گرداند.
    """
    if not message.reply_to_message:
        return None
    key = (user_id, message.reply_to_message.message_id)
    if key in message_map:
        return message_map[key][1]
    return None
