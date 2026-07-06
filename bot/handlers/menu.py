"""
هندلر منوی اصلی، راهنما و پشتیبانی
====================================
راهنما به‌صورت یک منوی تعاملی و حرفه‌ای طراحی شده تا کاربر بتواند
هر بخش را جداگانه و کامل ببیند.

Developed by nauseatt
"""

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from ..keyboards.reply import main_menu_kb
from ..keyboards.ui import ib, ikb, PRIMARY, SUCCESS, DANGER
from ..database import get_setting
from ..config import BOT_NAME, BOT_USERNAME
from ..utils.helpers import safe_edit_text, safe_answer_cb

router = Router()


# ============================================================
#                     ناوبری عمومی
# ============================================================
@router.message(F.text == "🔙 بازگشت به منوی اصلی")
@router.message(F.text == "🔙 انصراف")
async def back_to_main(message: Message, state: FSMContext):
    """بازگشت به منوی اصلی از هر بخش."""
    await state.clear()
    await message.answer("🏠 به منوی اصلی بازگشتید.", reply_markup=main_menu_kb())


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    """لغو هر عملیات جاری و بازگشت به منوی اصلی."""
    await state.clear()
    await message.answer("✅ عملیات لغو شد.", reply_markup=main_menu_kb())


@router.message(Command("menu"))
async def cmd_menu(message: Message, state: FSMContext):
    """نمایش منوی اصلی."""
    await state.clear()
    await message.answer("🏠 منوی اصلی:", reply_markup=main_menu_kb())


# ============================================================
#                     منوی راهنما (تعاملی)
# ============================================================
def _help_menu_kb() -> "InlineKeyboardMarkup":
    """منوی دکمه‌ای راهنما — هر بخش جداگانه."""
    return ikb([
        [ib("🎲 بازی با ناشناس", "help:anon", PRIMARY)],
        [ib("🚀 چت و بازی پیشرفته", "help:adv", PRIMARY)],
        [ib("🎳 بازی با دوستان", "help:friends", PRIMARY)],
        [ib("👤 پروفایل و امکانات آن", "help:profile", PRIMARY)],
        [ib("🏆 کاربران برتر", "help:top", PRIMARY)],
        [ib("🔥 دریافت سکه رایگان", "help:free_coins", SUCCESS)],
        [ib("💰 خرید سکه", "help:buy", PRIMARY)],
        [ib("☎️ پشتیبانی", "help:support", SUCCESS)],
    ])


def _help_back_kb() -> "InlineKeyboardMarkup":
    """دکمه بازگشت به فهرست راهنما."""
    return ikb([[ib("🔙 بازگشت به فهرست راهنما", "help:menu", DANGER)]])


def _help_intro(name: str) -> str:
    return (
        f"📜 <b>راهنمای کامل ربات «{name}»</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "به مرکز راهنمای ربات خوش اومدی! 🌹\n"
        "برای دیدن توضیح کامل هر بخش، روی دکمه‌ی مربوط به اون بزن 👇"
    )


@router.message(Command("help"))
@router.message(F.text == "📜 راهنمای بازی")
async def help_handler(message: Message):
    """نمایش فهرست راهنمای تعاملی ربات."""
    await message.answer(_help_intro(BOT_NAME), reply_markup=_help_menu_kb())


@router.callback_query(F.data == "help:menu")
async def help_menu_cb(call: CallbackQuery):
    """بازگشت به فهرست راهنما."""
    await safe_answer_cb(call)
    await safe_edit_text(call, _help_intro(BOT_NAME), reply_markup=_help_menu_kb())


# متن‌های راهنمای هر بخش
_HELP_TEXTS = {
    "anon": (
        "🎲 <b>بازی با ناشناس</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "به‌صورت کاملاً ناشناس با کاربران دیگر چت کن!\n\n"
        "▫️ روی «🎲 بازی با ناشناس» بزن\n"
        "▫️ جنسیت حریف رو انتخاب کن (فقط دختر / فقط پسر / حریف شانسی)\n"
        "▫️ وارد صف هوشمند می‌شی و به‌محض پیدا شدن حریف، چت شروع می‌شه\n\n"
        "در طول چت می‌تونی پروفایل حریف رو ببینی، لایک کنی، درخواست دوستی بدی "
        "یا در صورت نیاز کاربر رو بلاک کنی. 💙"
    ),
    "adv": (
        "🚀 <b>چت و بازی پیشرفته</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "حریف دلخواهت رو با فیلترهای دقیق پیدا کن:\n\n"
        "▫️ <b>جنسیت هدف</b> (دختر / پسر / بی‌تفاوت)\n"
        "▫️ <b>بازه سنی</b> (حداقل و حداکثر سن)\n"
        "▫️ <b>آخرین زمان حضور</b> (مثلاً فقط افراد آنلاین)\n"
        "▫️ <b>اولویت نمایش</b> (جدیدترین آنلاین‌ها، کمترین/بیشترین سن)\n\n"
        "بعد از تنظیم فیلترها، لیست کاربران واجد شرایط نمایش داده می‌شه و "
        "با زدن روی هر نفر، براش درخواست چت ارسال می‌شه. 🎯"
    ),
    "friends": (
        "🎳 <b>بازی با دوستان</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "دو راه برای بازی با دوستان داری:\n\n"
        "🤝 <b>دعوت دوستان به ربات</b>\n"
        "روی «🎳 بازی با دوستان» و سپس «🤝 دعوت دوستان به ربات» بزن. "
        "تلگرام لیست چت‌هات رو باز می‌کنه؛ یکی از دوستانت رو انتخاب کن. "
        f"تلگرام پیویِ همون دوست رو باز می‌کنه و یوزرنیم ربات (@{BOT_USERNAME}) "
        "براش آماده می‌شه — فقط بفرستش تا دوستت بتونه ربات رو باز کنه. ✨\n\n"
        "🎮 <b>شروع کارت بازی گروهی</b>\n"
        "با دکمهٔ «🎮 شروع کارت بازی در یک چت / گروه»، یک کارت بازی جرأت یا حقیقت "
        "در گروه یا چت دلخواهت ساخته می‌شه و دوستانت با «من پایه‌ام» وارد بازی می‌شن!\n\n"
        "💡 همه‌چیز با دکمه انجام می‌شه و نیازی به تایپ دستی نیست. 🎉"
    ),
    "profile": (
        "👤 <b>پروفایل شما</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "از بخش پروفایل می‌تونی:\n\n"
        "▫️ <b>نمایش / ویرایش پروفایل:</b> تغییر نام، سن، جنسیت، <b>عکس پروفایل</b> و بیوگرافی\n"
        "▫️ <b>لیست دوستان:</b> دوستانی که اضافه کردی\n"
        "▫️ <b>تاریخچه بازی:</b> فعالیت‌های اخیرت\n"
        "▫️ <b>لایک‌ها:</b> کسانی که تو رو لایک کردن\n"
        "▫️ <b>لیست بلاک‌ها:</b> مدیریت و آنبلاک کاربران\n"
        "▫️ <b>حالت سایلنت:</b> برای مدتی در جستجوها نمایش داده نشی\n"
        "▫️ <b>اعلان‌ها:</b> روشن/خاموش کردن نوتیفیکیشن‌ها\n\n"
        "همه‌ی این امکانات با دکمه‌های ساده در دسترسن. ✨"
    ),
    "top": (
        "🏆 <b>کاربران برتر</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "جدول ۱۰ کاربر برتر بر اساس امتیاز نمایش داده می‌شه.\n\n"
        "هرچه بیشتر بازی کنی و فعال باشی، امتیاز بیشتری می‌گیری و "
        "جایگاهت در جدول بالاتر می‌ره. 🥇🥈🥉"
    ),
    "buy": (
        "💰 <b>خرید سکه با استارز تلگرام ⭐️</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "برای استفاده از امکانات ویژه به سکه نیاز داری.\n"
        "از این بخش می‌تونی بسته‌های مختلف سکه رو ببینی و مستقیماً "
        "با <b>استارز تلگرام</b> (⭐️) به‌صورت کاملاً امن و آنی پرداخت کنی.\n\n"
        "▫️ یک بسته رو انتخاب کن\n"
        "▫️ روی دکمه پرداخت تلگرام بزن و استارز رو پرداخت کن\n"
        "▫️ سکه‌ها بلافاصله به حسابت اضافه می‌شن! 🚀\n\n"
        "💡 اگه دوست داری رایگان سکه بگیری، حتماً بخش «🔥 دریافت سکه رایگان» رو ببین!"
    ),
}


@router.callback_query(F.data.in_({f"help:{k}" for k in _HELP_TEXTS}))
async def help_section(call: CallbackQuery):
    """نمایش توضیح کامل هر بخش راهنما."""
    key = call.data.split(":")[1]
    text = _HELP_TEXTS.get(key, "راهنمای این بخش در دسترس نیست.")
    await safe_answer_cb(call)
    await safe_edit_text(call, text, reply_markup=_help_back_kb())


@router.callback_query(F.data == "help:support")
async def help_support_cb(call: CallbackQuery):
    """راهنمای پشتیبانی."""
    support = await get_setting("support_username", "@Support")
    text = (
        "☎️ <b>پشتیبانی ربات</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "اگر سوال، مشکل یا پیشنهادی داری، با پشتیبانی در ارتباط باش:\n\n"
        f"👤 آیدی پشتیبانی: {support}\n\n"
        "⏱ پاسخگویی: همه‌روزه از ۹ صبح تا ۱۲ شب\n\n"
        "<i>تیم ما همیشه آماده کمک به شماست 💙</i>"
    )
    await safe_answer_cb(call)
    await safe_edit_text(call, text, reply_markup=_help_back_kb())


# ============================================================
#                     بازگشت با دکمه شیشه‌ای
# ============================================================
@router.callback_query(F.data == "back_main")
async def cb_back_main(call: CallbackQuery):
    """بازگشت به منوی اصلی از طریق دکمه شیشه‌ای."""
    await safe_answer_cb(call)
    try:
        await call.message.delete()
    except Exception:
        pass
    await call.message.answer("🏠 منوی اصلی:", reply_markup=main_menu_kb())
