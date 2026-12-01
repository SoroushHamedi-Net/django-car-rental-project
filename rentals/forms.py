from django import forms
from django.utils import timezone
from .models import (
    MAX_ADVANCE_DAYS,
    MAX_PENDING_PER_USER,
    MAX_RENTAL_DAYS,
    RentalContract,
)


class RentalRequestForm(forms.ModelForm):
    """
    فرم ثبت درخواست اجاره خودرو توسط مشتری با تعیین تاریخ‌های شروع و پایان.
    """
    class Meta:
        model = RentalContract
        fields = ['start_date', 'end_date']
        widgets = {
            'start_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'end_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }
        labels = {
            'start_date': 'تاریخ شروع اجاره (تحویل)',
            'end_date': 'تاریخ پایان اجاره (عودت)',
        }

    def __init__(self, *args, car=None, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.car = car
        self.user = user
        if car:
            self.instance.car = car

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        today = timezone.localdate()

        if start_date:
            if start_date < today:
                self.add_error('start_date', 'تاریخ شروع نمی‌تواند در گذشته باشد.')
            elif (start_date - today).days > MAX_ADVANCE_DAYS:
                self.add_error(
                    'start_date',
                    f'رزرو خودرو حداکثر تا {MAX_ADVANCE_DAYS} روز آینده امکان‌پذیر است.'
                )

        if start_date and end_date:
            if end_date <= start_date:
                self.add_error('end_date', 'تاریخ پایان اجاره باید حداقل یک روز بعد از تاریخ شروع باشد.')
            elif (end_date - start_date).days > MAX_RENTAL_DAYS:
                self.add_error(
                    'end_date',
                    f'حداکثر مدت مجاز هر قرارداد اجاره {MAX_RENTAL_DAYS} روز است.'
                )

            if self.user and getattr(self.user, 'is_authenticated', False):
                pending_qs = RentalContract.objects.filter(customer=self.user, status='PENDING')
                if self.instance.pk:
                    pending_qs = pending_qs.exclude(pk=self.instance.pk)
                if pending_qs.count() >= MAX_PENDING_PER_USER:
                    raise forms.ValidationError(
                        f'شما حداکثر مجاز به داشتن {MAX_PENDING_PER_USER} درخواست همزمان در انتظار بررسی هستید. لطفاً پس از تعیین تکلیف درخواست‌های قبلی اقدام نمایید.'
                    )

            if self.car:
                if self.car.status == 'MAINTENANCE':
                    raise forms.ValidationError(
                        'این خودرو در حال حاضر در دست تعمیر است و امکان ثبت درخواست برای آن وجود ندارد.'
                    )
                if RentalContract.objects.overlapping_for_car(
                    self.car, start_date, end_date, exclude_pk=self.instance.pk
                ).exists():
                    raise forms.ValidationError(
                        'این خودرو در بازه زمانی انتخابی قبلاً رزرو شده است یا در حال بررسی می‌باشد. لطفاً تاریخ دیگری انتخاب کنید.'
                    )

        return cleaned_data


class ManagerDecisionForm(forms.ModelForm):
    """
    فرم تصمیم‌گیری مدیر پیرامون تایید یا رد قرارداد اجاره همراه با یادداشت مدیریتی.
    """
    STATUS_CHOICES = (
        ('APPROVED', 'تأیید درخواست و فعال‌سازی قرارداد'),
        ('REJECTED', 'رد درخواست اجاره'),
    )

    status = forms.ChoiceField(
        choices=STATUS_CHOICES,
        label='تصمیم مدیر',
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
                    'placeholder': 'علت تایید یا رد، دستورالعمل‌های تحویل، یا توضیحات برای مشتری...'
                }
            ),
        }
        labels = {
            'status': 'وضعیت جدید',
            'manager_note': 'یادداشت و توضیحات مدیر',
        }


class ManagerReturnForm(forms.Form):
    """
    فرم ثبت بازگشت خودرو و نتیجه بازرسی فنی/ظاهری توسط مدیر پس از پایان اجاره.
    """
    INSPECTION_CHOICES = (
        ('AVAILABLE', 'سالم — بازگشت به ناوگان'),
        ('MAINTENANCE', 'نیاز به سرویس/تعمیرگاه'),
    )

    car_status = forms.ChoiceField(
        choices=INSPECTION_CHOICES,
        initial='AVAILABLE',
        label='نتیجه بازرسی فنی و وضعیت خودرو',
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    manager_note = forms.CharField(
        required=False,
        label='گزارش بازرسی و تحویل خودرو',
        widget=forms.Textarea(
            attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'وضعیت بدنه، کارکرد کیلومتر، باک سوخت یا توضیحات ارجاع به تعمیرگاه (اختیاری)...'
            }
        )
    )
