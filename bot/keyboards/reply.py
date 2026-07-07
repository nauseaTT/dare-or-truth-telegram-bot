"""
کیبوردهای Reply (دکمه‌های پایین صفحه) — با رنگ‌بندی حرفه‌ای
============================================================
از استایل‌های رنگی Bot API 9.4+ برای زیباتر شدن رابط کاربری استفاده شده است.
الگوی ثابت رنگ:
  • سبز (SUCCESS)  → اقدامات مثبت/شروع (بازی، سکه رایگان)
  • آبی (PRIMARY)  → اقدامات اصلی و ناوبری
  • قرمز (DANGER)  → لغو/پایان/بازگشت

Developed by nauseatt
"""

from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from .ui import rb, rkb, PRIMARY, SUCCESS, DANGER

# حذف کیبورد
remove_kb = ReplyKeyboardRemove()


def main_menu_kb() -> ReplyKeyboardMarkup:
    """منوی اصلی ربات با دکمه‌های رنگی (مطابق طرح کارفرما)."""
    return rkb(
        [
            [rb("🚀 چت و بازی پیشرفته", PRIMARY)],
            [rb("🎳 بازی با دوستان", SUCCESS), rb("🎲 بازی با ناشناس", SUCCESS)],
            [rb("💰 خرید سکه", PRIMARY)],
            [rb("👤 پروفایل شما", PRIMARY), rb("🏆 کاربران برتر", PRIMARY)],
            [rb("🔥 دریافت سکه رایگان", SUCCESS)],
            [rb("📜 راهنمای بازی", PRIMARY)],
        ],
        placeholder="یک گزینه را انتخاب کنید…",
    )


def anonymous_game_menu_kb() -> ReplyKeyboardMarkup:
    """منوی انتخاب نوع حریف در بخش بازی با ناشناس."""
    return rkb(
        [
            [rb("🙋🏻‍♀️ فقط دختر", PRIMARY), rb("🙋🏻‍♂️ فقط پسر", PRIMARY)],
            [rb("🔍 حریف شانسی", SUCCESS)],
            [rb("🔙 بازگشت به منوی اصلی", DANGER)],
        ],
        placeholder="نوع حریف را انتخاب کنید…",
    )


def in_queue_kb() -> ReplyKeyboardMarkup:
    """کیبورد حالت انتظار در صف."""
    return rkb(
        [
            [rb("🚀 چت و بازی پیشرفته", PRIMARY)],
            [rb("❌ انصراف از جستجو", DANGER)],
        ],
        placeholder="در حال جستجوی حریف…",
    )


def in_chat_kb() -> ReplyKeyboardMarkup:
    """کیبورد داخل محیط چت ناشناس."""
    return rkb(
        [
            [rb("👤 مشاهده پروفایل حریف", PRIMARY)],
            [rb("❌ پایان چت", DANGER)],
        ],
        placeholder="پیام خود را بنویسید…",
    )


def gender_kb() -> ReplyKeyboardMarkup:
    """انتخاب جنسیت در ثبت‌نام."""
    return rkb(
        [
            [rb("🙋🏻‍♂️ پسر", PRIMARY), rb("🙋🏻‍♀️ دختر", DANGER)],
        ],
        placeholder="جنسیت خود را انتخاب کنید…",
    )


def cancel_kb() -> ReplyKeyboardMarkup:
    """دکمه انصراف عمومی."""
    return rkb([[rb("🔙 انصراف", DANGER)]], placeholder="…")


def skip_cancel_kb() -> ReplyKeyboardMarkup:
    """دکمه رد کردن یا انصراف (برای فیلدهای اختیاری مثل بیو/عکس)."""
    return rkb(
        [
            [rb("⏭ رد کردن این مرحله", SUCCESS)],
            [rb("🔙 انصراف", DANGER)],
        ],
        placeholder="…",
    )
