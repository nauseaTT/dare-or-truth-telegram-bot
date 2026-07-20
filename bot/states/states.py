"""
تعریف State‌های ماشین وضعیت (FSM)
==================================
از StatesGroup برای مدیریت مراحل چندمرحله‌ای (ثبت‌نام، ویرایش پروفایل، چت پیشرفته و...) استفاده می‌شود.

Developed by nauseatt
"""

from aiogram.fsm.state import State, StatesGroup


class Registration(StatesGroup):
    """مراحل ثبت‌نام کاربر جدید."""
    name = State()       # دریافت نام
    gender = State()     # دریافت جنسیت
    age = State()        # دریافت سن


class EditProfile(StatesGroup):
    """مراحل ویرایش پروفایل."""
    name = State()
    age = State()
    gender = State()
    bio = State()
    photo = State()


class AdvancedChat(StatesGroup):
    """مراحل تنظیم فیلترهای چت پیشرفته."""
    target_gender = State()   # انتخاب جنسیت هدف
    min_age = State()         # انتخاب حداقل سن
    max_age = State()         # انتخاب حداکثر سن
    last_seen = State()       # انتخاب فیلتر آخرین حضور
    order_by = State()        # انتخاب اولویت ترتیب نمایش
    browsing = State()        # مرور لیست کاربران


class SubmitQuestion(StatesGroup):
    """ثبت سوال جرأت/حقیقت توسط کاربر."""
    q_type = State()      # نوع: جرأت یا حقیقت
    category = State()    # دسته: عادی یا +18
    text = State()        # متن سوال


class AdminStates(StatesGroup):
    """State‌های پنل مدیریت."""
    broadcast = State()         # ارسال همگانی (کپی)
    forward_broadcast = State() # فوروارد همگانی
    set_sponsor = State()       # تنظیم کانال اسپانسر (یوزرنیم)
    add_sponsor_fwd = State()   # افزودن کانال با ریپلای/فوروارد یا آیدی عددی
    set_price = State()         # تنظیم قیمت
    manage_user_id = State()    # دریافت آیدی کاربر برای مدیریت
    change_coins = State()      # تغییر سکه کاربر
    set_welcome = State()       # ویرایش متن خوش‌آمدگویی (سازگاری قدیمی)
    set_welcome_media = State() # دریافت رسانهٔ خوش‌آمد (عکس/ویدیو/ویس/...)
    set_welcome_caption = State()  # ویرایش کپشن/متن پیام خوش‌آمد
    set_welcome_buttons = State()  # ویرایش دکمه‌های شیشه‌ای دلخواه
    set_support = State()        # ویرایش یوزرنیم پشتیبانی
    set_daily = State()         # ویرایش پاداش روزانه
    set_referral = State()      # ویرایش پاداش دعوت
    set_question_reward = State()  # ویرایش پاداش ثبت سوال
    set_star_shop = State()        # ویرایش لینک سایت تهیهٔ استارز
    add_question_text = State() # متن سوال جدید (افزودن توسط ادمین)
    direct_message_id = State() # دریافت آیدی برای پیام مستقیم به کاربر
    direct_message_text = State()  # متن پیام مستقیم
