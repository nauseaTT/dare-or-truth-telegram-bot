// پیکربندی PM2 برای اجرای دائمی ربات تلگرام (Polling)
// نکته: قبل از اجرا حتماً فایل .env را با مقدار BOT_TOKEN واقعی بسازید.
//        cp .env.example .env  &&  ویرایش .env
// اجرا:  pm2 start ecosystem.config.cjs
module.exports = {
  apps: [
    {
      name: 'tg-bot',
      script: 'main.py',
      interpreter: 'python3',
      cwd: __dirname,
      instances: 1,            // ربات polling فقط باید یک نمونه داشته باشد
      autorestart: true,
      watch: false,            // مانیتورینگ فایل خاموش (برای جلوگیری از ری‌استارت مکرر)
      max_restarts: 10,
      env: {
        PYTHONUNBUFFERED: '1', // نمایش آنی لاگ‌ها
      },
    },
  ],
};
