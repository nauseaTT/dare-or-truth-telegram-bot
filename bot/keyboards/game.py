"""
کیبوردهای بازی اینلاین جرأت یا حقیقت — با رنگ‌بندی حرفه‌ای
==========================================================
طراحی مطابق نمونه‌های ارسالی کارفرما (دسته‌بندی سوالات، نوبت‌ها و...).
طبق قانون پروژه، تمام دکمه‌ها رنگ دارند.

Developed by nauseatt
"""

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from .ui import ib, ikb, PRIMARY, SUCCESS, DANGER


def lobby_kb(game_id: str) -> InlineKeyboardMarkup:
    """کیبورد لابی بازی (قبل از شروع)."""
    return ikb([
        [ib("🙋 من پایه‌ام", f"join_game:{game_id}", SUCCESS)],
        [ib("🚀 شروع بازی", f"start_game:{game_id}", PRIMARY)],
        [ib("⛔️ لغو بازی", f"end_game:{game_id}", DANGER)],
    ])


def category_choice_kb(game_id: str) -> InlineKeyboardMarkup:
    """
    منوی انتخاب دسته‌بندی سوالات (مطابق نمونه کارفرما).
    شامل: حقیقت / جرأت عادی / حقیقت +18 / جرأت +18 / شانسی + کنترل‌ها.

    دستهٔ +18 دقیقاً مثل دو دستهٔ بالایی (حقیقت و جرأت) است، با این تفاوت
    که سوالاتش بزرگسالانه (+18) هستند؛ هیچ تفکیک جنسیتی وجود ندارد.

    درخواست کارفرما:
      • دکمهٔ «🙋 من پایه‌ام» همیشه (حتی وسط بازی) فعال است تا هر کسی
        بتواند وسط بازی به جمع اضافه شود.
      • دکمهٔ «👥 مدیریت بازیکنان» برای سازنده تا بازیکن آفلاین را حذف کند.
    """
    return ikb([
        [
            ib("🤫 حقیقت", f"cat:truth:normal:any:{game_id}", PRIMARY),
            ib("😈 جرأت عادی", f"cat:dare:normal:any:{game_id}", PRIMARY),
        ],
        [
            ib("🔞 حقیقت +18", f"cat:truth:plus18:any:{game_id}", DANGER),
            ib("🔞 جرأت +18", f"cat:dare:plus18:any:{game_id}", DANGER),
        ],
        [ib("👍🏻 شانسی", f"cat:random:normal:any:{game_id}", SUCCESS)],
        [
            ib("🙋 من پایه‌ام", f"join_game:{game_id}", SUCCESS),
            ib("⏭ نفر بعدی", f"next_turn:{game_id}", PRIMARY),
        ],
        [
            ib("👥 مدیریت بازیکنان", f"manage_players:{game_id}", PRIMARY),
            ib("🔴 اتمام بازی", f"end_game:{game_id}", DANGER),
        ],
    ])


def question_action_kb(game_id: str) -> InlineKeyboardMarkup:
    """
    کیبورد بعد از نمایش سوال - اقدامات بازیکن.
    شامل: تغییر سوال / پاسخ دادم / نفر بعدی / پایه‌ام (همیشه فعال) / اتمام بازی.
    """
    return ikb([
        [ib("🔄 تغییر سوال", f"reroll:{game_id}", PRIMARY)],
        [ib("✅ پاسخ دادم", f"done:yes:{game_id}", SUCCESS)],
        [ib("⏭ نفر بعدی", f"done:no:{game_id}", PRIMARY)],
        [
            ib("🙋 من پایه‌ام", f"join_game:{game_id}", SUCCESS),
            ib("👥 مدیریت بازیکنان", f"manage_players:{game_id}", PRIMARY),
        ],
        [ib("🔴 اتمام بازی", f"end_game:{game_id}", DANGER)],
    ])


def manage_players_kb(game_id: str, players: list[dict], owner_id: int) -> InlineKeyboardMarkup:
    """
    کیبورد مدیریت بازیکنان (فقط برای سازنده).

    درخواست کارفرما: در صورت آفلاین/غیرفعال شدن یک بازیکن، سازنده بتواند
    او را از بازی حذف کند. کنار هر بازیکن یک دکمهٔ حذف قرار می‌گیرد؛
    سازنده (👑) قابل حذف نیست تا کنترل بازی از دست نرود.
    """
    rows = []
    for p in players:
        if p["id"] == owner_id:
            rows.append([ib(f"👑 {p['name']} (سازنده)", "noop", PRIMARY)])
        else:
            rows.append([
                ib(f"🗑 حذف {p['name']}", f"kick:{p['id']}:{game_id}", DANGER),
            ])
    rows.append([ib("🔙 برگشت به بازی", f"manage_back:{game_id}", SUCCESS)])
    return ikb(rows)
