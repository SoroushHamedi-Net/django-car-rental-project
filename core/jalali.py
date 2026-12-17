import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import jdatetime
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

_ASCII_DIGIT_TABLE = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789')
_PERSIAN_DIGIT_TABLE = str.maketrans('0123456789٠١٢٣٤٥٦٧٨٩', '۰۱۲۳۴۵۶۷۸۹۰۱۲۳۴۵۶۷۸۹')

PERSIAN_THOUSANDS_SEP = '٬'

JALALI_MONTH_NAMES = (
    'فروردین',
    'اردیبهشت',
    'خرداد',
    'تیر',
    'مرداد',
    'شهریور',
    'مهر',
    'آبان',
    'آذر',
    'دی',
    'بهمن',
    'اسفند',
)

_DATE_STR_RE = re.compile(r'^(\d{4})[/-](\d{1,2})[/-](\d{1,2})$')


def to_ascii_digits(value):
    """تبدیل ارقام فارسی و عربی به ارقام ASCII (بدون تغییر سایر کاراکترها)."""
    if value is None:
        return ''
    return str(value).translate(_ASCII_DIGIT_TABLE)


def to_persian_digits(value):
    """تبدیل ارقام انگلیسی/عربی به ارقام فارسی برای نمایش به کاربر."""
    if value is None:
        return ''
    return str(value).translate(_PERSIAN_DIGIT_TABLE)


def format_persian_number(value, *, grouping=False):
    """قالب‌بندی عدد به ارقام فارسی همراه با جداکننده هزارگان استاندارد فارسی (٬)."""
    if value is None or value == '':
        return '۰'
    try:
        dec = Decimal(str(value))
        if grouping:
            num = int(dec.to_integral_value())
            formatted = f'{num:,}'.replace(',', PERSIAN_THOUSANDS_SEP)
            return to_persian_digits(formatted)
        if dec == dec.to_integral_value():
            return to_persian_digits(str(int(dec)))
        return to_persian_digits(str(dec))
    except (InvalidOperation, ValueError, TypeError):
        return to_persian_digits(str(value))


def format_toman_persian(value):
    """قالب‌بندی مبلغ تومانی با ارقام فارسی و جداکننده ٬."""
    return format_persian_number(value, grouping=True)


def gregorian_to_jalali(value):
    """تبدیل تاریخ/زمان میلادی به تاریخ شمسی (jdatetime.date) بر اساس منطقه زمانی Asia/Tehran."""
    if not value:
        return None
    if isinstance(value, datetime):
        if timezone.is_aware(value):
            value = timezone.localtime(value)
        value = value.date()
    if isinstance(value, jdatetime.date):
        return value
    if isinstance(value, date):
        return jdatetime.date.fromgregorian(date=value)
    return None


def format_jalali_date(value, *, persian_digits=True, sep='/'):
    """نمایش تاریخ میلادی ذخیره‌شده به‌صورت تاریخ جلالی YYYY/MM/DD."""
    if not value:
        return ''
    if isinstance(value, str):
        try:
            value = parse_rental_date_input(value, allow_gregorian=True)
        except ValueError:
            return to_persian_digits(value) if persian_digits else value
    j_date = gregorian_to_jalali(value)
    if j_date is None:
        return ''
    out = f'{j_date.year:04d}{sep}{j_date.month:02d}{sep}{j_date.day:02d}'
    return to_persian_digits(out) if persian_digits else out


def format_jalali_datetime(value, *, persian_digits=True):
    """نمایش تاریخ و ساعت محلی Asia/Tehran به‌صورت جلالی خوانا."""
    if not value:
        return ''
    if isinstance(value, datetime):
        dt = timezone.localtime(value) if timezone.is_aware(value) else value
        j_dt = jdatetime.datetime.fromgregorian(datetime=dt)
        out = f'{j_dt.year:04d}/{j_dt.month:02d}/{j_dt.day:02d} - {j_dt.hour:02d}:{j_dt.minute:02d}'
        return to_persian_digits(out) if persian_digits else out
    return format_jalali_date(value, persian_digits=persian_digits)


def format_jalali_long(value, *, persian_digits=True):
    """نمایش متنی تاریخ جلالی، مانند «۲۵ آذر ۱۴۰۵»."""
    j_date = gregorian_to_jalali(value)
    if j_date is None:
        return ''
    month_name = JALALI_MONTH_NAMES[j_date.month - 1]
    out = f'{j_date.day} {month_name} {j_date.year}'
    return to_persian_digits(out) if persian_digits else out


def parse_rental_date_input(raw_value, *, allow_gregorian=True):
    """
    تبدیل قطعی ورودی تاریخ جلالی (یا ایزو میلادی در صورت allow_gregorian=True) به datetime.date میلادی.
    طول ماه‌های شمسی، سال‌های کبیسه و رفتار اسفند توسط jdatetime اعتبارسنجی می‌شوند.
    """
    if raw_value is None:
        raise ValueError('تاریخ خالی است.')
    if isinstance(raw_value, datetime):
        return raw_value.date()
    if isinstance(raw_value, date):
        return raw_value

    cleaned = to_ascii_digits(raw_value).strip()
    if not cleaned:
        raise ValueError('تاریخ خالی است.')

    match = _DATE_STR_RE.fullmatch(cleaned)
    if not match:
        raise ValueError('فرمت تاریخ معتبر نیست.')

    year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))

    if 1200 <= year <= 1600:
        # تاریخ جلالی -> تبدیل قطعی به تاریخ میلادی استاندارد
        return jdatetime.date(year, month, day).togregorian()

    if allow_gregorian and 1900 <= year <= 2200:
        return date(year, month, day)

    raise ValueError('سال تاریخ خارج از محدوده مجاز است.')


class JalaliDateInput(forms.TextInput):
    """ویجت فرم ورودی تاریخ شمسی با پشتیبانی از تقویم محلی RTL و صفحه‌کلید."""

    def __init__(self, attrs=None):
        default_attrs = {
            'class': 'form-control jalali-date-input tabular-nums',
            'dir': 'ltr',
            'autocomplete': 'off',
            'inputmode': 'numeric',
            'placeholder': '۱۴۰۵/۱۰/۰۱',
            'data-jalali-picker': '1',
        }
        if attrs:
            default_attrs.update(attrs)
        super().__init__(attrs=default_attrs)

    def format_value(self, value):
        if value is None or value == '':
            return ''
        if isinstance(value, (date, datetime)):
            return format_jalali_date(value, persian_digits=True)
        raw = str(value).strip()
        if not raw:
            return ''
        try:
            parsed = parse_rental_date_input(raw, allow_gregorian=True)
            return format_jalali_date(parsed, persian_digits=True)
        except ValueError:
            return to_persian_digits(raw)

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        greg_iso = ''
        if isinstance(value, (date, datetime)):
            d = value.date() if isinstance(value, datetime) else value
            greg_iso = d.isoformat()
        elif value:
            try:
                greg_iso = parse_rental_date_input(value, allow_gregorian=True).isoformat()
            except ValueError:
                greg_iso = ''
        context['widget']['attrs']['data-gregorian-value'] = greg_iso
        return context


class JalaliDateField(forms.Field):
    """فیلد فرم جنگو که تاریخ شمسی را می‌پذیرد و خروجی datetime.date میلادی تحویل می‌دهد."""

    widget = JalaliDateInput
    default_error_messages = {
        'required': 'وارد کردن این تاریخ الزامی است.',
        'invalid': 'تاریخ واردشده در تقویم شمسی معتبر نیست (قالب صحیح: ۱۴۰۵/۱۰/۰۱).',
    }

    def __init__(self, *, allow_gregorian=True, **kwargs):
        self.allow_gregorian = allow_gregorian
        super().__init__(**kwargs)

    def to_python(self, value):
        if value in self.empty_values:
            return None
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        try:
            return parse_rental_date_input(value, allow_gregorian=self.allow_gregorian)
        except ValueError:
            raise ValidationError(self.error_messages['invalid'], code='invalid')


class PersianIntegerField(forms.IntegerField):
    """فیلد عدد صحیح با پشتیبانی از ارقام فارسی/عربی و حذف جداکننده هزارگان."""

    def to_python(self, value):
        if isinstance(value, str):
            value = to_ascii_digits(value).replace(',', '').replace(PERSIAN_THOUSANDS_SEP, '').strip()
        return super().to_python(value)


class PersianDecimalField(forms.DecimalField):
    """فیلد عدد اعشاری/تومانی با پشتیبانی از ارقام فارسی/عربی و حذف جداکننده هزارگان."""

    def to_python(self, value):
        if isinstance(value, str):
            value = to_ascii_digits(value).replace(',', '').replace(PERSIAN_THOUSANDS_SEP, '').strip()
        return super().to_python(value)
