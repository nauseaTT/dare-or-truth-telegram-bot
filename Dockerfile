# ربات تلگرام جرأت یا حقیقت — ایمیج Docker
FROM python:3.12-slim

# جلوگیری از بافر شدن لاگ‌ها
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# نصب وابستگی‌ها (لایهٔ جدا برای کش بهتر)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# کپی سورس پروژه
COPY . .

# اجرای ربات (Long Polling)
CMD ["python3", "main.py"]
