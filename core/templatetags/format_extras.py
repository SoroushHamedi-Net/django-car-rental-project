from decimal import Decimal, InvalidOperation
import re
from django import template
from core.jalali import (
    format_jalali_date,
    format_jalali_datetime,
    format_jalali_long,
    format_toman_persian,
    to_persian_digits,
)

register = template.Library()


@register.filter(name='toman')
def format_toman(value):
    """فرمت سرور‌ساید مبلغ تومانی با ارقام فارسی و جداکننده ٬."""
    if value is None or value == '':
        return '۰'
    try:
        return format_toman_persian(value)
    except (InvalidOperation, ValueError, TypeError):
        return to_persian_digits(str(value))


@register.filter(name='fa_digits')
def fa_digits(value):
    """تبدیل ارقام عدد یا متن به ارقام فارسی (مانند سال ساخت یا ظرفیت)."""
    if value is None:
        return ''
    return to_persian_digits(value)


@register.filter(name='jalali')
def jalali_date(value):
    """نمایش تاریخ میلادی به‌صورت تاریخ شمسی با ارقام فارسی."""
    return format_jalali_date(value, persian_digits=True)


@register.filter(name='jalali_dt')
def jalali_datetime(value):
    """نمایش تاریخ و ساعت به وقت تهران در تقویم شمسی با ارقام فارسی."""
    return format_jalali_datetime(value, persian_digits=True)


@register.filter(name='jalali_long')
def jalali_long(value):
    """نمایش متنی تاریخ جلالی با نام ماه فارسی."""
    return format_jalali_long(value, persian_digits=True)


@register.filter(name='split_features')
def split_features(value, limit=3):
    """
    تجزیه ایمن لیست امکانات بدون شکستن عبارت‌های دارای خط تیره داخلی (مثل دو-دیفرانسیل یا Wi-Fi).
    اولویت با خط جدید و ویرگول فارسی/انگلیسی و نقطه جداکننده است.
    """
    if not value:
        return []
    raw = str(value).strip()
    if not raw:
        return []
    parts = [p.strip() for p in re.split(r'[\n\r،,•|]+', raw) if p.strip()]
    if limit:
        try:
            lim = int(limit)
            return parts[:lim]
        except (TypeError, ValueError):
            pass
    return parts
