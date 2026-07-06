<div align="center">

# 🎲 Dare or Truth — Anonymous Chat Telegram Bot
### ربات تلگرام «جرأت یا حقیقت» و چت ناشناس

یک ربات تلگرام کامل، ماژولار و کاملاً **Async** برای بازی «جرأت یا حقیقت»، چت ناشناس، بازی گروهی اینلاین با دوستان، سیستم اقتصادی سکه و یک پنل مدیریت حرفه‌ای.

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white">
  <img alt="aiogram" src="https://img.shields.io/badge/aiogram-3.29-2CA5E0?logo=telegram&logoColor=white">
  <img alt="SQLite" src="https://img.shields.io/badge/SQLite-async%20(aiosqlite)-003B57?logo=sqlite&logoColor=white">
  <img alt="License" src="https://img.shields.io/badge/License-MIT-green">
  <img alt="Status" src="https://img.shields.io/badge/status-production--ready-brightgreen">
</p>

**Developed by [nauseatt](https://github.com/nauseaTT)**

</div>

---

## 📖 فهرست مطالب

- [معرفی](#-معرفی)
- [امکانات کلیدی](#-امکانات-کلیدی)
- [تکنولوژی‌ها](#️-تکنولوژیها)
- [ساختار پروژه](#-ساختار-پروژه)
- [پیش‌نیازها](#-پیشنیازها)
- [راه‌اندازی سریع (Local)](#-راهاندازی-سریع-local)
- [پیکربندی متغیرهای محیطی](#️-پیکربندی-متغیرهای-محیطی)
- [🚀 راهنمای کامل دیپلوی](#-راهنمای-کامل-دیپلوی)
  - [روش ۱: PM2 (توصیه‌شده)](#روش-۱-اجرا-با-pm2-توصیهشده)
  - [روش ۲: systemd](#روش-۲-اجرا-با-systemd)
  - [روش ۳: Docker](#روش-۳-اجرا-با-docker)
  - [روش ۴: screen / nohup](#روش-۴-اجرای-ساده-با-screen-یا-nohup)
- [ساختار دیتابیس](#️-ساختار-دیتابیس)
- [پنل مدیریت](#️-پنل-مدیریت-admin)
- [امنیت](#-امنیت)
- [عیب‌یابی](#-عیبیابی-troubleshooting)
- [مشارکت](#-مشارکت)
- [لایسنس](#-لایسنس)

---

## 🎯 معرفی

این پروژه یک ربات تلگرام کامل بر پایهٔ **aiogram 3** است که چند تجربهٔ اجتماعی را در یک ربات جمع می‌کند:

- **بازی جرأت یا حقیقت** به‌صورت اینلاین و گروهی با دوستان
- **چت ناشناس دو نفره** با سیستم صف و فیلترهای پیشرفته
- **سیستم اقتصادی سکه** شامل پاداش روزانه، رفرال و خرید با استارز تلگرام
- **پنل مدیریت جامع** برای کنترل کامل ربات بدون نیاز به دانش فنی

کل کدبیس **ماژولار، غیرهمزمان (Async)** و بهینه‌سازی‌شده برای بار بالا است (دیتابیس در حالت WAL با ایندکس‌گذاری کامل).

> ℹ️ **حالت دمو (`DEMO_MODE`)**: با روشن بودن `DEMO_MODE=true`، دیتابیس به‌صورت خودکار با کاربران، لایک‌ها، دوستی‌ها و تاریخچهٔ بازی ساختگی پر می‌شود تا بتوانید همهٔ قابلیت‌ها را بدون کاربر واقعی مشاهده کنید. برای محیط عملیاتی این مقدار را `false` بگذارید.

---

## ✨ امکانات کلیدی

| بخش | توضیح |
|-----|-------|
| 📝 **ثبت‌نام ساده** | نام → جنسیت → سن (بدون فیلتر محل سکونت) |
| 🔒 **جوین اجباری** | قفل عضویت در کانال‌های اسپانسر، قابل فعال/غیرفعال از پنل ادمین |
| 🎲 **بازی با ناشناس** | صف انتظار با انتخاب «فقط دختر / فقط پسر / شانسی» |
| 🚀 **چت و بازی پیشرفته** | فیلتر چندمرحله‌ای (جنسیت هدف، بازهٔ سنی، آخرین حضور، اولویت نمایش) |
| 💬 **محیط چت ناشناس** | انتقال متن/رسانه/ریپلای/ادیت آنی + مشاهدهٔ پروفایل حریف + بلاک |
| 🎳 **بازی اینلاین با دوستان** | با `switch_inline_query`، دعوت دوستان و بازی نوبتی گروهی |
| 👤 **پروفایل پیشرفته** | ویرایش نام/سن/جنسیت/بیو/عکس، لیست دوستان و لایک‌ها، حالت بی‌صدا |
| 🪙 **سیستم سکه** | سکه روزانه، رفرال، پاداش ثبت سوال، خرید با **استارز تلگرام (XTR)** |
| 📜 **راهنمای تعاملی** | منوی شیشه‌ای کامل برای همهٔ بخش‌ها |
| 🛡️ **پنل مدیریت** | آمار جامع، پیام همگانی/مستقیم، مدیریت کاربر، تایید سوالات، تنظیمات |
| 🎨 **دکمه‌های رنگی** | پشتیبانی از دکمه‌های رنگی Telegram Bot API با سازگاری کامل با نسخه‌های قدیمی |

---

## 🛠️ تکنولوژی‌ها

- **[aiogram 3.29](https://docs.aiogram.dev/)** — فریم‌ورک ربات (Async، پشتیبانی کامل Telegram Bot API)
- **[aiosqlite 0.22](https://github.com/omnilib/aiosqlite)** — درایور SQLite غیرهمزمان
- **[python-dotenv 1.2](https://github.com/theskumar/python-dotenv)** — مدیریت متغیرهای محیطی
- **FSM (MemoryStorage)** — مدیریت مراحل چندمرحله‌ای (ثبت‌نام، ویرایش، ادمین)
- **SQLite در حالت WAL** — با ۱۱ ایندکس برای عملکرد بالا و کوئری‌های همزمان
- **Python 3.11+**

---

## 📁 ساختار پروژه

```
.
├── main.py                   # نقطه ورود (init دیتابیس + seed + ثبت روترها + polling)
├── requirements.txt          # وابستگی‌ها
├── ecosystem.config.cjs      # پیکربندی PM2 برای اجرای دائمی
├── tests_changes.py          # تست‌های منطقی پروژه
├── .env.example              # نمونه فایل تنظیمات محیطی
├── .gitignore
└── bot/
    ├── config.py             # تنظیمات ثابت، DEMO_MODE، پکیج سکه، مقادیر پیش‌فرض
    ├── database.py           # مدیریت کامل دیتابیس و توابع CRUD + آمار + بلاک
    ├── data/
    │   ├── seed_questions.py # سوالات اولیهٔ جرأت/حقیقت
    │   └── seed_demo.py      # ساخت دادهٔ دموی ساختگی
    ├── handlers/             # هفت روتر هندلر
    │   ├── start.py          # /start → ثبت‌نام، جوین اجباری، هدیهٔ خوش‌آمد
    │   ├── menu.py           # منوی اصلی + راهنمای تعاملی
    │   ├── anonymous.py      # بازی با ناشناس، صف، چت پیشرفته
    │   ├── chat.py           # محیط چت ناشناس (relay/edit/reply) + بلاک
    │   ├── profile.py        # پروفایل، سکه، خرید، رفرال
    │   ├── inline_game.py    # بازی اینلاین جرأت یا حقیقت
    │   └── admin.py          # پنل مدیریت
    ├── keyboards/            # کیبوردها (ui/reply/inline/game/admin)
    ├── middlewares/
    │   └── activity.py       # میدلور فعالیت + کنترل بلاک
    ├── states/
    │   └── states.py         # State‌های FSM
    └── utils/
        ├── helpers.py        # توابع کمکی (قالب پروفایل، اعداد فارسی، زمان)
        └── join_check.py     # بررسی عضویت در کانال‌های اسپانسر
```

---

## 📋 پیش‌نیازها

- **Python 3.11 یا بالاتر**
- **توکن ربات** از [@BotFather](https://t.me/BotFather)
- **آیدی عددی ادمین** از [@userinfobot](https://t.me/userinfobot)
- (اختیاری برای اجرای دائمی) **PM2** یا **Docker**

---

## ⚡ راه‌اندازی سریع (Local)

```bash
# ۱) کلون کردن مخزن
git clone https://github.com/nauseaTT/dare-or-truth-telegram-bot.git
cd dare-or-truth-telegram-bot

# ۲) ساخت محیط مجازی (توصیه‌شده)
python3 -m venv .venv
source .venv/bin/activate        # در ویندوز: .venv\Scripts\activate

# ۳) نصب وابستگی‌ها
pip install -r requirements.txt

# ۴) ساخت فایل تنظیمات و وارد کردن توکن
cp .env.example .env
nano .env                        # مقادیر را پر کنید (جزئیات پایین)

# ۵) اجرا
python3 main.py
```

> نخستین اجرا دیتابیس `bot/data/bot.db` را می‌سازد و سوالات اولیه را درج می‌کند.

---

## ⚙️ پیکربندی متغیرهای محیطی

فایل `.env.example` را به `.env` کپی کرده و مقادیر زیر را پر کنید:

| متغیر | توضیح | نمونه |
|-------|-------|-------|
| `BOT_TOKEN` | توکن ربات از @BotFather | `123456789:AA...` |
| `ADMIN_IDS` | آیدی عددی ادمین‌ها (با کاما جدا کنید) | `111111111,222222222` |
| `BOT_USERNAME` | یوزرنیم ربات بدون `@` (برای رفرال و اینلاین) | `my_awesome_bot` |
| `BOT_NAME` | نام نمایشی ربات | `جرأت یا حقیقت` |
| `DEMO_MODE` | پر کردن خودکار دیتابیس با دادهٔ دمو | `false` |

> ⚠️ برای فعال‌سازی **حالت اینلاین** (بازی با دوستان)، در BotFather دستور `/setinline` را اجرا کرده و حالت اینلاین ربات را روشن کنید.
>
> 🔐 **هرگز فایل `.env` واقعی را کامیت نکنید.** این فایل در `.gitignore` قرار دارد.

---

## 🚀 راهنمای کامل دیپلوی

پروژه از نوع **Long Polling** است و نیازی به دامنه، SSL یا وبهوک ندارد؛ فقط به یک سرور با دسترسی اینترنت خروجی نیاز دارید. در ادامه چهار روش رایج آمده است.

### پیش‌نیاز مشترک روی سرور (Ubuntu/Debian)

```bash
sudo apt update && sudo apt install -y python3 python3-pip python3-venv git
git clone https://github.com/nauseaTT/dare-or-truth-telegram-bot.git
cd dare-or-truth-telegram-bot
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env && nano .env     # توکن و تنظیمات را وارد کنید
```

---

### روش ۱: اجرا با PM2 (توصیه‌شده)

[PM2](https://pm2.keymetrics.io/) پروسه را زنده نگه می‌دارد، در کرش‌ها ری‌استارت می‌کند و لاگ‌ها را مدیریت می‌کند. فایل `ecosystem.config.cjs` از پیش آماده است.

```bash
# نصب PM2 (نیازمند Node.js)
sudo apt install -y nodejs npm
sudo npm install -g pm2

# اجرا
pm2 start ecosystem.config.cjs

# مشاهدهٔ وضعیت و لاگ
pm2 status
pm2 logs tg-bot --nostream

# اجرای خودکار پس از ریبوت سرور
pm2 startup        # دستور خروجی را کپی و اجرا کنید
pm2 save
```

> نکته: اگر از venv استفاده می‌کنید، در `ecosystem.config.cjs` مقدار `interpreter` را به مسیر پایتون venv تغییر دهید، مثلاً `./.venv/bin/python3`.

مدیریت:
```bash
pm2 restart tg-bot     # ری‌استارت
pm2 stop tg-bot        # توقف
pm2 delete tg-bot      # حذف از لیست
```

---

### روش ۲: اجرا با systemd

مناسب برای سرورهایی که نمی‌خواهید Node.js نصب کنید.

یک فایل سرویس بسازید:
```bash
sudo nano /etc/systemd/system/dare-truth-bot.service
```

محتوای زیر را قرار دهید (مسیرها و کاربر را متناسب با سرور خود تنظیم کنید):
```ini
[Unit]
Description=Dare or Truth Telegram Bot
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/dare-or-truth-telegram-bot
ExecStart=/opt/dare-or-truth-telegram-bot/.venv/bin/python3 main.py
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
```

فعال‌سازی و اجرا:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now dare-truth-bot
sudo systemctl status dare-truth-bot
journalctl -u dare-truth-bot -f        # مشاهدهٔ لاگ زنده
```

---

### روش ۳: اجرا با Docker

اگر فایل‌های Docker زیر را در ریشهٔ پروژه بسازید می‌توانید ربات را در کانتینر اجرا کنید.

`Dockerfile`:
```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python3", "main.py"]
```

`docker-compose.yml`:
```yaml
services:
  bot:
    build: .
    restart: unless-stopped
    env_file: .env
    volumes:
      - ./bot/data:/app/bot/data   # نگهداری دائمی دیتابیس
```

اجرا:
```bash
docker compose up -d --build
docker compose logs -f
```

---

### روش ۴: اجرای ساده با screen یا nohup

برای تست سریع (نه برای محیط عملیاتی):
```bash
# با screen
screen -S bot
python3 main.py
# برای خروج بدون توقف: Ctrl+A سپس D

# یا با nohup
nohup python3 main.py > bot.log 2>&1 &
```

---

## 🗄️ ساختار دیتابیس

| جدول | توضیح |
|------|-------|
| `users` | اطلاعات شخصی، سکه، امتیاز، وضعیت چت، آخرین فعالیت، بیو، عکس، حالت بی‌صدا |
| `queue` | فیلترهای سرچ پیشرفته در صف |
| `rooms` | اتاق‌های چت ناشناس دو نفره |
| `inline_games` | وضعیت و نوبت بازی اینلاین |
| `questions` | بانک سوالات (دستهٔ عادی/+18، متن، وضعیت تایید) |
| `settings` | تنظیمات قابل ویرایش از پنل ادمین |
| `likes` | ثبت لایک‌ها |
| `friends` | روابط دوستی |
| `game_history` | تاریخچهٔ بازی‌های هر کاربر |
| `blocks` | لیست کاربران بلاک‌شده |

دیتابیس در حالت **WAL** با `busy_timeout` و ۱۱ ایندکس روی ستون‌های پرکاربرد اجرا می‌شود تا خواندن/نوشتن همزمان و کوئری‌های تصادفی سریع باشند.

---

## 🛡️ پنل مدیریت (`/admin`)

- **📊 آمار جامع**: کل کاربران، ثبت‌نام‌شده، کاربران امروز، تفکیک جنسیت، آنلاین، اتاق‌های فعال، صف، سکه در گردش.
- **📢 ارسال / 📬 فوروارد همگانی**: به همهٔ کاربران.
- **✉️ پیام مستقیم به کاربر**: با آیدی عددی.
- **👥 مدیریت کاربر**: جستجو، بلاک/آنبلاک، شارژ سکه.
- **❓ تایید سوالات**: بررسی و تایید/رد سوالات ثبت‌شده + پاداش سکه.
- **➕ افزودن سوال**: نوع (جرأت/حقیقت) → دسته (عادی/+18) → متن.
- **🔒 جوین اجباری پیشرفته**: افزودن کانال با ریپلای/فوروارد، آیدی عددی یا یوزرنیم؛ فعال/غیرفعال‌سازی قفل عضویت.
- **💰 تنظیمات قیمت** و **⚙️ تنظیمات عمومی** (متن خوش‌آمد، پشتیبانی، پاداش‌ها).

---

## 🔒 امنیت

- تمام مقادیر حساس (توکن، آیدی ادمین) فقط از فایل `.env` خوانده می‌شوند و **هرگز در کد hardcode نیستند**.
- فایل‌های `.env`، دیتابیس (`*.db`)، لاگ‌ها و کش پایتون در `.gitignore` قرار دارند و در مخزن عمومی منتشر نمی‌شوند.
- اگر توکن شما جایی لو رفت، فوراً در @BotFather با دستور `/revoke` آن را باطل و توکن جدید بگیرید.

---

## 🧯 عیب‌یابی (Troubleshooting)

| مشکل | راه‌حل |
|------|--------|
| `❌ توکن ربات تنظیم نشده` | مطمئن شوید فایل `.env` ساخته شده و `BOT_TOKEN` مقدار دارد. |
| ربات به پیام‌ها پاسخ نمی‌دهد | بررسی کنید فقط **یک نمونه** از ربات در حال اجرا باشد (polling فقط یک نمونه). |
| بازی اینلاین کار نمی‌کند | در @BotFather دستور `/setinline` را اجرا و حالت اینلاین را روشن کنید. |
| خطای قفل دیتابیس | مطمئن شوید چند نمونه هم‌زمان اجرا نشده؛ حالت WAL از پیش فعال است. |
| پنل ادمین باز نمی‌شود | آیدی عددی شما باید در `ADMIN_IDS` باشد. |

اجرای تست‌های منطقی:
```bash
python3 tests_changes.py
```

---

## 🤝 مشارکت

Pull Request و Issue خوش‌آمد است. پیش از ارسال:
1. مخزن را Fork و یک شاخهٔ جدید بسازید.
2. تغییرات را با پیام واضح کامیت کنید.
3. مطمئن شوید هیچ فایل حساسی (`.env`، دیتابیس، لاگ) کامیت نشده باشد.
4. Pull Request بسازید.

---

## 📄 لایسنس

این پروژه تحت لایسنس **MIT** منتشر شده است. برای جزئیات فایل [`LICENSE`](LICENSE) را ببینید.

---

<div align="center">

**ساخته‌شده با ❤️ توسط [nauseatt](https://github.com/nauseaTT)**

اگر این پروژه برایتان مفید بود، یک ⭐ فراموش نشود!

</div>
