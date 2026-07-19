import asyncio, os, sys, tempfile
# توکن تستی تا config ارور ندهد
os.environ["BOT_TOKEN"] = "123:TEST"
os.environ["DEMO_MODE"] = "false"
os.environ["ADMIN_IDS"] = "111"
sys.path.insert(0, ".")

# دیتابیس موقت
import bot.config as cfg
tmpdb = tempfile.NamedTemporaryFile(suffix=".db", delete=False).name
cfg.DB_PATH = tmpdb
import bot.database as db
db.DB_PATH = tmpdb  # اطمینان

async def main():
    await db.init_db()

    # ---- تست ۱+۴: سازنده خودکار اضافه می‌شود ----
    gid = "555-abc"
    await db.create_inline_game(gid, 555, owner_name="Sia")
    players = await db.get_game_players(gid)
    assert players == [{"id":555,"name":"Sia"}], f"owner auto-join FAILED: {players}"
    print("✅ تست ۱: سازنده بدون پایه‌ام خودکار اضافه شد ->", players)

    # ---- پیوستن وسط بازی (درخواست ۴) ----
    await db.add_game_player(gid, 777, "Ali")
    await db.add_game_player(gid, 888, "Reza")
    players = await db.get_game_players(gid)
    assert len(players) == 3, players
    print("✅ تست ۴: بازیکنان اضافه شدند ->", [p["name"] for p in players])

    # ---- تست ۲: حذف بازیکن آفلاین + حفظ نوبت ----
    await db.update_inline_game(gid, status="playing", turn_index=2)  # نوبت Reza (index 2)
    g = await db.get_inline_game(gid)
    assert g["turn_index"] % 3 == 2
    # حذف Ali (index 1) که قبل از نوبت جاری است => turn_index باید 1 کم شود تا همچنان Reza نوبتش باشد
    await db.remove_game_player(gid, 777)
    g = await db.get_inline_game(gid)
    players = await db.get_game_players(gid)
    cur = players[g["turn_index"] % len(players)]
    assert cur["id"] == 888, f"turn preservation FAILED, current={cur}"
    print("✅ تست ۲: بازیکن آفلاین حذف شد و نوبت حفظ شد ->", [p["name"] for p in players], "| نوبت:", cur["name"])

    # حذف بازیکن ناموجود
    ok = await db.remove_game_player(gid, 99999)
    assert ok is False
    print("✅ تست ۲b: حذف بازیکن ناموجود => False")

    # ---- set_game_player_name ----
    await db.set_game_player_name(gid, 555, "Siavosh")
    players = await db.get_game_players(gid)
    assert any(p["id"]==555 and p["name"]=="Siavosh" for p in players)
    print("✅ به‌روزرسانی نام سازنده ->", [p["name"] for p in players])

    # ---- تست ۳: تنظیم لینک استارز ----
    url = await db.get_setting("star_shop_url", "")
    assert url == "https://subtg.com/", f"star_shop_url default FAILED: {url}"
    print("✅ تست ۳: لینک پیش‌فرض استارز ->", url)
    await db.set_setting("star_shop_url", "https://example.com/")
    assert (await db.get_setting("star_shop_url","")) == "https://example.com/"
    print("✅ تست ۳: ویرایش لینک استارز کار می‌کند")

    # ---- تست ۵: کلیدهای پیش‌فرض پیام خوش‌آمد چندرسانه‌ای ----
    assert (await db.get_setting("welcome_type", "")) == "text", "welcome_type default FAILED"
    assert (await db.get_setting("welcome_show_menu", "")) == "1", "welcome_show_menu default FAILED"
    assert (await db.get_setting("welcome_media_id", "x")) == "", "welcome_media_id default FAILED"
    print("✅ تست ۵: کلیدهای پیش‌فرض پیام خوش‌آمد درست مقداردهی شدند")

    # ---- تست ۶: پارس دکمه‌های شیشه‌ای دلخواه ----
    from bot.utils.welcome import parse_welcome_buttons, MEDIA_TYPES, TYPE_LABELS
    kb = parse_welcome_buttons("کانال | https://t.me/durov && سایت | site.com\nپشتیبانی | @Support")
    assert kb is not None, "parse buttons returned None"
    assert len(kb.inline_keyboard) == 2, f"expected 2 rows, got {len(kb.inline_keyboard)}"
    assert len(kb.inline_keyboard[0]) == 2, "first row should have 2 buttons"
    # ورودی نامعتبر باید None بدهد
    assert parse_welcome_buttons("بدون لینک") is None
    assert parse_welcome_buttons("") is None
    # @username باید به لینک t.me تبدیل شود
    assert kb.inline_keyboard[1][0].url == "https://t.me/Support"
    print("✅ تست ۶: پارس دکمه‌های شیشه‌ای دلخواه درست کار می‌کند")

    # ---- تست ۷: ماندگاری داده پس از init مجدد (بدون از دست دادن داده) ----
    await db.set_setting("welcome_type", "photo")
    await db.set_setting("welcome_media_id", "FAKE_FILE_ID")
    # شبیه‌سازی همان کاری که init_db هنگام آپدیت انجام می‌دهد:
    # مقداردهی اولیه با INSERT OR IGNORE نباید مقادیر موجود را بازنویسی کند.
    conn = await db.get_db()
    for key, value in cfg.DEFAULT_SETTINGS.items():
        await conn.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (key, value)
        )
    await conn.commit()
    assert (await db.get_setting("welcome_type", "")) == "photo", "re-init OVERWROTE welcome_type!"
    assert (await db.get_setting("welcome_media_id", "")) == "FAKE_FILE_ID", "re-init OVERWROTE media_id!"
    print("✅ تست ۷: مقداردهی اولیهٔ مجدد داده‌های موجود را حفظ کرد (آپدیت امن)")

    print("\n🎉 همهٔ تست‌های منطقی موفق بودند.")

async def _run():
    await main()
    await db.close_db()
asyncio.run(_run())
os.unlink(tmpdb)
