"""
هندلر بازی اینلاین «🎳 بازی با دوستان» (جرأت یا حقیقت)
======================================================
سناریوها:
  1) inline_query: نمایش گزینه «دعوت به بازی جرأت و حقیقت»
  2) لابی: دکمه «من پایه‌ام» و «شروع بازی» با ادیت پیام
  3) گیم‌پلی: نمایش نوبت + منوی دسته‌بندی سوالات (فقط صاحب نوبت)
  4) رندر سوال تصادفی + دکمه‌های تغییر سوال / پاسخ دادم / نفر بعدی / اتمام

رفع باگ «بازی منقضی شده»:
  شناسه‌ی سازنده داخل game_id کد می‌شود (فرمت: <owner_id>-<random>)
  تا حتی اگر رویداد chosen_inline_result (وابسته به فعال بودن
  inline feedback در BotFather) اجرا نشود، بازی هنگام اولین
  کلیک به‌صورت خودکار ساخته می‌شود.

Developed by nauseatt
"""

import uuid
import random
import logging
from aiogram import Router, F, Bot
from aiogram.types import (
    InlineQuery, InlineQueryResultArticle, InputTextMessageContent,
    CallbackQuery, ChosenInlineResult, Message,
)
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter

from ..database import (
    create_inline_game, get_inline_game, update_inline_game,
    get_game_players, add_game_player, remove_game_player, set_game_player_name,
    get_random_question, add_score, add_game_history, get_user,
    current_turn_player,
)
from ..keyboards.game import (
    lobby_kb, category_choice_kb, question_action_kb, manage_players_kb,
)
from ..keyboards.inline import play_with_friends_kb
from ..config import BOT_USERNAME
from ..utils.helpers import safe_answer_cb

logger = logging.getLogger(__name__)

router = Router()


async def _safe_edit_inline(bot: Bot, inline_message_id: str, text: str, reply_markup=None) -> None:
    """
    ویرایش امن پیام اینلاین (با inline_message_id).

    خطاهای رایج را بی‌صدا مدیریت می‌کند:
      • «message is not modified» → نادیده گرفته می‌شود.
      • «query is too old» / منقضی → نادیده گرفته می‌شود.
      • RetryAfter → یک بار بعد از وقفه دوباره تلاش می‌شود.
    """
    if not inline_message_id:
        return
    try:
        await bot.edit_message_text(
            text=text,
            inline_message_id=inline_message_id,
            reply_markup=reply_markup,
            parse_mode="HTML",
        )
    except TelegramRetryAfter as e:
        import asyncio
        await asyncio.sleep(e.retry_after)
        try:
            await bot.edit_message_text(
                text=text, inline_message_id=inline_message_id,
                reply_markup=reply_markup, parse_mode="HTML",
            )
        except TelegramBadRequest:
            pass
    except TelegramBadRequest as e:
        if "message is not modified" in str(e).lower():
            return
        # سایر خطاها (پیام قدیمی/منقضی) را فقط لاگ کن.
        logger.debug("inline edit skipped: %s", e)


# ============================================================
#        دکمه «🎳 بازی با دوستان» (از منوی اصلی Reply)
# ============================================================
@router.message(F.text == "🎳 بازی با دوستان")
async def play_with_friends_menu(message: Message):
    """
    باز کردن منوی «بازی با دوستان».

    این هندلر دکمهٔ Reply منوی اصلی را می‌گیرد تا دیگر پیام بی‌فایده‌ای
    به ربات منتقل نشود. در عوض یک کیبورد شیشه‌ای با دکمهٔ میانبرِ
    «🤝 دعوت دوستان به ربات» نمایش می‌دهد که با زدن آن، انتخاب‌گر چت تلگرام
    باز شده و کاربر می‌تواند مستقیماً یوزرنیم ربات (@{BOT_USERNAME}) را به
    پیوی دوستانش بفرستد — بدون اینکه پیامی به خود ربات ارسال شود.
    """
    text = (
        "🎳 <b>بازی با دوستان</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "دوستانت رو به ربات دعوت کن و با هم بازی جرأت یا حقیقت راه بندازید! 🎉\n\n"
        "🤝 <b>دعوت دوستان به ربات:</b>\n"
        "روی دکمهٔ زیر بزن، یکی از دوستانت رو انتخاب کن؛ تلگرام پیویِ همون دوست رو "
        f"باز می‌کنه و یوزرنیم ربات (<code>@{BOT_USERNAME}</code>) رو براش آماده می‌کنه — "
        "فقط بفرستش! ✨\n\n"
        "🎮 <b>شروع کارت بازی:</b>\n"
        "اگه می‌خوای همین حالا یک کارت بازی گروهی بسازی، از دکمهٔ «شروع کارت بازی» استفاده کن."
    )
    await message.answer(text, reply_markup=play_with_friends_kb(BOT_USERNAME))


# ============================================================
#               inline_query: دعوت به بازی
# ============================================================
def _make_game_id(owner_id: int) -> str:
    """ساخت شناسه‌ی بازی با تعبیه owner_id در ابتدای آن."""
    return f"{owner_id}-{uuid.uuid4().hex[:10]}"


def _owner_from_game_id(game_id: str) -> int:
    """استخراج owner_id از game_id (در صورت عدم وجود، ۰)."""
    try:
        return int(game_id.split("-", 1)[0])
    except (ValueError, IndexError):
        return 0


async def _ensure_game(call: CallbackQuery, game_id: str):
    """
    بازی را برمی‌گرداند؛ اگر وجود نداشته باشد آن را با owner_id
    استخراج‌شده از game_id و inline_message_id جاری می‌سازد.
    این تضمین می‌کند حتی بدون chosen_inline_result بازی در دسترس باشد.

    درخواست کارفرما: سازنده‌ی بازی بدون نیاز به زدن «پایه‌ام» باید
    خودکار به‌عنوان بازیکن در بازی حاضر باشد. اگر کلیک‌کننده همان سازنده
    باشد، نام او نیز به‌صورت خودکار به‌عنوان اولین بازیکن ثبت/به‌روز می‌شود.
    """
    game = await get_inline_game(game_id)
    owner_id = _owner_from_game_id(game_id)
    clicker_name = call.from_user.first_name or "بازیکن"

    if game is None:
        # اگر کلیک‌کننده همان سازنده است، او را همان لحظه به‌عنوان بازیکن ثبت کن.
        owner_name = clicker_name if call.from_user.id == owner_id else None
        await create_inline_game(game_id, owner_id, owner_name=owner_name)
        if call.inline_message_id:
            await update_inline_game(game_id, inline_msg_id=call.inline_message_id)
        game = await get_inline_game(game_id)
    elif call.inline_message_id and not (game["inline_msg_id"] if "inline_msg_id" in game.keys() else None):
        await update_inline_game(game_id, inline_msg_id=call.inline_message_id)

    # تضمین حضور سازنده در لیست بازیکنان (در حالت لابی) + به‌روزرسانی نام او.
    if game is not None and call.from_user.id == owner_id and game["status"] == "lobby":
        players = await get_game_players(game_id)
        if not any(p["id"] == owner_id for p in players):
            await add_game_player(game_id, owner_id, clicker_name)
        else:
            await set_game_player_name(game_id, owner_id, clicker_name)
        game = await get_inline_game(game_id)
    return game


@router.inline_query()
async def inline_query_handler(query: InlineQuery):
    """نمایش گزینه دعوت به بازی هنگام تایپ آیدی ربات در هر چتی."""
    game_id = _make_game_id(query.from_user.id)

    owner_name = query.from_user.first_name or "بازیکن"
    invite_text = (
        "🎳 <b>بازی جرأت یا حقیقت</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👤 سازنده: {owner_name}\n\n"
        "🙋 بازیکنان (۱ نفر):\n"
        f"• {owner_name} 👑\n\n"
        "برای شرکت روی «🙋 من پایه‌ام» بزنید!\n"
        "سازنده می‌تواند با «🚀 شروع بازی» بازی را آغاز کند."
    )

    result = InlineQueryResultArticle(
        id=game_id,
        title="🎳 دعوت به بازی جرأت و حقیقت",
        description="یک بازی گروهی جرأت یا حقیقت بسازید!",
        input_message_content=InputTextMessageContent(
            message_text=invite_text,
            parse_mode="HTML",
        ),
        reply_markup=lobby_kb(game_id),
    )

    # بدون cache تا هر دعوت game_id تازه بگیرد.
    # answer امن: اگر inline_query منقضی شده باشد، خطا را خفه می‌کنیم.
    try:
        await query.answer([result], cache_time=0, is_personal=True)
    except (TelegramBadRequest, TelegramRetryAfter):
        pass


@router.chosen_inline_result()
async def chosen_inline_result(chosen: ChosenInlineResult, bot: Bot):
    """
    ثبت بازی در دیتابیس پس از ارسال دعوت در چت.
    اگر inline feedback در BotFather فعال باشد این رویداد اجرا می‌شود و
    بازی را از همان ابتدا می‌سازد. در غیر این‌صورت هنگام اولین کلیک
    بازی به‌صورت خودکار ساخته خواهد شد.
    """
    game_id = chosen.result_id
    # سازنده بدون نیاز به «پایه‌ام» خودکار به‌عنوان اولین بازیکن ثبت می‌شود.
    owner_name = chosen.from_user.first_name or "بازیکن"
    await create_inline_game(game_id, chosen.from_user.id, owner_name=owner_name)
    if chosen.inline_message_id:
        await update_inline_game(game_id, inline_msg_id=chosen.inline_message_id)


# ============================================================
#               لابی: پیوستن به بازی
# ============================================================
@router.callback_query(F.data.startswith("join_game:"))
async def join_game(call: CallbackQuery, bot: Bot):
    """
    افزودن بازیکن به لیست بازی.

    درخواست کارفرما: دکمهٔ «پایه‌ام» همیشه فعال است؛ بنابراین حتی وسط بازی
    (status == "playing") هم می‌توان به بازی پیوست. اگر بازی در حال اجرا باشد،
    صرفاً پیام تأیید نمایش داده می‌شود و نوبت‌بندی فعلی به هم نمی‌خورد (بازیکن
    جدید به انتهای صف نوبت‌ها اضافه می‌شود).
    """
    game_id = call.data.split(":")[1]
    game = await _ensure_game(call, game_id)
    if not game:
        await call.answer("❌ خطا در ساخت بازی. دوباره تلاش کنید.", show_alert=True)
        return
    if game["status"] == "finished":
        await call.answer("🛑 این بازی به پایان رسیده است.", show_alert=True)
        return

    name = call.from_user.first_name or "بازیکن"
    added = await add_game_player(game_id, call.from_user.id, name)
    if not added:
        await call.answer("✅ شما قبلاً به بازی پیوسته‌اید!", show_alert=True)
        return

    # اگر هنوز در لابی هستیم پیام لابی به‌روز شود؛ در غیر این صورت پیام بازی دست‌نخورده می‌ماند.
    if game["status"] == "lobby":
        await call.answer("✅ به بازی پیوستید!")            # فوری تأیید
        await _update_lobby_message(call, game_id, bot)
    else:
        await call.answer("✅ به بازی پیوستید! از نوبت بعد وارد بازی می‌شوید.", show_alert=True)


async def _update_lobby_message(call: CallbackQuery, game_id: str, bot: Bot):
    """ادیت پیام لابی با لیست به‌روز بازیکنان."""
    players = await get_game_players(game_id)

    players_text = "\n".join(f"• {p['name']}" for p in players) or "<i>(هنوز کسی نپیوسته)</i>"
    text = (
        "🎳 <b>بازی جرأت یا حقیقت</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🙋 بازیکنان ({len(players)} نفر):\n{players_text}\n\n"
        "برای شرکت روی «🙋 من پایه‌ام» بزنید!\n"
        "سازنده می‌تواند با «🚀 شروع بازی» بازی را آغاز کند."
    )
    await _safe_edit_inline(bot, call.inline_message_id, text, reply_markup=lobby_kb(game_id))


# ============================================================
#               شروع بازی (فقط سازنده)
# ============================================================
@router.callback_query(F.data.startswith("start_game:"))
async def start_game(call: CallbackQuery, bot: Bot):
    """شروع بازی توسط سازنده و ورود به فاز گیم‌پلی."""
    game_id = call.data.split(":")[1]
    game = await _ensure_game(call, game_id)
    if not game:
        await call.answer("❌ خطا در بازی. دوباره تلاش کنید.", show_alert=True)
        return
    if call.from_user.id != game["owner_id"]:
        await call.answer("⛔️ فقط سازنده بازی می‌تواند آن را شروع کند!", show_alert=True)
        return

    players = await get_game_players(game_id)
    if len(players) < 2:
        await call.answer("⚠️ حداقل ۲ بازیکن لازم است!", show_alert=True)
        return

    await call.answer("🚀 بازی شروع شد!")            # فوری تأیید
    await update_inline_game(game_id, status="playing", turn_index=0)
    await _show_turn(call, game_id, bot)


async def _show_turn(call: CallbackQuery, game_id: str, bot: Bot):
    """نمایش نوبت جاری و منوی انتخاب دسته‌بندی سوال."""
    game = await get_inline_game(game_id)
    players = await get_game_players(game_id)
    current = current_turn_player(players, game["turn_index"])
    if not current:
        return

    text = (
        "🎮 <b>بازی جرأت یا حقیقت در جریان است</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🎯 نوبت: <b>{current['name']}</b>\n\n"
        "یکی از دسته‌های زیر را انتخاب کن:"
    )
    await _safe_edit_inline(bot, call.inline_message_id, text, reply_markup=category_choice_kb(game_id))


async def _check_turn_owner(call: CallbackQuery, game_id: str) -> bool:
    """بررسی اینکه آیا کلیک‌کننده صاحب نوبت فعلی است."""
    game = await get_inline_game(game_id)
    players = await get_game_players(game_id)
    if not game or not players:
        await call.answer("❌ بازی یافت نشد.", show_alert=True)
        return False
    current = current_turn_player(players, game["turn_index"])
    if not current or call.from_user.id != current["id"]:
        await call.answer("⛔️ الان نوبت شما نیست!", show_alert=True)
        return False
    return True


async def _check_turn_or_creator(call: CallbackQuery, game_id: str) -> bool:
    """
    بررسی اینکه کلیک‌کننده «صاحب نوبت فعلی» یا «سازندهٔ بازی» باشد.

    درخواست کارفرما: سازندهٔ بازی باید بتواند نوبت را رد کند (نفر بعدی) —
    مثلاً وقتی بازیکنِ صاحب نوبت آفلاین شده و بازی گیر کرده است.
    """
    game = await get_inline_game(game_id)
    players = await get_game_players(game_id)
    if not game or not players:
        await call.answer("❌ بازی یافت نشد.", show_alert=True)
        return False
    current = current_turn_player(players, game["turn_index"])
    if current and (call.from_user.id == current["id"] or call.from_user.id == game["owner_id"]):
        return True
    await call.answer(
        "⛔️ فقط صاحب نوبت یا سازندهٔ بازی می‌تواند نوبت را رد کند!",
        show_alert=True,
    )
    return False


# ============================================================
#               انتخاب دسته و رندر سوال
# ============================================================
@router.callback_query(F.data.startswith("cat:"))
async def choose_category(call: CallbackQuery, bot: Bot):
    """
    انتخاب دسته سوال و نمایش سوال تصادفی.
    فرمت: cat:<type>:<category>:<gender>:<game_id>
    type می‌تواند random باشد (شانسی).
    """
    parts = call.data.split(":")
    q_type, category, gender, game_id = parts[1], parts[2], parts[3], parts[4]

    if not await _check_turn_owner(call, game_id):
        return

    await safe_answer_cb(call)            # فوری تأیید کلیک
    # حالت شانسی: نوع به صورت تصادفی انتخاب می‌شود
    if q_type == "random":
        q_type = random.choice(["truth", "dare"])

    await _render_question(call, game_id, q_type, category, gender, bot)


async def _render_question(call, game_id, q_type, category, gender, bot):
    """نمایش سوال تصادفی بر اساس نوع، دسته و جنسیت."""
    question = await get_random_question(q_type, category, gender)
    if not question:
        question = "😅 سوالی در این دسته یافت نشد! ادمین باید سوالات بیشتری اضافه کند."

    game = await get_inline_game(game_id)
    players = await get_game_players(game_id)
    current = current_turn_player(players, game["turn_index"])
    if not current:
        return

    type_fa = "🤫 حقیقت" if q_type == "truth" else "😈 جرأت"
    text = (
        "🎮 <b>بازی جرأت یا حقیقت</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🎯 نوبت: <b>{current['name']}</b>\n"
        f"📌 نوع: {type_fa}\n\n"
        f"❓ <b>{question}</b>\n\n"
        "آیا انجامش دادی؟"
    )
    # ذخیره نوع و دسته فعلی برای دکمه «تغییر سوال»
    await update_inline_game(
        game_id, current_q=question,
        current_type=q_type, current_cat=category, current_gender=gender,
    )
    await _safe_edit_inline(bot, call.inline_message_id, text, reply_markup=question_action_kb(game_id))


# ============================================================
#               تغییر سوال (reroll)
# ============================================================
@router.callback_query(F.data.startswith("reroll:"))
async def reroll_question(call: CallbackQuery, bot: Bot):
    """نمایش یک سوال تصادفی دیگر از همان دسته."""
    game_id = call.data.split(":")[1]
    if not await _check_turn_owner(call, game_id):
        return
    await call.answer("🔄 سوال جدید!")            # فوری تأیید
    game = await get_inline_game(game_id)
    q_type = game["current_type"] if "current_type" in game.keys() else "truth"
    category = game["current_cat"] if "current_cat" in game.keys() else "normal"
    gender = game["current_gender"] if "current_gender" in game.keys() else "any"
    await _render_question(call, game_id, q_type or "truth", category or "normal", gender or "any", bot)


# ============================================================
#               پاسخ دادم / نفر بعدی (done:yes / done:no)
# ============================================================
@router.callback_query(F.data.startswith("done:"))
async def done_action(call: CallbackQuery, bot: Bot):
    """ثبت نتیجه (انجام داد یا نداد) و رفتن به نوبت بعد."""
    _, result, game_id = call.data.split(":")

    if not await _check_turn_owner(call, game_id):
        return

    game = await get_inline_game(game_id)
    players = await get_game_players(game_id)
    current = current_turn_player(players, game["turn_index"])
    if not current:
        await call.answer("❌ بازی یافت نشد.", show_alert=True)
        return

    if result == "yes":
        await add_score(current["id"], 2)
        # ثبت تاریخچه بازی (در صورت ثبت‌نام در ربات)
        if await get_user(current["id"]):
            await add_game_history(current["id"], "truth_or_dare", "یک چالش جرأت/حقیقت را انجام داد")
        msg = f"✅ {current['name']} چالش را انجام داد! (+۲ امتیاز)"
    else:
        msg = f"⏭ نوبت {current['name']} رد شد!"

    await call.answer(msg, show_alert=True)
    await _next_turn(call, game_id, bot)


# ============================================================
#               نفر بعدی
# ============================================================
@router.callback_query(F.data.startswith("next_turn:"))
async def next_turn_handler(call: CallbackQuery, bot: Bot):
    """
    رد کردن نوبت و رفتن به بازیکن بعدی.

    درخواست کارفرما: علاوه بر صاحب نوبت، سازندهٔ بازی هم می‌تواند نوبت را
    رد کند (برای زمانی که بازیکنِ صاحب نوبت آفلاین شده است).
    """
    game_id = call.data.split(":")[1]
    if not await _check_turn_or_creator(call, game_id):
        return
    await call.answer("⏩ نوبت بعدی")            # فوری تأیید
    await _next_turn(call, game_id, bot)


async def _next_turn(call: CallbackQuery, game_id: str, bot: Bot):
    """افزایش اندیس نوبت و نمایش نوبت جدید."""
    game = await get_inline_game(game_id)
    await update_inline_game(game_id, turn_index=game["turn_index"] + 1)
    await _show_turn(call, game_id, bot)


# ============================================================
#       مدیریت بازیکنان: حذف بازیکن آفلاین (فقط سازنده)
# ============================================================
@router.callback_query(F.data.startswith("manage_players:"))
async def manage_players(call: CallbackQuery, bot: Bot):
    """
    نمایش پنل مدیریت بازیکنان (فقط برای سازنده).

    درخواست کارفرما: سازنده بتواند بازیکنی که آفلاین/غیرفعال شده را حذف کند.
    """
    game_id = call.data.split(":")[1]
    game = await get_inline_game(game_id)
    if not game:
        await call.answer("❌ بازی یافت نشد.", show_alert=True)
        return
    if call.from_user.id != game["owner_id"]:
        await call.answer("⛔️ فقط سازندهٔ بازی می‌تواند بازیکنان را مدیریت کند!", show_alert=True)
        return

    players = await get_game_players(game_id)
    text = (
        "👥 <b>مدیریت بازیکنان</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"تعداد بازیکنان: <b>{len(players)} نفر</b>\n\n"
        "اگر بازیکنی آفلاین یا غیرفعال شده، با دکمهٔ «🗑 حذف» او را از بازی خارج کن.\n"
        "<i>سازندهٔ بازی قابل حذف نیست.</i>"
    )
    await safe_answer_cb(call)
    await _safe_edit_inline(
        bot, call.inline_message_id, text,
        reply_markup=manage_players_kb(game_id, players, game["owner_id"]),
    )


@router.callback_query(F.data.startswith("kick:"))
async def kick_player(call: CallbackQuery, bot: Bot):
    """حذف یک بازیکن از بازی توسط سازنده."""
    _, target_raw, game_id = call.data.split(":")
    game = await get_inline_game(game_id)
    if not game:
        await call.answer("❌ بازی یافت نشد.", show_alert=True)
        return
    if call.from_user.id != game["owner_id"]:
        await call.answer("⛔️ فقط سازندهٔ بازی می‌تواند بازیکن حذف کند!", show_alert=True)
        return

    try:
        target_id = int(target_raw)
    except ValueError:
        await call.answer("⚠️ بازیکن نامعتبر است.", show_alert=True)
        return

    if target_id == game["owner_id"]:
        await call.answer("⛔️ سازندهٔ بازی قابل حذف نیست!", show_alert=True)
        return

    removed = await remove_game_player(game_id, target_id)
    if not removed:
        await call.answer("⚠️ این بازیکن در بازی نیست.", show_alert=True)
        return

    players = await get_game_players(game_id)
    # اگر بازی در حال اجراست و بازیکنی نمانده، آن را به لابی برگردان (یا اگر فقط سازنده مانده).
    if game["status"] == "playing" and len(players) < 2:
        await call.answer("⚠️ بازیکنان کافی نیستند؛ منتظر پیوستن نفر جدید بمانید.", show_alert=True)

    # به‌روزرسانی پنل مدیریت
    text = (
        "👥 <b>مدیریت بازیکنان</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"✅ بازیکن حذف شد.\n"
        f"تعداد بازیکنان: <b>{len(players)} نفر</b>\n\n"
        "اگر بازیکنی آفلاین یا غیرفعال شده، با دکمهٔ «🗑 حذف» او را از بازی خارج کن.\n"
        "<i>سازندهٔ بازی قابل حذف نیست.</i>"
    )
    await _safe_edit_inline(
        bot, call.inline_message_id, text,
        reply_markup=manage_players_kb(game_id, players, game["owner_id"]),
    )
    await call.answer("🗑 بازیکن حذف شد.")


@router.callback_query(F.data.startswith("manage_back:"))
async def manage_back(call: CallbackQuery, bot: Bot):
    """بازگشت از پنل مدیریت بازیکنان به ادامهٔ بازی."""
    game_id = call.data.split(":")[1]
    game = await get_inline_game(game_id)
    if not game:
        await call.answer("❌ بازی یافت نشد.", show_alert=True)
        return
    await call.answer("🔙 برگشت به بازی")            # فوری تأیید
    if game["status"] == "lobby":
        await _update_lobby_message(call, game_id, bot)
    else:
        await _show_turn(call, game_id, bot)


@router.callback_query(F.data == "noop")
async def noop_handler(call: CallbackQuery):
    """دکمهٔ بدون عملکرد (نمایش نام سازنده در پنل مدیریت)."""
    await call.answer()


# ============================================================
#               اتمام بازی
# ============================================================
@router.callback_query(F.data.startswith("end_game:"))
async def end_game(call: CallbackQuery, bot: Bot):
    """پایان بازی (فقط سازنده)."""
    game_id = call.data.split(":")[1]
    game = await get_inline_game(game_id)
    if not game:
        await call.answer("بازی یافت نشد.", show_alert=True)
        return

    if call.from_user.id != game["owner_id"]:
        await call.answer("⛔️ فقط سازنده می‌تواند بازی را تمام کند!", show_alert=True)
        return

    await call.answer("بازی تمام شد")
    await update_inline_game(game_id, status="finished")
    players = await get_game_players(game_id)
    players_text = "\n".join(f"• {p['name']}" for p in players)
    await _safe_edit_inline(
        bot, call.inline_message_id,
        (
            "🛑 <b>بازی به پایان رسید!</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            f"🙋 بازیکنان:\n{players_text}\n\n"
            "ممنون که بازی کردید! 🎉"
        ),
    )
