"""
تست رفع باگ «نوبتت نیست با وجود اینکه نوبت کاربر است».

ریشهٔ باگ: صاحب نوبت با «موقعیت (index) در آرایه» ردیابی می‌شد. با پیوستن یا
حذف بازیکن وسط بازی، مقدار turn_index % len(players) به بازیکن دیگری اشاره می‌کرد
و صاحب نوبتِ واقعی هنگام زدن «پاسخ دادم» پیام «نوبت شما نیست» می‌گرفت.

این تست‌ها تضمین می‌کنند:
  • تابع مرکزی current_turn_player پایه‌ی یکسان محاسبهٔ نوبت باشد.
  • پیوستن بازیکن وسط بازی، صاحب نوبت جاری را عوض نکند.
  • حذف بازیکن (چه صاحب نوبت، چه دیگران، چه آخرین بازیکن) نوبت را نپراند.
"""
import asyncio, os, sys, tempfile

os.environ["BOT_TOKEN"] = "123:TEST"
os.environ["DEMO_MODE"] = "false"
os.environ["ADMIN_IDS"] = "111"
sys.path.insert(0, ".")

import bot.config as cfg
tmpdb = tempfile.NamedTemporaryFile(suffix=".db", delete=False).name
cfg.DB_PATH = tmpdb
import bot.database as db
db.DB_PATH = tmpdb


def current_id(players, turn_index):
    p = db.current_turn_player(players, turn_index)
    return p["id"] if p else None


async def main():
    await db.init_db()

    gid = "999-turnbug"
    await db.create_inline_game(gid, 1, owner_name="P1")
    await db.add_game_player(gid, 2, "P2")
    await db.add_game_player(gid, 3, "P3")
    await db.update_inline_game(gid, status="playing", turn_index=1)  # نوبت P2

    players = await db.get_game_players(gid)
    g = await db.get_inline_game(gid)
    assert current_id(players, g["turn_index"]) == 2
    print("✅ تست A: صاحب نوبت اولیه P2 است")

    # --- سناریوی باگ ۱: بازیکن جدید وسط بازی می‌پیوندد ---
    # صاحب نوبت باید همچنان P2 بماند (قبلاً به P3 می‌پرید).
    await db.add_game_player(gid, 4, "P4")
    players = await db.get_game_players(gid)
    g = await db.get_inline_game(gid)
    assert current_id(players, g["turn_index"]) == 2, \
        f"پیوستن بازیکن نوبت را شکست! صاحب نوبت={current_id(players, g['turn_index'])}"
    print("✅ تست B: پیوستن بازیکن وسط بازی، نوبت P2 را حفظ کرد")

    # --- سناریوی باگ ۲: حذف بازیکنی غیر از صاحب نوبت ---
    # players فعلی: [P1, P2, P3, P4]، نوبت P2. حذف P1 (قبل از نوبت).
    await db.remove_game_player(gid, 1)
    players = await db.get_game_players(gid)
    g = await db.get_inline_game(gid)
    assert current_id(players, g["turn_index"]) == 2, \
        f"حذف بازیکنِ قبلی نوبت را شکست! صاحب نوبت={current_id(players, g['turn_index'])}"
    print("✅ تست C: حذف بازیکنِ قبل از نوبت، نوبت P2 را حفظ کرد")

    # --- سناریوی باگ ۳: حذف صاحب نوبت فعلی ---
    # players فعلی: [P2, P3, P4]، نوبت P2 (index 0). حذف P2 => نوبت به P3 می‌رسد.
    await db.remove_game_player(gid, 2)
    players = await db.get_game_players(gid)
    g = await db.get_inline_game(gid)
    assert current_id(players, g["turn_index"]) == 3, \
        f"حذف صاحب نوبت باید نوبت را به نفر بعد بدهد! صاحب نوبت={current_id(players, g['turn_index'])}"
    print("✅ تست D: حذف صاحب نوبت، نوبت را به P3 داد")

    # --- سناریوی باگ ۴: صاحب نوبت آخرین بازیکن لیست است و حذف می‌شود ---
    # players فعلی: [P3, P4]. نوبت را روی P4 (آخرین) بگذاریم و حذفش کنیم.
    idx_p4 = next(i for i, p in enumerate(players) if p["id"] == 4)
    await db.update_inline_game(gid, turn_index=idx_p4)
    await db.remove_game_player(gid, 4)
    players = await db.get_game_players(gid)
    g = await db.get_inline_game(gid)
    cur = current_id(players, g["turn_index"])
    assert cur == 3, f"حذف آخرین بازیکنِ صاحب نوبت باید به ابتدای صف برگردد! صاحب نوبت={cur}"
    print("✅ تست E: حذف آخرین بازیکنِ صاحب نوبت، نوبت را به P3 برگرداند")

    # --- تست F: current_turn_player با لیست خالی None بدهد ---
    assert db.current_turn_player([], 0) is None
    print("✅ تست F: current_turn_player با لیست خالی None برمی‌گرداند")

    print("\n🎉 همهٔ تست‌های باگ نوبت موفق بودند.")


async def _run():
    await main()
    await db.close_db()

asyncio.run(_run())
os.unlink(tmpdb)
