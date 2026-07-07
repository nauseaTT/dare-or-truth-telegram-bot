"""
هندلر شروع، جوین اجباری و ثبت‌نام
==================================
سناریوها:
  1) دستور /start (با یا بدون پارامتر رفرال)
  2) بررسی جوین اجباری (در صورت فعال بودن)
  3) فرآیند ثبت‌نام چندمرحله‌ای: نام → جنسیت → سن

Developed by nauseatt
"""

from aiogram import Router, F, Bot
from aiogram.filters import CommandStart, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from ..database import (
    get_user, create_user, update_user, add_coins, get_setting,
)
from ..states.states import Registration
from ..keyboards.reply import main_menu_kb, gender_kb, remove_kb
from ..keyboards.inline import join_channels_kb
from ..utils.join_check import check_user_joined, get_sponsor_channels
from ..utils.helpers import safe_answer_cb
from ..config import MIN_AGE, MAX_AGE, BOT_NAME

router = Router()


def _default_welcome(name: str) -> str:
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


def _parse_referral(args: str | None, user_id: int):
    """پشتیبانی از فرمت‌های رفرال: 123 و user_123."""
    if not args:
        return None
    raw = args.strip()
    if raw.startswith("user_"):
        raw = raw[len("user_"):]
    if raw.isdigit():
        ref_id = int(raw)
        if ref_id != user_id:
            return ref_id
    return None


# ============================================================
#                     دستور /start
# ============================================================
@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject, state: FSMContext, bot: Bot):
    """مدیریت ورود کاربر و پردازش لینک رفرال."""
    await state.clear()
    user_id = message.from_user.id
    username = message.from_user.username or ""

    # ---------- پردازش پارامتر رفرال ----------
    referred_by = _parse_referral(command.args, user_id)

    existing = await get_user(user_id)
    if existing is None:
        await create_user(user_id, username, referred_by)
    else:
        # به‌روزرسانی یوزرنیم در صورت تغییر
        await update_user(user_id, username=username)

    # ---------- بررسی جوین اجباری ----------
    if not await check_user_joined(bot, user_id):
        await _show_join_prompt(message)
        return

    # ---------- بررسی ثبت‌نام ----------
    user = await get_user(user_id)
    if user and user["is_registered"]:
        await _send_welcome_back(message, user["name"])
    else:
        await start_registration(message, state)


async def _show_join_prompt(message: Message):
    """نمایش پیام جوین اجباری با ظاهر زیبا."""
    channels = await get_sponsor_channels()
    await message.answer(
        "🔐 <b>عضویت اجباری</b>\n\n"
        "برای استفاده از تمام امکانات ربات، ابتدا در کانال‌های زیر عضو شوید.\n"
        "این کانال‌ها به ما کمک می‌کنند تا همیشه بهترین کیفیت سرویس را ارائه دهیم 💙\n\n"
        "پس از عضویت، روی دکمه <b>«✅ عضو شدم»</b> بزنید.",
        reply_markup=join_channels_kb(channels),
    )


async def _send_welcome_back(message: Message, name: str):
    """خوش‌آمدگویی به کاربر ثبت‌نام‌شده."""
    custom = await get_setting("welcome_text", "")
    text = custom.replace("{name}", name) if custom.strip() else _default_welcome(name)
    await message.answer(text, reply_markup=main_menu_kb())


# ============================================================
#                     بررسی جوین (callback)
# ============================================================
@router.callback_query(F.data == "check_join")
async def check_join_callback(call: CallbackQuery, state: FSMContext, bot: Bot):
    """بررسی مجدد عضویت پس از کلیک روی «عضو شدم»."""
    user_id = call.from_user.id
    if await check_user_joined(bot, user_id):
        try:
            await call.message.delete()
        except Exception:
            pass
        user = await get_user(user_id)
        await safe_answer_cb(call, "✅ عضویت شما تایید شد!")
        if user and user["is_registered"]:
            await _send_welcome_back(call.message, user["name"])
        else:
            await start_registration(call.message, state)
    else:
        await safe_answer_cb(
            call,
            "❌ هنوز در همه کانال‌ها عضو نشده‌اید!\nلطفاً ابتدا عضو شوید و دوباره تلاش کنید.",
            show_alert=True,
        )


# ============================================================
#                     فرآیند ثبت‌نام (نام اول)
# ============================================================
async def start_registration(message: Message, state: FSMContext):
    """شروع مرحله اول ثبت‌نام: دریافت نام."""
    await message.answer(
        f"👋 <b>به ربات «{BOT_NAME}» خوش اومدی!</b>\n\n"
        "بیا اول یه <b>اسم نمایشی</b> برای خودت انتخاب کن 👇\n"
        "<i>(این اسمی هست که بقیه کاربران می‌بینن — می‌تونی اسم واقعی یا مستعار بذاری)</i>",
        reply_markup=remove_kb,
    )
    await state.set_state(Registration.name)


@router.message(Registration.name, F.text)
async def reg_name(message: Message, state: FSMContext):
    """دریافت نام و رفتن به مرحله جنسیت."""
    name = message.text.strip()
    if len(name) < 2 or len(name) > 30:
        await message.answer("⚠️ نام باید بین ۲ تا ۳۰ کاراکتر باشد. دوباره وارد کنید:")
        return
    await state.update_data(name=name)
    await message.answer(
        f"✅ خوشبختم <b>{name}</b>!\n\n"
        "حالا <b>جنسیتت</b> رو انتخاب کن 👇",
        reply_markup=gender_kb(),
    )
    await state.set_state(Registration.gender)


@router.message(Registration.gender, F.text.in_(["🙋🏻‍♂️ پسر", "🙋🏻‍♀️ دختر"]))
async def reg_gender(message: Message, state: FSMContext):
    """دریافت جنسیت و رفتن به مرحله سن."""
    gender = "male" if "پسر" in message.text else "female"
    await state.update_data(gender=gender)
    await message.answer(
        "🎂 <b>چند سالته؟</b>\n"
        "<i>(فقط عدد وارد کن، مثلاً: 22)</i>",
        reply_markup=remove_kb,
    )
    await state.set_state(Registration.age)


@router.message(Registration.gender)
async def reg_gender_invalid(message: Message):
    """خطای انتخاب جنسیت."""
    await message.answer("⚠️ لطفاً از روی دکمه‌ها جنسیت را انتخاب کنید.", reply_markup=gender_kb())


@router.message(Registration.age, F.text)
async def reg_age(message: Message, state: FSMContext):
    """دریافت سن و تکمیل ثبت‌نام."""
    if not message.text.strip().isdigit():
        await message.answer("⚠️ لطفاً فقط عدد وارد کنید:")
        return
    age = int(message.text)
    # محدودیت سنی واقعی برداشته شده؛ فقط یک بازه‌ی منطقی بسیار باز بررسی می‌شود.
    if age < MIN_AGE or age > MAX_AGE:
        await message.answer(f"⚠️ لطفاً یک سن معتبر وارد کنید (بین {MIN_AGE} تا {MAX_AGE}):")
        return

    data = await state.get_data()
    await update_user(
        message.from_user.id,
        name=data["name"],
        gender=data["gender"],
        age=age,
        is_registered=1,
        username=message.from_user.username or "",
    )

    # ---------- پاداش رفرال ----------
    user = await get_user(message.from_user.id)
    if user and user["referred_by"]:
        reward = int(await get_setting("referral_coin_reward", "4"))
        await add_coins(user["referred_by"], reward)
        try:
            await message.bot.send_message(
                user["referred_by"],
                f"🎉 یک کاربر جدید با لینک دعوت شما ثبت‌نام کرد!\n"
                f"💰 <b>{reward} سکه</b> به حساب شما اضافه شد.",
            )
        except Exception:
            pass

    # ---------- هدیه خوش‌آمد ----------
    await add_coins(message.from_user.id, 5)
    await message.answer(
        "✅ <b>ثبت‌نامت با موفقیت تکمیل شد!</b>\n\n"
        "🎁 برای شروع، <b>۵ سکه</b> هدیه‌ی خوش‌آمدگویی به حسابت اضافه شد!\n\n"
        + _default_welcome(data["name"]),
        reply_markup=main_menu_kb(),
    )
    await state.clear()
