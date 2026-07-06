"""
داده‌های دموی ساختگی (Fake/Demo Data)
======================================
این ماژول دیتابیس را با کاربران، آمار، لایک‌ها، دوستی‌ها و تاریخچه بازیِ ساختگی
پر می‌کند تا کارفرما بتواند تمام قابلیت‌های ربات را بدون نیاز به کاربر واقعی ببیند.

⚠️ این داده‌ها کاملاً فیک هستند و فقط برای نمایش دمو استفاده می‌شوند.
   آیدی کاربران دمو از یک بازه‌ی مصنوعی (۹۰۰۰۰۰۰۰۰+) انتخاب شده تا با
   کاربران واقعی تلگرام تداخل نداشته باشند.
"""

import time
import random

from ..database import get_db
from ..config import ADMIN_IDS


# آیدی پایه برای کاربران دمو (خارج از بازه واقعی برای جلوگیری از تداخل)
DEMO_BASE_ID = 900_000_000

# نام‌های نمونه فارسی
MALE_NAMES = [
    "حسین", "مهراد", "احسان", "امیرعلی", "سینا", "محمد طیبی", "بابک",
    "آرش", "پارسا", "کیان", "رضا", "علی", "نیما", "سامان", "پویا",
]
FEMALE_NAMES = [
    "نیلوفر", "زهرا", "نازنین", "سارا", "مهسا", "تینا", "یلدا",
    "آیدا", "رها", "ترانه", "بهار", "غزل", "نگار", "هستی", "ملیکا",
]


async def seed_demo_data_if_empty() -> None:
    """
    در صورتی که هنوز کاربر دموی ساختگی ساخته نشده، یک مجموعه کامل داده دمو می‌سازد.
    """
    db = await get_db()

    # بررسی اینکه آیا قبلاً داده دمو ساخته شده است
    async with db.execute(
        "SELECT COUNT(*) AS c FROM users WHERE user_id >= ?", (DEMO_BASE_ID,)
    ) as cur:
        existing = (await cur.fetchone())["c"]
    if existing > 0:
        return  # قبلاً ساخته شده

    now = int(time.time())
    demo_users = []

    # امتیازهای ساختگی مطابق نمونه کارفرما برای لیدربورد
    leaderboard_scores = [790962, 3770, 3749, 3736, 3674, 3580, 3490, 3440, 3440, 3390]

    # ---------- ساخت ۱۰ کاربر برتر (لیدربورد) ----------
    top_names = ["حسین", "مهراد دو", "احسان", "امیرعلی", "سینا",
                 "امیر محمد طیبی", "نیلوفر", "زهرا", "محمد", "بابک"]
    for i, name in enumerate(top_names):
        uid = DEMO_BASE_ID + i + 1
        gender = "female" if name in ("نیلوفر", "زهرا") else "male"
        demo_users.append({
            "user_id": uid,
            "username": f"demo_user_{i+1}",
            "name": name,
            "gender": gender,
            "age": random.randint(18, 35),
            "coins": random.randint(20, 500),
            "score": leaderboard_scores[i],
            "last_active": now - random.randint(30, 6000),
            "likes": random.randint(5, 80),
        })

    # ---------- ساخت ۴۰ کاربر دموی معمولی (برای لیست‌های جستجو) ----------
    for i in range(40):
        uid = DEMO_BASE_ID + 100 + i
        is_female = random.random() < 0.45
        name = random.choice(FEMALE_NAMES if is_female else MALE_NAMES)
        demo_users.append({
            "user_id": uid,
            "username": f"demo_{i}",
            "name": name,
            "gender": "female" if is_female else "male",
            "age": random.randint(15, 45),
            "coins": random.randint(0, 200),
            "score": random.randint(0, 1500),
            # بخشی آنلاین (در ۱۰ دقیقه اخیر)، بخشی آفلاین
            "last_active": now - random.choice(
                [random.randint(10, 590), random.randint(700, 200000)]
            ),
            "likes": random.randint(0, 40),
        })

    # ---------- درج کاربران ----------
    for u in demo_users:
        await db.execute(
            "INSERT OR IGNORE INTO users "
            "(user_id, username, name, gender, age, coins, score, "
            " chat_state, last_active, is_registered, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 'idle', ?, 1, ?)",
            (
                u["user_id"], u["username"], u["name"], u["gender"], u["age"],
                u["coins"], u["score"], u["last_active"],
                now - random.randint(0, 2_000_000),
            ),
        )

    # ---------- درج لایک‌های ساختگی ----------
    user_ids = [u["user_id"] for u in demo_users]
    for u in demo_users:
        like_count = u["likes"]
        likers = random.sample(user_ids, min(like_count, len(user_ids) - 1))
        for liker in likers:
            if liker == u["user_id"]:
                continue
            await db.execute(
                "INSERT OR IGNORE INTO likes (liker_id, liked_id, created_at) VALUES (?, ?, ?)",
                (liker, u["user_id"], now - random.randint(0, 500000)),
            )

    # ---------- درج چند رابطه دوستی ساختگی ----------
    for _ in range(25):
        a, b = random.sample(user_ids, 2)
        await db.execute(
            "INSERT OR IGNORE INTO friends (user_id, friend_id, status, created_at) "
            "VALUES (?, ?, 'accepted', ?)",
            (a, b, now - random.randint(0, 400000)),
        )

    # ---------- درج تاریخچه بازی ساختگی ----------
    sample_history = [
        ("anonymous", "چت ناشناس با یک کاربر"),
        ("inline", "بازی جرأت یا حقیقت گروهی"),
        ("advanced", "چت پیشرفته با فیلتر سن"),
    ]
    for u in demo_users[:15]:
        for _ in range(random.randint(1, 5)):
            gt, detail = random.choice(sample_history)
            await db.execute(
                "INSERT INTO game_history (user_id, game_type, detail, created_at) "
                "VALUES (?, ?, ?, ?)",
                (u["user_id"], gt, detail, now - random.randint(0, 600000)),
            )

    # ---------- اتصال داده دمو به آیدی ادمین/کارفرما ----------
    # تا وقتی کارفرما ربات را /start می‌کند، لیست دوستان، لایک‌ها و تاریخچهٔ
    # بازیِ خودش هم پر باشد و بتواند همهٔ فیچرها را روی پروفایل خودش ببیند.
    for admin_id in ADMIN_IDS:
        if not admin_id:
            continue

        # چند دوست برای ادمین (رابطهٔ پذیرفته‌شده با کاربران دمو)
        for friend_id in random.sample(user_ids, min(8, len(user_ids))):
            await db.execute(
                "INSERT OR IGNORE INTO friends (user_id, friend_id, status, created_at) "
                "VALUES (?, ?, 'accepted', ?)",
                (admin_id, friend_id, now - random.randint(0, 400000)),
            )

        # چند لایق دریافتی برای ادمین (کاربران دمو، ادمین را لایک کرده‌اند)
        for liker_id in random.sample(user_ids, min(15, len(user_ids))):
            await db.execute(
                "INSERT OR IGNORE INTO likes (liker_id, liked_id, created_at) VALUES (?, ?, ?)",
                (liker_id, admin_id, now - random.randint(0, 500000)),
            )

        # چند رکورد تاریخچهٔ بازی برای ادمین
        for _ in range(random.randint(4, 7)):
            gt, detail = random.choice(sample_history)
            await db.execute(
                "INSERT INTO game_history (user_id, game_type, detail, created_at) "
                "VALUES (?, ?, ?, ?)",
                (admin_id, gt, detail, now - random.randint(0, 600000)),
            )

    await db.commit()
