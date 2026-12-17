from datetime import timedelta
from django import forms
from django.utils import timezone
from core.jalali import JalaliDateField, JalaliDateInput
from .models import (
    MAX_ADVANCE_DAYS,
    MAX_PENDING_PER_USER,
    MAX_RENTAL_DAYS,
    RentalContract,
)
from .services import (
    check_car_availability,
    get_allowed_max_start_date,
    validate_customer_pending_quota,
)


class RentalRequestForm(forms.ModelForm):
    """
    فرم ثبت درخواست اجاره خودرو توسط مشتری با قواعد مشترک تاریخ و محدودیت‌های سامانه.
    """
    expected_daily_rate = forms.DecimalField(
        required=False,
        widget=forms.HiddenInput(),
    )
    quote_token = forms.CharField(
        required=False,
        max_length=256,
        widget=forms.HiddenInput(),
    )
    confirm_price_change = forms.BooleanField(
        required=False,
        label='نرخ روزانه، بازه زمانی و مبلغ کل پیش‌فاکتور را بررسی و تأیید می‌کنم',
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
    )
    submission_token = forms.CharField(
        required=False,
        max_length=64,
        widget=forms.HiddenInput(),
    )
    start_date = JalaliDateField(
        required=True,
        label='تاریخ شروع اجاره (تحویل - شمسی)',
        widget=JalaliDateInput(attrs={'placeholder': '۱۴۰۵/۱۰/۰۱'}),
    )
    end_date = JalaliDateField(
        required=True,
        label='تاریخ پایان اجاره (عودت - شمسی)',
        widget=JalaliDateInput(attrs={'placeholder': '۱۴۰۵/۱۰/۰۴'}),
    )

    class Meta:
        model = RentalContract
        fields = ['start_date', 'end_date']

    def __init__(self, *args, car=None, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.car = car
        self.user = user
        today = timezone.localdate()
        max_start = get_allowed_max_start_date(today)
        self.fields['start_date'].widget.attrs['data-min-gregorian'] = today.isoformat()
        self.fields['start_date'].widget.attrs['data-max-gregorian'] = max_start.isoformat()
        self.fields['end_date'].widget.attrs['data-min-gregorian'] = (today + timedelta(days=1)).isoformat()
        self.fields['end_date'].widget.attrs['data-max-gregorian'] = (max_start + timedelta(days=MAX_RENTAL_DAYS)).isoformat()
        if car:
            self.instance.car = car
            self.fields['expected_daily_rate'].initial = car.daily_price

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        today = timezone.localdate()

        if self.car:
            avail = check_car_availability(
                self.car,
                start_date,
                end_date,
                exclude_pk=self.instance.pk,
                today=today,
            )
            if not avail.available and (start_date or end_date):
                if avail.field_errors:
                    for field, msg in avail.field_errors.items():
                        self.add_error(field, msg)
                elif avail.error_code != 'MISSING_DATES':
                    raise forms.ValidationError(avail.message)
        elif start_date or end_date:
            from .services import validate_rental_dates
            for field, msg in validate_rental_dates(start_date, end_date, today=today).items():
                self.add_error(field, msg)

        if start_date and end_date and not self.errors:
            if self.user and getattr(self.user, 'is_authenticated', False):
                validate_customer_pending_quota(
                    self.user,
                    today=today,
                    exclude_pk=self.instance.pk,
                )

        return cleaned_data

    def _post_clean(self):
        # اگر فرم در clean() خطا گرفته باشد، اجرای دوباره instance.clean() باعث تکرار پیام خطا می‌شود
        # (در مسیر ثبت نهایی، create_rental_request همیشه تمام قواعد را زیر قفل دوباره اجرا می‌کند).
        if self.errors:
            return
        super()._post_clean()


class ManagerDecisionForm(forms.ModelForm):
    """
    فرم تصمیم‌گیری صریح مدیر پیرامون تأیید یا رد قرارداد اجاره همراه با یادداشت مدیریتی.
    حالت اولیه خنثی است تا تأیید تصادفی رخ ندهد.
    """
    STATUS_CHOICES = (
        ('', '— انتخاب تصمیم مدیر —'),
        ('APPROVED', 'تأیید درخواست و فعال‌سازی قرارداد'),
        ('REJECTED', 'رد درخواست اجاره'),
    )

    status = forms.ChoiceField(
        choices=STATUS_CHOICES,
        required=True,
        initial='',
        label='تصمیم مدیر',
        error_messages={'required': 'لطفاً یکی از گزینه‌های تأیید یا رد را به‌صورت صریح انتخاب کنید.'},
        widget=forms.Select(attrs={'class': 'form-select'})
    )

    class Meta:
        model = RentalContract
        fields = ['status', 'manager_note']
        widgets = {
            'manager_note': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 4,
                    'placeholder': 'علت رد (پیشنهادی)، دستورالعمل تحویل، یا توضیحات برای مشتری...'
                }
            ),
        }
        labels = {
            'status': 'وضعیت جدید',
            'manager_note': 'یادداشت و توضیحات مدیر (قابل مشاهده برای مشتری)',
        }


class ManagerReturnForm(forms.Form):
    """
    فرم ثبت بازگشت واقعی خودرو و نتیجه بررسی وضعیت آن توسط مدیر.
    """
    INSPECTION_CHOICES = (
        ('', '— انتخاب وضعیت خودرو پس از بازگشت —'),
        ('AVAILABLE', 'سالم — بازگشت به ناوگان'),
        ('MAINTENANCE', 'نیاز به سرویس/تعمیرگاه'),
    )

    car_status = forms.ChoiceField(
        choices=INSPECTION_CHOICES,
        required=True,
        initial='',
        label='نتیجه بررسی و وضعیت خودرو',
        error_messages={'required': 'لطفاً وضعیت خودرو پس از بازگشت را انتخاب کنید.'},
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    manager_note = forms.CharField(
        required=False,
        label='گزارش بازگشت و توضیحات (قابل مشاهده برای مشتری)',
        widget=forms.Textarea(
            attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'وضعیت ظاهری/فنی یا دلیل ارجاع به تعمیرگاه (اختیاری)...'
            }
        )
    )
