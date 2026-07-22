"""
ماژول مدیریت دیتابیس (SQLite به صورت Async با aiosqlite)
========================================================
این فایل شامل:
  - تعریف و ساخت تمام جداول
  - توابع کمکی CRUD برای هر بخش (کاربران، صف، اتاق‌ها، بازی‌های اینلاین، سوالات، تنظیمات)

جداول:
  1) users        : اطلاعات کامل کاربران (همراه عکس پروفایل و بیو)
  2) queue        : صف انتظار + فیلترهای جستجوی پیشرفته
  3) rooms        : اتاق‌های چت ناشناس دو نفره
  4) inline_games : وضعیت و نوبت بازی‌های اینلاین گروهی (جرأت یا حقیقت)
  5) questions    : بانک سوالات جرأت/حقیقت
  6) settings     : تنظیمات قابل ویرایش ربات
  7) likes        : ثبت لایک‌ها (جلوگیری از لایک تکراری)
  8) friends      : روابط دوستی بین کاربران
  9) blocks       : لیست کاربران بلاک‌شده توسط هر کاربر
 10) game_history : تاریخچه بازی هر کاربر

Developed by nauseatt
"""

import os
import time
import asyncio
import aiosqlite
from typing import Optional, Any

from .config import DB_PATH, DEFAULT_SETTINGS


# نگه‌داری اتصال سراسری دیتابیس
_db: Optional[aiosqlite.Connection] = None
# قفل برای ساخت امنِ اتصال (جلوگیری از race هنگام راه‌اندازی همزمان)
_db_lock = asyncio.Lock()


async def get_db() -> aiosqlite.Connection:
    """
    دریافت اتصال دیتابیس (در صورت نبود، اتصال ساخته می‌شود).

    بهینه‌سازی همزمانی (مهم‌ترین رفع باگ تأخیر هندلرها):
      • journal_mode=WAL  → خواننده‌ها و نویسنده همزمان کار می‌کنند و دیگر
        کوئری‌ها پشت یک قفل سراسری صف نمی‌کشند (ریشه‌ی تأخیرهای ۵۰ تا ۱۶۵ ثانیه).
      • busy_timeout      → به‌جای خطا/قفل‌شدن، تا ۵ ثانیه برای آزاد شدن صبر می‌کند.
      • synchronous=NORMAL→ commitها سریع‌تر و در WAL کاملاً امن هستند.
      • cache_size        → کش بزرگ‌تر برای کاهش I/O دیسک.
    """
    global _db
    if _db is None:
        async with _db_lock:
            if _db is None:  # double-check بعد از گرفتن قفل
                # اطمینان از وجود پوشه‌ی دیتابیس
                os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
                conn = await aiosqlite.connect(DB_PATH)
                conn.row_factory = aiosqlite.Row  # دسترسی به ستون‌ها با نام
                await conn.execute("PRAGMA journal_mode = WAL")
                await conn.execute("PRAGMA synchronous = NORMAL")
                await conn.execute("PRAGMA busy_timeout = 5000")
                await conn.execute("PRAGMA foreign_keys = ON")
                await conn.execute("PRAGMA cache_size = -8000")  # ~۸ مگابایت
                await conn.execute("PRAGMA temp_store = MEMORY")
                await conn.commit()
                _db = conn
    return _db


async def close_db() -> None:
    """بستن اتصال دیتابیس هنگام خاموش شدن ربات."""
    global _db
    if _db is not None:
        try:
            # در حالت WAL، تغییرات معلق را به فایل اصلی منتقل می‌کنیم.
            await _db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        except Exception:
            pass
        await _db.close()
        _db = None


# ============================================================
#                     ساخت جداول
# ============================================================
async def init_db() -> None:
    """ساخت تمام جداول دیتابیس در صورت عدم وجود."""
    db = await get_db()

    # ---------- جدول کاربران ----------
    await db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id       INTEGER PRIMARY KEY,           -- آیدی عددی تلگرام
            username      TEXT,                          -- یوزرنیم تلگرام
            name          TEXT,                          -- نام نمایشی در ربات
            gender        TEXT,                          -- جنسیت: 'male' یا 'female'
            age           INTEGER,                       -- سن
            bio           TEXT DEFAULT '',               -- بیوگرافی / درباره من
            photo_id      TEXT DEFAULT '',               -- file_id عکس پروفایل
            coins         INTEGER DEFAULT 0,             -- موجودی سکه
            score         INTEGER DEFAULT 0,             -- امتیاز (برای لیدربورد)
            chat_state    TEXT DEFAULT 'idle',           -- وضعیت: idle / queue / chatting
            current_room  INTEGER,                       -- آیدی اتاق فعلی چت
            last_active   INTEGER DEFAULT 0,             -- زمان آخرین فعالیت (timestamp)
            last_daily    INTEGER DEFAULT 0,             -- زمان آخرین دریافت سکه روزانه
            silent_until  INTEGER DEFAULT 0,             -- سایلنت بودن تا این زمان (timestamp)
            referred_by   INTEGER,                       -- آیدی دعوت‌کننده (رفرال)
            notifications INTEGER DEFAULT 1,             -- وضعیت اعلان‌ها (1=روشن)
            is_banned     INTEGER DEFAULT 0,             -- آیا کاربر بلاک شده؟
            is_registered INTEGER DEFAULT 0,             -- آیا ثبت‌نام کامل شده؟
            created_at    INTEGER DEFAULT 0              -- زمان عضویت
        )
    """)

    # ---------- جدول صف انتظار + فیلترهای جستجوی پیشرفته ----------
    await db.execute("""
        CREATE TABLE IF NOT EXISTS queue (
            user_id        INTEGER PRIMARY KEY,          -- کاربر در صف
            mode           TEXT DEFAULT 'normal',        -- normal / advanced
            target_gender  TEXT,                         -- جنسیت هدف: male/female/any
            min_age        INTEGER DEFAULT 12,           -- حداقل سن پارتنر
            max_age        INTEGER DEFAULT 99,           -- حداکثر سن پارتنر
            last_seen_max  INTEGER DEFAULT 0,            -- حداکثر فاصله آخرین حضور (ثانیه، 0=بی‌تفاوت)
            order_by       TEXT DEFAULT 'online',        -- اولویت: online / age_asc / age_desc
            joined_at      INTEGER DEFAULT 0,            -- زمان ورود به صف
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        )
    """)

    # ---------- جدول اتاق‌های چت ناشناس ----------
    await db.execute("""
        CREATE TABLE IF NOT EXISTS rooms (
            room_id    INTEGER PRIMARY KEY AUTOINCREMENT,
            user1      INTEGER NOT NULL,                 -- کاربر اول
            user2      INTEGER NOT NULL,                 -- کاربر دوم
            is_active  INTEGER DEFAULT 1,                -- آیا اتاق فعال است؟
            created_at INTEGER DEFAULT 0
        )
    """)

    # ---------- جدول بازی‌های اینلاین (جرأت یا حقیقت گروهی) ----------
    await db.execute("""
        CREATE TABLE IF NOT EXISTS inline_games (
            game_id       TEXT PRIMARY KEY,              -- شناسه یکتای بازی
            owner_id      INTEGER NOT NULL,              -- سازنده بازی
            inline_msg_id TEXT,                          -- شناسه پیام اینلاین برای ادیت
            players       TEXT DEFAULT '',               -- لیست بازیکنان (JSON)
            status        TEXT DEFAULT 'lobby',          -- lobby / playing / finished
            turn_index    INTEGER DEFAULT 0,             -- اندیس نوبت جاری
            current_q     TEXT DEFAULT '',               -- متن سوال جاری
            current_type  TEXT DEFAULT 'truth',          -- نوع سوال جاری (truth/dare)
            current_cat   TEXT DEFAULT 'normal',         -- دسته سوال جاری (normal/plus18)
            current_gender TEXT DEFAULT 'any',           -- جنسیت سوال جاری
            created_at    INTEGER DEFAULT 0
        )
    """)

    # ---------- جدول بانک سوالات جرأت/حقیقت ----------
    await db.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            q_type     TEXT NOT NULL,                    -- 'truth' (حقیقت) یا 'dare' (جرأت)
            category   TEXT DEFAULT 'normal',            -- 'normal' (عادی) / 'plus18' (+18)
            gender     TEXT DEFAULT 'any',               -- منسوخ: همیشه 'any' (بدون تفکیک جنسیت)
            text       TEXT NOT NULL,                    -- متن سوال
            is_approved INTEGER DEFAULT 1,               -- آیا توسط ادمین تایید شده؟
            submitted_by INTEGER,                        -- کاربر ثبت‌کننده (در صورت ثبت توسط کاربر)
            created_at INTEGER DEFAULT 0
        )
    """)

    # ---------- جدول تنظیمات ربات ----------
    await db.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key   TEXT PRIMARY KEY,
            value TEXT
        )
    """)

    # ---------- جدول لایک‌ها (جلوگیری از لایک تکراری) ----------
    await db.execute("""
        CREATE TABLE IF NOT EXISTS likes (
            liker_id INTEGER NOT NULL,                   -- لایک‌کننده
            liked_id INTEGER NOT NULL,                   -- لایک‌شونده
            created_at INTEGER DEFAULT 0,
            PRIMARY KEY (liker_id, liked_id)
        )
    """)

    # ---------- جدول دوستی‌ها ----------
    await db.execute("""
        CREATE TABLE IF NOT EXISTS friends (
            user_id   INTEGER NOT NULL,                  -- درخواست‌دهنده
            friend_id INTEGER NOT NULL,                  -- طرف مقابل
            status    TEXT DEFAULT 'pending',            -- pending / accepted
            created_at INTEGER DEFAULT 0,
            PRIMARY KEY (user_id, friend_id)
        )
    """)

    # ---------- جدول بلاک‌ها (لیست کاربران بلاک‌شده توسط هر کاربر) ----------
    await db.execute("""
        CREATE TABLE IF NOT EXISTS blocks (
            user_id    INTEGER NOT NULL,                 -- بلاک‌کننده
            blocked_id INTEGER NOT NULL,                 -- بلاک‌شونده
            created_at INTEGER DEFAULT 0,
            PRIMARY KEY (user_id, blocked_id)
        )
    """)

    # ---------- جدول تاریخچه بازی (برای نمایش در پروفایل) ----------
    await db.execute("""
        CREATE TABLE IF NOT EXISTS game_history (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER NOT NULL,                 -- بازیکن
            game_type  TEXT DEFAULT 'anonymous',         -- anonymous / inline / advanced
            detail     TEXT DEFAULT '',                  -- توضیح کوتاه
            created_at INTEGER DEFAULT 0
        )
    """)

    await db.commit()

    # ---------- ایندکس‌ها (شتاب‌دهنده‌ی کوئری‌های آماری، جستجو و سوال تصادفی) ----------
    index_statements = [
        "CREATE INDEX IF NOT EXISTS idx_users_last_active ON users(last_active)",
        "CREATE INDEX IF NOT EXISTS idx_users_registered  ON users(is_registered)",
        "CREATE INDEX IF NOT EXISTS idx_users_banned       ON users(is_banned)",
        "CREATE INDEX IF NOT EXISTS idx_users_gender       ON users(gender)",
        "CREATE INDEX IF NOT EXISTS idx_users_created       ON users(created_at)",
        "CREATE INDEX IF NOT EXISTS idx_questions_lookup    ON questions(q_type, category, is_approved)",
        "CREATE INDEX IF NOT EXISTS idx_questions_approved  ON questions(is_approved)",
        "CREATE INDEX IF NOT EXISTS idx_rooms_active        ON rooms(is_active)",
        "CREATE INDEX IF NOT EXISTS idx_likes_liked         ON likes(liked_id)",
        "CREATE INDEX IF NOT EXISTS idx_history_user        ON game_history(user_id, created_at)",
        "CREATE INDEX IF NOT EXISTS idx_blocks_pair         ON blocks(user_id, blocked_id)",
    ]
    for stmt in index_statements:
        try:
            await db.execute(stmt)
        except Exception:
            pass
    await db.commit()

    # ---------- مهاجرت ساختار (افزودن ستون‌های جدید به دیتابیس‌های قدیمی) ----------
    await _migrate_schema(db)

    # مقداردهی اولیه تنظیمات پیش‌فرض
    for key, value in DEFAULT_SETTINGS.items():
        await db.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
            (key, value),
        )
    await db.commit()


async def _migrate_schema(db: aiosqlite.Connection) -> None:
    """افزودن ستون‌های جدید به جدول users برای سازگاری با دیتابیس‌های قدیمی."""
    async with db.execute("PRAGMA table_info(users)") as cur:
        cols = {row["name"] for row in await cur.fetchall()}

    new_columns = {
        "bio": "TEXT DEFAULT ''",
        "photo_id": "TEXT DEFAULT ''",
        "silent_until": "INTEGER DEFAULT 0",
    }
    for col, ddl in new_columns.items():
        if col not in cols:
            try:
                await db.execute(f"ALTER TABLE users ADD COLUMN {col} {ddl}")
            except Exception:
                pass
    await db.commit()


# ============================================================
#                     توابع تنظیمات (settings)
# ============================================================
async def get_setting(key: str, default: str = "") -> str:
    """خواندن یک تنظیم از دیتابیس."""
    db = await get_db()
    async with db.execute("SELECT value FROM settings WHERE key = ?", (key,)) as cur:
        row = await cur.fetchone()
    return row["value"] if row else default


async def set_setting(key: str, value: str) -> None:
    """ذخیره/به‌روزرسانی یک تنظیم."""
    db = await get_db()
    await db.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
    await db.commit()


# ============================================================
#                     توابع کاربران (users)
# ============================================================
async def get_user(user_id: int) -> Optional[aiosqlite.Row]:
    """دریافت اطلاعات یک کاربر."""
    db = await get_db()
    async with db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)) as cur:
        return await cur.fetchone()


async def create_user(user_id: int, username: str = "", referred_by: Optional[int] = None) -> None:
    """ساخت رکورد اولیه کاربر در بدو ورود (در صورت عدم وجود)."""
    db = await get_db()
    now = int(time.time())
    await db.execute(
        "INSERT OR IGNORE INTO users (user_id, username, referred_by, last_active, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (user_id, username, referred_by, now, now),
    )
    await db.commit()


async def update_user(user_id: int, **fields: Any) -> None:
    """به‌روزرسانی فیلدهای دلخواه کاربر. مثال: update_user(123, coins=10, name='Ali')"""
    if not fields:
        return
    db = await get_db()
    columns = ", ".join(f"{k} = ?" for k in fields)
    values = list(fields.values()) + [user_id]
    await db.execute(f"UPDATE users SET {columns} WHERE user_id = ?", values)
    await db.commit()


async def touch_user(user_id: int) -> None:
    """به‌روزرسانی زمان آخرین فعالیت کاربر."""
    await update_user(user_id, last_active=int(time.time()))


async def add_coins(user_id: int, amount: int) -> None:
    """افزایش/کاهش موجودی سکه کاربر."""
    db = await get_db()
    await db.execute(
        "UPDATE users SET coins = coins + ? WHERE user_id = ?", (amount, user_id)
    )
    await db.commit()


async def add_score(user_id: int, amount: int) -> None:
    """افزایش امتیاز کاربر (برای لیدربورد)."""
    db = await get_db()
    await db.execute(
        "UPDATE users SET score = score + ? WHERE user_id = ?", (amount, user_id)
    )
    await db.commit()


async def get_top_users(limit: int = 10) -> list[aiosqlite.Row]:
    """دریافت لیست کاربران برتر بر اساس امتیاز."""
    db = await get_db()
    async with db.execute(
        "SELECT * FROM users WHERE is_registered = 1 ORDER BY score DESC LIMIT ?",
        (limit,),
    ) as cur:
        return await cur.fetchall()


async def get_all_user_ids() -> list[int]:
    """دریافت آیدی همه کاربران (برای ارسال همگانی)."""
    db = await get_db()
    async with db.execute("SELECT user_id FROM users WHERE is_banned = 0") as cur:
        rows = await cur.fetchall()
    return [r["user_id"] for r in rows]


async def count_users() -> int:
    """تعداد کل کاربران."""
    db = await get_db()
    async with db.execute("SELECT COUNT(*) AS c FROM users") as cur:
        row = await cur.fetchone()
    return row["c"]


async def count_online_users(window: int = 600) -> int:
    """تعداد کاربران آنلاین (فعال در ۱۰ دقیقه اخیر)."""
    db = await get_db()
    threshold = int(time.time()) - window
    async with db.execute(
        "SELECT COUNT(*) AS c FROM users WHERE last_active >= ?", (threshold,)
    ) as cur:
        row = await cur.fetchone()
    return row["c"]


# ============================================================
#                     توابع صف انتظار (queue)
# ============================================================
async def add_to_queue(
    user_id: int,
    mode: str = "normal",
    target_gender: str = "any",
    min_age: int = 12,
    max_age: int = 99,
    last_seen_max: int = 0,
    order_by: str = "online",
) -> None:
    """افزودن کاربر به صف انتظار با فیلترهای مشخص."""
    db = await get_db()
    await db.execute(
        "INSERT OR REPLACE INTO queue "
        "(user_id, mode, target_gender, min_age, max_age, last_seen_max, order_by, joined_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (user_id, mode, target_gender, min_age, max_age, last_seen_max, order_by, int(time.time())),
    )
    await db.commit()


async def remove_from_queue(user_id: int) -> None:
    """حذف کاربر از صف انتظار."""
    db = await get_db()
    await db.execute("DELETE FROM queue WHERE user_id = ?", (user_id,))
    await db.commit()


async def get_queue_entry(user_id: int) -> Optional[aiosqlite.Row]:
    """دریافت رکورد صف یک کاربر."""
    db = await get_db()
    async with db.execute("SELECT * FROM queue WHERE user_id = ?", (user_id,)) as cur:
        return await cur.fetchone()


async def find_match(user_id: int, want_gender: str = "any") -> Optional[aiosqlite.Row]:
    """
    یافتن یک حریف مناسب از صف برای کاربر فعلی (جستجوی معمولی).
    شرط‌ها: جنسیت دلخواه کاربر + جنسیت دلخواه طرف مقابل باید سازگار باشد.
    شرط‌ها فقط بر اساس جنسیت سازگار تعیین می‌شوند.
    """
    db = await get_db()
    me = await get_user(user_id)
    my_gender = me["gender"] if me else "any"

    # شرط: کاربر دیگری در صف باشد که جنسیتش مطابق خواسته ما و جنسیت ما مطابق خواسته او باشد
    query = """
        SELECT q.*, u.gender AS u_gender, u.name AS u_name
        FROM queue q
        JOIN users u ON u.user_id = q.user_id
        WHERE q.user_id != ?
          AND u.is_banned = 0
          AND (? = 'any' OR u.gender = ?)
          AND (q.target_gender = 'any' OR q.target_gender = ?)
        ORDER BY q.joined_at ASC
        LIMIT 1
    """
    async with db.execute(query, (user_id, want_gender, want_gender, my_gender)) as cur:
        return await cur.fetchone()


async def count_queue() -> int:
    """تعداد افراد در صف انتظار."""
    db = await get_db()
    async with db.execute("SELECT COUNT(*) AS c FROM queue") as cur:
        row = await cur.fetchone()
    return row["c"]


# ============================================================
#         توابع جستجوی پیشرفته کاربران آنلاین
# ============================================================
async def search_online_users(
    exclude_id: int,
    target_gender: str = "any",
    min_age: int = 12,
    max_age: int = 99,
    last_seen_max: int = 0,
    order_by: str = "online",
    offset: int = 0,
    limit: int = 8,
) -> tuple[list[aiosqlite.Row], int]:
    """
    جستجوی کاربران آنلاین واجد شرایط برای چت پیشرفته.
    بازگشت: (لیست کاربران صفحه فعلی، تعداد کل نتایج)

    """
    db = await get_db()
    conditions = [
        "user_id != ?",
        "is_banned = 0",
        "is_registered = 1",
        "age >= ?",
        "age <= ?",
    ]
    params: list[Any] = [exclude_id, min_age, max_age]

    # فیلتر جنسیت هدف
    if target_gender != "any":
        conditions.append("gender = ?")
        params.append(target_gender)

    # فیلتر آخرین زمان حضور
    if last_seen_max > 0:
        threshold = int(time.time()) - last_seen_max
        conditions.append("last_active >= ?")
        params.append(threshold)

    where_clause = " AND ".join(conditions)

    # تعیین ترتیب نمایش (اولویت‌بندی)
    order_map = {
        "online": "last_active DESC",   # جدیدترین آنلاین‌ها
        "age_asc": "age ASC",            # کمترین سن
        "age_desc": "age DESC",          # بیشترین سن
    }
    order_sql = order_map.get(order_by, "last_active DESC")

    # شمارش کل نتایج
    count_sql = f"SELECT COUNT(*) AS c FROM users WHERE {where_clause}"
    async with db.execute(count_sql, params) as cur:
        total = (await cur.fetchone())["c"]

    # دریافت صفحه فعلی
    data_sql = (
        f"SELECT * FROM users WHERE {where_clause} "
        f"ORDER BY {order_sql} LIMIT ? OFFSET ?"
    )
    async with db.execute(data_sql, params + [limit, offset]) as cur:
        rows = await cur.fetchall()

    return rows, total


# ============================================================
#                     توابع اتاق‌ها (rooms)
# ============================================================
async def create_room(user1: int, user2: int) -> int:
    """ساخت اتاق چت ناشناس و ثبت وضعیت دو کاربر."""
    db = await get_db()
    cur = await db.execute(
        "INSERT INTO rooms (user1, user2, is_active, created_at) VALUES (?, ?, 1, ?)",
        (user1, user2, int(time.time())),
    )
    room_id = cur.lastrowid
    # به‌روزرسانی وضعیت هر دو کاربر
    await db.execute(
        "UPDATE users SET chat_state='chatting', current_room=? WHERE user_id IN (?, ?)",
        (room_id, user1, user2),
    )
    # حذف هر دو از صف
    await db.execute("DELETE FROM queue WHERE user_id IN (?, ?)", (user1, user2))
    await db.commit()
    return room_id


async def get_room(room_id: int) -> Optional[aiosqlite.Row]:
    """دریافت اطلاعات اتاق."""
    db = await get_db()
    async with db.execute("SELECT * FROM rooms WHERE room_id = ?", (room_id,)) as cur:
        return await cur.fetchone()


async def get_partner_id(user_id: int) -> Optional[int]:
    """یافتن آیدی طرف مقابل کاربر در اتاق فعلی."""
    user = await get_user(user_id)
    if not user or not user["current_room"]:
        return None
    room = await get_room(user["current_room"])
    if not room or not room["is_active"]:
        return None
    return room["user2"] if room["user1"] == user_id else room["user1"]


async def close_room(room_id: int) -> None:
    """بستن اتاق و بازگرداندن کاربران به حالت idle."""
    db = await get_db()
    room = await get_room(room_id)
    if not room:
        return
    await db.execute("UPDATE rooms SET is_active=0 WHERE room_id=?", (room_id,))
    await db.execute(
        "UPDATE users SET chat_state='idle', current_room=NULL WHERE user_id IN (?, ?)",
        (room["user1"], room["user2"]),
    )
    await db.commit()


async def count_active_rooms() -> int:
    """تعداد اتاق‌های چت فعال."""
    db = await get_db()
    async with db.execute("SELECT COUNT(*) AS c FROM rooms WHERE is_active=1") as cur:
        row = await cur.fetchone()
    return row["c"]


# ============================================================
#                 توابع بازی اینلاین (inline_games)
# ============================================================
import json


async def create_inline_game(
    game_id: str, owner_id: int, owner_name: str | None = None
) -> None:
    """
    ساخت یک بازی اینلاین جدید.

    درخواست کارفرما: سازنده‌ی بازی نیازی به زدن «پایه‌ام» ندارد و باید
    به‌صورت خودکار به‌عنوان اولین بازیکن در لیست قرار بگیرد. اگر owner_name
    داده شود، سازنده در همان لحظه‌ی ساخت به‌عنوان بازیکن ثبت می‌شود.
    """
    db = await get_db()
    # اگر نام سازنده موجود باشد او را به‌عنوان اولین بازیکن قرار می‌دهیم.
    initial_players = "[]"
    if owner_name:
        initial_players = json.dumps(
            [{"id": owner_id, "name": owner_name}], ensure_ascii=False
        )
    # INSERT OR IGNORE تا اگر بازی قبلاً ساخته شده باشد، بازیکنان فعلی پاک نشوند.
    await db.execute(
        "INSERT OR IGNORE INTO inline_games "
        "(game_id, owner_id, players, status, turn_index, created_at) "
        "VALUES (?, ?, ?, 'lobby', 0, ?)",
        (game_id, owner_id, initial_players, int(time.time())),
    )
    await db.commit()


async def get_inline_game(game_id: str) -> Optional[aiosqlite.Row]:
    """دریافت اطلاعات بازی اینلاین."""
    db = await get_db()
    async with db.execute("SELECT * FROM inline_games WHERE game_id=?", (game_id,)) as cur:
        return await cur.fetchone()


async def update_inline_game(game_id: str, **fields: Any) -> None:
    """به‌روزرسانی فیلدهای بازی اینلاین."""
    if not fields:
        return
    db = await get_db()
    columns = ", ".join(f"{k} = ?" for k in fields)
    values = list(fields.values()) + [game_id]
    await db.execute(f"UPDATE inline_games SET {columns} WHERE game_id=?", values)
    await db.commit()


async def get_game_players(game_id: str) -> list[dict]:
    """دریافت لیست بازیکنان بازی به صورت لیست دیکشنری."""
    game = await get_inline_game(game_id)
    if not game:
        return []
    return json.loads(game["players"] or "[]")


def current_turn_player(players: list[dict], turn_index: int) -> Optional[dict]:
    """
    بازیکنِ صاحب نوبتِ جاری را بر اساس turn_index و لیست فعلی برمی‌گرداند.

    این تابع تنها مرجع محاسبهٔ «صاحب نوبت» است تا نمایشِ نوبت و بررسیِ مالکیتِ
    نوبت هرگز با هم اختلاف پیدا نکنند (منشأ باگِ «نوبتت نیست» با وجود نوبت بودن).
    اگر بازیکنی وجود نداشته باشد None برمی‌گرداند.
    """
    if not players:
        return None
    return players[turn_index % len(players)]


async def add_game_player(game_id: str, user_id: int, name: str) -> bool:
    """
    افزودن بازیکن به بازی. اگر قبلاً اضافه شده باشد False برمی‌گرداند.

    بازیکن جدید همیشه به انتهای لیست اضافه می‌شود؛ چون index جدید (len(players))
    برابر یا بزرگ‌تر از موقعیت نوبتِ جاری است، صاحب نوبتِ فعلی تغییر نمی‌کند و
    نیازی به دست‌کاری turn_index نیست.
    """
    game = await get_inline_game(game_id)
    if not game:
        return False
    players = json.loads(game["players"] or "[]")
    if any(p["id"] == user_id for p in players):
        return False
    players.append({"id": user_id, "name": name})
    await update_inline_game(game_id, players=json.dumps(players, ensure_ascii=False))
    return True


async def remove_game_player(game_id: str, user_id: int) -> bool:
    """
    حذف یک بازیکن از بازی (مثلاً وقتی آفلاین شده است).

    اندیس نوبت (turn_index) را طوری تنظیم می‌کند که نوبت بازی به‌هم نخورد:
    اگر بازیکنِ حذف‌شده قبل از موقعیت نوبتِ جاری باشد، اندیس یک واحد کم می‌شود
    تا همان بازیکنی که نوبتش بود همچنان نوبتش بماند.

    در صورت موفقیت True و در صورت نبودن بازیکن False برمی‌گرداند.
    """
    game = await get_inline_game(game_id)
    if not game:
        return False
    players = json.loads(game["players"] or "[]")
    idx = next((i for i, p in enumerate(players) if p["id"] == user_id), -1)
    if idx == -1:
        return False

    # شناسهٔ صاحبِ نوبتِ فعلی را «قبل» از حذف نگه می‌داریم تا بتوانیم پس از حذف
    # دقیقاً روی همان بازیکن بمانیم (ردیابی نوبت با شناسه، نه با موقعیت شکنندهٔ index).
    prev_current = players[game["turn_index"] % len(players)]
    prev_current_id = prev_current["id"]

    players.pop(idx)

    if players:
        if prev_current_id == user_id:
            # صاحبِ نوبت حذف شد؛ نوبت به بازیکنی می‌رسد که اکنون در همان موقعیت است
            # (اگر آخرین بازیکن بود، به ابتدای لیست برمی‌گردیم).
            new_turn = idx % len(players)
        else:
            # روی همان صاحب نوبتِ قبلی می‌مانیم؛ اندیس جدیدش را پیدا می‌کنیم.
            new_turn = next(
                (i for i, p in enumerate(players) if p["id"] == prev_current_id), 0
            )
    else:
        new_turn = 0

    await update_inline_game(
        game_id,
        players=json.dumps(players, ensure_ascii=False),
        turn_index=new_turn,
    )
    return True


async def set_game_player_name(game_id: str, user_id: int, name: str) -> None:
    """به‌روزرسانی نام نمایشی یک بازیکن (در صورت وجود) بدون افزودن مجدد."""
    players = await get_game_players(game_id)
    changed = False
    for p in players:
        if p["id"] == user_id and p.get("name") != name:
            p["name"] = name
            changed = True
    if changed:
        await update_inline_game(game_id, players=json.dumps(players, ensure_ascii=False))


# ============================================================
#                 توابع بانک سوالات (questions)
# ============================================================
async def add_question(
    q_type: str,
    text: str,
    category: str = "normal",
    gender: str = "any",
    is_approved: int = 1,
    submitted_by: Optional[int] = None,
) -> None:
    """افزودن سوال جدید به بانک."""
    db = await get_db()
    await db.execute(
        "INSERT INTO questions (q_type, category, gender, text, is_approved, submitted_by, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (q_type, category, gender, text, is_approved, submitted_by, int(time.time())),
    )
    await db.commit()


async def get_random_question(q_type: str, category: str = "normal", gender: str = "any") -> Optional[str]:
    """دریافت یک سوال تصادفی بر اساس نوع و دسته.

    دسته‌ها فقط دو حالت دارند: 'normal' (عادی) و 'plus18' (+18).
    هیچ تفکیک جنسیتی روی سوالات اعمال نمی‌شود؛ پارامتر gender صرفاً برای
    سازگاری با امضای قدیمی توابع نگه داشته شده و در فیلتر استفاده نمی‌شود.
    """
    db = await get_db()
    cat = "plus18" if category == "plus18" else "normal"

    # روش سریع: یک offset تصادفی روی تعداد ردیف‌های واجد شرایط می‌زنیم.
    # این روش (بر خلاف ORDER BY RANDOM()) کل جدول را مرتب نمی‌کند و با
    # ایندکس idx_questions_lookup بسیار سریع است.
    async with db.execute(
        "SELECT COUNT(*) AS c FROM questions "
        "WHERE q_type=? AND category=? AND is_approved=1",
        (q_type, cat),
    ) as cur:
        total = (await cur.fetchone())["c"]

    if total == 0:
        return None

    import random as _random
    offset = _random.randint(0, total - 1)
    async with db.execute(
        "SELECT text FROM questions WHERE q_type=? AND category=? AND is_approved=1 "
        "LIMIT 1 OFFSET ?",
        (q_type, cat, offset),
    ) as cur:
        row = await cur.fetchone()
    return row["text"] if row else None


async def get_pending_questions() -> list[aiosqlite.Row]:
    """دریافت سوالات در انتظار تایید ادمین."""
    db = await get_db()
    async with db.execute(
        "SELECT * FROM questions WHERE is_approved = 0 ORDER BY created_at ASC"
    ) as cur:
        return await cur.fetchall()


async def approve_question(q_id: int) -> Optional[int]:
    """تایید سوال توسط ادمین. آیدی ثبت‌کننده را برمی‌گرداند تا پاداش بگیرد."""
    db = await get_db()
    async with db.execute(
        "SELECT submitted_by FROM questions WHERE id=?", (q_id,)
    ) as cur:
        row = await cur.fetchone()
    if not row:
        return None
    await db.execute("UPDATE questions SET is_approved=1 WHERE id=?", (q_id,))
    await db.commit()
    return row["submitted_by"]


async def reject_question(q_id: int) -> None:
    """رد و حذف سوال توسط ادمین."""
    db = await get_db()
    await db.execute("DELETE FROM questions WHERE id=?", (q_id,))
    await db.commit()


async def count_questions() -> int:
    """تعداد کل سوالات تایید‌شده."""
    db = await get_db()
    async with db.execute("SELECT COUNT(*) AS c FROM questions WHERE is_approved=1") as cur:
        row = await cur.fetchone()
    return row["c"]


# ============================================================
#                 توابع لایک و دوستی (likes / friends)
# ============================================================
async def add_like(liker_id: int, liked_id: int) -> bool:
    """ثبت لایک. اگر قبلاً لایک شده باشد False برمی‌گرداند."""
    db = await get_db()
    try:
        await db.execute(
            "INSERT INTO likes (liker_id, liked_id, created_at) VALUES (?, ?, ?)",
            (liker_id, liked_id, int(time.time())),
        )
        await db.commit()
        return True
    except aiosqlite.IntegrityError:
        return False  # لایک تکراری


async def count_likes(user_id: int) -> int:
    """تعداد لایک‌های دریافتی یک کاربر."""
    db = await get_db()
    async with db.execute(
        "SELECT COUNT(*) AS c FROM likes WHERE liked_id=?", (user_id,)
    ) as cur:
        row = await cur.fetchone()
    return row["c"]


async def add_friend_request(user_id: int, friend_id: int) -> bool:
    """ثبت درخواست دوستی."""
    db = await get_db()
    try:
        await db.execute(
            "INSERT INTO friends (user_id, friend_id, status, created_at) "
            "VALUES (?, ?, 'accepted', ?)",
            (user_id, friend_id, int(time.time())),
        )
        await db.commit()
        return True
    except aiosqlite.IntegrityError:
        return False  # درخواست تکراری


async def get_friends(user_id: int, limit: int = 30) -> list[aiosqlite.Row]:
    """دریافت لیست دوستان یک کاربر (هر دو جهت رابطه)."""
    db = await get_db()
    query = """
        SELECT u.* FROM users u
        JOIN friends f ON (
            (f.user_id = ? AND f.friend_id = u.user_id)
            OR (f.friend_id = ? AND f.user_id = u.user_id)
        )
        GROUP BY u.user_id
        ORDER BY f.created_at DESC
        LIMIT ?
    """
    async with db.execute(query, (user_id, user_id, limit)) as cur:
        return await cur.fetchall()


async def get_liked_by(user_id: int, limit: int = 30) -> list[aiosqlite.Row]:
    """دریافت لیست کاربرانی که این کاربر را لایک کرده‌اند."""
    db = await get_db()
    query = """
        SELECT u.* FROM users u
        JOIN likes l ON l.liker_id = u.user_id
        WHERE l.liked_id = ?
        ORDER BY l.created_at DESC
        LIMIT ?
    """
    async with db.execute(query, (user_id, limit)) as cur:
        return await cur.fetchall()


# ============================================================
#                 توابع تاریخچه بازی (game_history)
# ============================================================
async def add_game_history(user_id: int, game_type: str, detail: str = "") -> None:
    """ثبت یک رکورد تاریخچه بازی."""
    db = await get_db()
    await db.execute(
        "INSERT INTO game_history (user_id, game_type, detail, created_at) VALUES (?, ?, ?, ?)",
        (user_id, game_type, detail, int(time.time())),
    )
    await db.commit()


async def get_game_history(user_id: int, limit: int = 15) -> list[aiosqlite.Row]:
    """دریافت تاریخچه بازی یک کاربر."""
    db = await get_db()
    async with db.execute(
        "SELECT * FROM game_history WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
        (user_id, limit),
    ) as cur:
        return await cur.fetchall()


# ============================================================
#                 توابع آماری تکمیلی (برای پنل ادمین)
# ============================================================
async def count_users_today() -> int:
    """تعداد کاربران ثبت‌نام‌شده در ۲۴ ساعت اخیر."""
    db = await get_db()
    threshold = int(time.time()) - 86400
    async with db.execute(
        "SELECT COUNT(*) AS c FROM users WHERE created_at >= ?", (threshold,)
    ) as cur:
        return (await cur.fetchone())["c"]


async def count_registered() -> int:
    """تعداد کاربران ثبت‌نام‌کامل."""
    db = await get_db()
    async with db.execute(
        "SELECT COUNT(*) AS c FROM users WHERE is_registered = 1"
    ) as cur:
        return (await cur.fetchone())["c"]


async def count_banned() -> int:
    """تعداد کاربران مسدود."""
    db = await get_db()
    async with db.execute(
        "SELECT COUNT(*) AS c FROM users WHERE is_banned = 1"
    ) as cur:
        return (await cur.fetchone())["c"]


async def sum_coins() -> int:
    """مجموع کل سکه‌های در گردش."""
    db = await get_db()
    async with db.execute("SELECT COALESCE(SUM(coins), 0) AS s FROM users") as cur:
        return (await cur.fetchone())["s"]


async def count_pending_questions() -> int:
    """تعداد سوالات در انتظار تایید."""
    db = await get_db()
    async with db.execute(
        "SELECT COUNT(*) AS c FROM questions WHERE is_approved = 0"
    ) as cur:
        return (await cur.fetchone())["c"]


async def get_gender_stats() -> tuple[int, int]:
    """تعداد کاربران پسر و دختر (ثبت‌نام‌شده)."""
    db = await get_db()
    async with db.execute(
        "SELECT COUNT(*) AS c FROM users WHERE gender='male' AND is_registered=1"
    ) as cur:
        male = (await cur.fetchone())["c"]
    async with db.execute(
        "SELECT COUNT(*) AS c FROM users WHERE gender='female' AND is_registered=1"
    ) as cur:
        female = (await cur.fetchone())["c"]
    return male, female


# ============================================================
#                 توابع بلاک (blocks)
# ============================================================
async def block_user(user_id: int, blocked_id: int) -> bool:
    """افزودن یک کاربر به لیست بلاک. اگر قبلاً بلاک شده باشد False برمی‌گرداند."""
    db = await get_db()
    try:
        await db.execute(
            "INSERT INTO blocks (user_id, blocked_id, created_at) VALUES (?, ?, ?)",
            (user_id, blocked_id, int(time.time())),
        )
        await db.commit()
        return True
    except aiosqlite.IntegrityError:
        return False


async def unblock_user(user_id: int, blocked_id: int) -> None:
    """حذف یک کاربر از لیست بلاک."""
    db = await get_db()
    await db.execute(
        "DELETE FROM blocks WHERE user_id = ? AND blocked_id = ?",
        (user_id, blocked_id),
    )
    await db.commit()


async def is_blocked(user_id: int, blocked_id: int) -> bool:
    """بررسی اینکه آیا user_id کاربر blocked_id را بلاک کرده است."""
    db = await get_db()
    async with db.execute(
        "SELECT 1 FROM blocks WHERE user_id = ? AND blocked_id = ?",
        (user_id, blocked_id),
    ) as cur:
        return (await cur.fetchone()) is not None


async def is_blocked_either(a: int, b: int) -> bool:
    """بررسی اینکه آیا هرکدام از دو کاربر دیگری را بلاک کرده است."""
    db = await get_db()
    async with db.execute(
        "SELECT 1 FROM blocks WHERE (user_id=? AND blocked_id=?) OR (user_id=? AND blocked_id=?) LIMIT 1",
        (a, b, b, a),
    ) as cur:
        return (await cur.fetchone()) is not None


async def get_blocked_users(user_id: int, limit: int = 50) -> list[aiosqlite.Row]:
    """دریافت لیست کاربرانی که این کاربر بلاک کرده است."""
    db = await get_db()
    query = """
        SELECT u.* FROM users u
        JOIN blocks b ON b.blocked_id = u.user_id
        WHERE b.user_id = ?
        ORDER BY b.created_at DESC
        LIMIT ?
    """
    async with db.execute(query, (user_id, limit)) as cur:
        return await cur.fetchall()


# ============================================================
#                 توابع تکمیلی پنل ادمین
# ============================================================
async def get_users_page(offset: int = 0, limit: int = 10) -> tuple[list[aiosqlite.Row], int]:
    """دریافت یک صفحه از کاربران ثبت‌نام‌شده (برای پنل ادمین)."""
    db = await get_db()
    async with db.execute("SELECT COUNT(*) AS c FROM users WHERE is_registered = 1") as cur:
        total = (await cur.fetchone())["c"]
    async with db.execute(
        "SELECT * FROM users WHERE is_registered = 1 ORDER BY created_at DESC LIMIT ? OFFSET ?",
        (limit, offset),
    ) as cur:
        rows = await cur.fetchall()
    return rows, total
