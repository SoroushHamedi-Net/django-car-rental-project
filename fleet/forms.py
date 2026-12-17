from datetime import timedelta
from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from core.jalali import (
    JalaliDateField,
    JalaliDateInput,
    PersianDecimalField,
    PersianIntegerField,
    to_persian_digits,
)
from rentals.services import (
    MAX_RENTAL_DAYS,
    get_allowed_max_start_date,
    validate_car_status_transition,
    validate_rental_dates,
)
from .models import Car, CarBrand, MIN_CAR_YEAR


def _validate_car_status_transition(car, new_status):
    """تفویض قاعده تغییر وضعیت خودرو به منطق مشترک دامنه."""
    validate_car_status_transition(car, new_status)


class CarForm(forms.ModelForm):
    """
    فرم ثبت و ویرایش خودرو برای مدیر سامانه / ناوگان.
    """
    record_version = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    confirm_conflict_overwrite = forms.BooleanField(
        required=False,
        label='تغییرات جدید سامانه را بررسی کردم و با مسئولیت خود ثبت مجدد انجام می‌دهم',
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
    )

    year = PersianIntegerField(
        label='سال ساخت (میلادی)',
        widget=forms.TextInput(attrs={'class': 'form-control tabular-nums', 'placeholder': 'مثال: ۲۰۲۳', 'inputmode': 'numeric', 'dir': 'ltr'}),
    )
    daily_price = PersianDecimalField(
        max_digits=12,
        decimal_places=0,
        label='قیمت اجاره روزانه (تومان)',
        widget=forms.TextInput(attrs={'class': 'form-control tabular-nums', 'placeholder': 'نرخ به تومان', 'inputmode': 'numeric', 'dir': 'ltr'}),
    )
    capacity = PersianIntegerField(
        label='ظرفیت سرنشین (نفر)',
        widget=forms.TextInput(attrs={'class': 'form-control tabular-nums', 'placeholder': 'مثال: ۵', 'inputmode': 'numeric', 'dir': 'ltr'}),
    )

    pickup_address = forms.CharField(
        max_length=255,
        required=True,
        label='آدرس محل تحویل',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'آدرس کامل دفتر یا پارکینگ تحویل'}),
    )

    def __init__(self, *args, require_version=False, **kwargs):
        self.require_version = require_version
        self.version_conflict = False
        self.conflict_snapshot = None
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self._loaded_version = self.instance.version
            self.fields['record_version'].initial = self.instance.version
        else:
            self._loaded_version = None

    @staticmethod
    def _build_conflict_snapshot(car):
        return {
            'version': car.version,
            'brand_name': car.brand.name if car.brand_id else '',
            'model_name': car.model_name,
            'year': car.year,
            'daily_price': car.daily_price,
            'capacity': car.capacity,
            'status': car.status,
            'status_display': car.get_status_display(),
            'pickup_address': car.pickup_address,
            'features': car.features,
        }

    class Meta:
        model = Car
        fields = [
            'brand',
            'model_name',
            'year',
            'daily_price',
            'capacity',
            'features',
            'status',
            'pickup_address',
            'latitude',
            'longitude',
            'image',
        ]
        widgets = {
            'brand': forms.Select(attrs={'class': 'form-select'}),
            'model_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: سوناتا YF، کمری، ۲۰۶'}),
            'year': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'مثال: 2022', 'min': MIN_CAR_YEAR}),
            'daily_price': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'نرخ به تومان', 'min': 1}),
            'capacity': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 30}),
            'features': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 3,
                    'placeholder': 'مثال: گیربکس اتوماتیک، سانروف، دوربین عقب (موارد را با ویرگول فارسی «،» یا خط جدید جدا کنید)',
                }
            ),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'latitude': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any', 'placeholder': 'مثال: 35.6892 (اختیاری)', 'id': 'id_latitude', 'dir': 'ltr'}),
            'longitude': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any', 'placeholder': 'مثال: 51.3890 (اختیاری)', 'id': 'id_longitude', 'dir': 'ltr'}),
            'image': forms.FileInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'brand': 'برند سازنده',
            'model_name': 'مدل خودرو',
            'year': 'سال ساخت (میلادی)',
            'daily_price': 'قیمت اجاره روزانه (تومان)',
            'capacity': 'ظرفیت سرنشین (نفر)',
            'features': 'امکانات و آپشن‌ها',
            'status': 'وضعیت خودرو',
            'pickup_address': 'آدرس محل تحویل',
            'latitude': 'عرض جغرافیایی (Latitude)',
            'longitude': 'طول جغرافیایی (Longitude)',
            'image': 'تصویر شاخص خودرو',
        }

    def clean_year(self):
        year = self.cleaned_data.get('year')
        max_year = timezone.localdate().year + 1
        if year is not None and not (MIN_CAR_YEAR <= year <= max_year):
            raise ValidationError(
                f'سال ساخت باید به صورت میلادی بین {to_persian_digits(MIN_CAR_YEAR)} تا {to_persian_digits(max_year)} باشد.'
            )
        return year

    def clean_status(self):
        status = self.cleaned_data.get('status')
        if self.instance and self.instance.pk:
            prev_status = Car.objects.filter(pk=self.instance.pk).values_list('status', flat=True).first()
            if prev_status and prev_status == status:
                return status
        _validate_car_status_transition(self.instance, status)
        return status

    def save(self, commit=True):
        if not commit or not self.instance.pk:
            return super().save(commit=commit)

        with transaction.atomic():
            locked_car = Car.objects.select_for_update(of=('self',)).get(pk=self.instance.pk)
            submitted_ver = self.cleaned_data.get('record_version')
            if self.require_version and submitted_ver is None:
                raise ValidationError(
                    'شناسه نسخه ویرایش خودرو ارسال نشده است. لطفاً اطلاعات فعلی خودرو را بررسی و دوباره ثبت کنید.',
                    code='missing_version',
                )
            if submitted_ver is not None and submitted_ver != locked_car.version:
                raise ValidationError(
                    'اطلاعات این خودرو هم‌زمان تغییر کرده است. لطفاً مقادیر جدید را بررسی و دوباره ثبت کنید.',
                    code='stale_version',
                )
            if self._loaded_version is not None and submitted_ver is None and locked_car.version != self._loaded_version:
                raise ValidationError(
                    'اطلاعات این خودرو هم‌زمان تغییر کرده است. لطفاً مقادیر جدید را بررسی و دوباره ثبت کنید.',
                    code='stale_version',
                )
            new_status = self.cleaned_data.get('status', locked_car.status)
            if new_status != locked_car.status:
                _validate_car_status_transition(locked_car, new_status)
            self.instance.version = locked_car.version
            return super().save(commit=True)

    def clean_daily_price(self):
        price = self.cleaned_data.get('daily_price')
        if price is not None and price <= 0:
            raise ValidationError('قیمت اجاره روزانه باید بزرگ‌تر از صفر باشد.')
        return price

    def clean_capacity(self):
        capacity = self.cleaned_data.get('capacity')
        if capacity is not None and not (1 <= capacity <= 30):
            raise ValidationError('ظرفیت سرنشین باید بین ۱ تا ۳۰ نفر باشد.')
        return capacity

    def clean_latitude(self):
        lat = self.cleaned_data.get('latitude')
        if lat is not None and not (-90 <= lat <= 90):
            raise ValidationError('عرض جغرافیایی باید بین ۹۰- تا ۹۰+ باشد.')
        return lat

    def clean_longitude(self):
        lng = self.cleaned_data.get('longitude')
        if lng is not None and not (-180 <= lng <= 180):
            raise ValidationError('طول جغرافیایی باید بین ۱۸۰- تا ۱۸۰+ باشد.')
        return lng

    def clean(self):
        cleaned_data = super().clean()
        if self.instance and self.instance.pk:
            submitted_ver = cleaned_data.get('record_version')
            if self.require_version and submitted_ver is None:
                self.version_conflict = True
                self.conflict_snapshot = self._build_conflict_snapshot(self.instance)
                raise ValidationError(
                    'شناسه نسخه ویرایش خودرو ارسال نشده است. لطفاً اطلاعات فعلی خودرو را بررسی و دوباره ثبت کنید.',
                    code='missing_version',
                )
            if submitted_ver is not None and submitted_ver != self.instance.version:
                self.version_conflict = True
                self.conflict_snapshot = self._build_conflict_snapshot(self.instance)
                raise ValidationError(
                    f'اطلاعات این خودرو پس از بازکردن فرم توسط شما توسط مدیر یا عملیات دیگری تغییر کرده است '
                    f'(نسخه فعلی سامانه: {self.instance.version}). لطفاً مقادیر فعلی سامانه را در کادر زیر بررسی کنید.',
                    code='stale_version',
                )
            if self.data.get('conflict_pending') == '1' and not cleaned_data.get('confirm_conflict_overwrite'):
                self.version_conflict = True
                self.conflict_snapshot = self._build_conflict_snapshot(self.instance)
                self.add_error(
                    'confirm_conflict_overwrite',
                    'برای ثبت تغییرات پس از تعارض ویرایش، لطفاً تیک تأیید بررسی مقادیر فعلی سامانه را بزنید.',
                )

        lat = cleaned_data.get('latitude')
        lng = cleaned_data.get('longitude')
        if (lat is None) != (lng is None):
            self.add_error('latitude', 'هر دو مختصات عرض و طول جغرافیایی را با هم وارد کنید یا هر دو را خالی بگذارید.')
        return cleaned_data


class CarStatusUpdateForm(forms.ModelForm):
    """
    فرم سریع تغییر وضعیت عملیاتی خودرو توسط مدیر.
    """
    record_version = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )

    class Meta:
        model = Car
        fields = ['status']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
        }
        labels = {
            'status': 'وضعیت جدید خودرو',
        }

    def __init__(self, *args, require_version=False, **kwargs):
        self.require_version = require_version
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self._loaded_version = self.instance.version
            self.fields['record_version'].initial = self.instance.version
        else:
            self._loaded_version = None

    def clean_status(self):
        status = self.cleaned_data.get('status')
        _validate_car_status_transition(self.instance, status)
        return status

    def clean(self):
        cleaned_data = super().clean()
        if self.instance and self.instance.pk:
            submitted_ver = cleaned_data.get('record_version')
            if self.require_version and submitted_ver is None:
                raise ValidationError(
                    'شناسه نسخه خودرو معتبر نیست. لطفاً صفحه را بازآوری و دوباره اقدام کنید.',
                    code='missing_version',
                )
            if submitted_ver is not None and submitted_ver != self.instance.version:
                raise ValidationError(
                    'اطلاعات یا وضعیت این خودرو هم‌زمان تغییر کرده است. لطفاً وضعیت جدید خودرو را بررسی و دوباره اقدام کنید.',
                    code='stale_version',
                )
        return cleaned_data

    def save(self, commit=True):
        if not commit or not self.instance.pk:
            return super().save(commit=commit)

        with transaction.atomic():
            locked_car = Car.objects.select_for_update(of=('self',)).get(pk=self.instance.pk)
            submitted_ver = self.cleaned_data.get('record_version')
            if self.require_version and submitted_ver is None:
                raise ValidationError(
                    'شناسه نسخه خودرو معتبر نیست. لطفاً صفحه را بازآوری و دوباره اقدام کنید.',
                    code='missing_version',
                )
            if submitted_ver is not None and submitted_ver != locked_car.version:
                raise ValidationError(
                    'اطلاعات یا وضعیت این خودرو هم‌زمان تغییر کرده است.',
                    code='stale_version',
                )
            if self._loaded_version is not None and submitted_ver is None and locked_car.version != self._loaded_version:
                raise ValidationError(
                    'اطلاعات یا وضعیت این خودرو هم‌زمان تغییر کرده است.',
                    code='stale_version',
                )
            new_status = self.cleaned_data.get('status', locked_car.status)
            _validate_car_status_transition(locked_car, new_status)
            self.instance.version = locked_car.version
            return super().save(commit=True)


class CarSearchFilterForm(forms.Form):
    """
    فرم جستجو و فیلتر پیشرفته خودروها برای مشتریان و کاربران عمومی
    هم‌راستا با قواعد بازه زمانی رزرو (۳۰ روز مدت، ۱۸۰ روز آینده، [start, end)) در تقویم شمسی.
    """
    brand = forms.ModelChoiceField(
        queryset=CarBrand.objects.all(),
        required=False,
        empty_label='همه برندها',
        label='برند',
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    model_query = forms.CharField(
        max_length=100,
        required=False,
        label='مدل یا نام خودرو',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'جستجو در نام و مدل...'})
    )
    min_price = PersianDecimalField(
        required=False,
        min_value=0,
        label='حداقل قیمت روزانه (تومان)',
        widget=forms.TextInput(attrs={'class': 'form-control tabular-nums', 'placeholder': 'مثال: ۱٬۰۰۰٬۰۰۰', 'inputmode': 'numeric', 'dir': 'ltr'})
    )
    max_price = PersianDecimalField(
        required=False,
        min_value=0,
        label='حداکثر قیمت روزانه (تومان)',
        widget=forms.TextInput(attrs={'class': 'form-control tabular-nums', 'placeholder': 'مثال: ۵٬۰۰۰٬۰۰۰', 'inputmode': 'numeric', 'dir': 'ltr'})
    )
    capacity = PersianIntegerField(
        required=False,
        min_value=1,
        label='حداقل ظرفیت سرنشین',
        widget=forms.TextInput(attrs={'class': 'form-control tabular-nums', 'placeholder': 'تعداد نفرات', 'inputmode': 'numeric', 'dir': 'ltr'})
    )
    start_date = JalaliDateField(
        required=False,
        label='تاریخ تحویل (شروع - شمسی)',
        widget=JalaliDateInput(attrs={'placeholder': '۱۴۰۵/۱۰/۰۱'})
    )
    end_date = JalaliDateField(
        required=False,
        label='تاریخ عودت (پایان - شمسی)',
        widget=JalaliDateInput(attrs={'placeholder': '۱۴۰۵/۱۰/۰۴'})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = timezone.localdate()
        max_start = get_allowed_max_start_date(today)
        self.fields['start_date'].widget.attrs['data-min-gregorian'] = today.isoformat()
        self.fields['start_date'].widget.attrs['data-max-gregorian'] = max_start.isoformat()
        self.fields['end_date'].widget.attrs['data-min-gregorian'] = (today + timedelta(days=1)).isoformat()
        self.fields['end_date'].widget.attrs['data-max-gregorian'] = (max_start + timedelta(days=MAX_RENTAL_DAYS)).isoformat()

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')

        if bool(start_date) != bool(end_date):
            missing_field = 'end_date' if start_date else 'start_date'
            self.add_error(missing_field, 'برای جستجو بر اساس تاریخ، هر دو تاریخ تحویل و عودت را وارد کنید.')
        elif start_date and end_date:
            date_errors = validate_rental_dates(start_date, end_date)
            for field, msg in date_errors.items():
                self.add_error(field, msg)

        min_price = cleaned_data.get('min_price')
        max_price = cleaned_data.get('max_price')
        if min_price is not None and max_price is not None and min_price > max_price:
            self.add_error('max_price', 'حداکثر قیمت نمی‌تواند کمتر از حداقل قیمت باشد.')

        return cleaned_data


class BrandForm(forms.ModelForm):
    """
    فرم افزودن برند جدید خودرو توسط مدیر.
    """
    class Meta:
        model = CarBrand
        fields = ['name', 'country', 'logo']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: بنز، کیا، هیوندای'}),
            'country': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: آلمان، کره جنوبی'}),
            'logo': forms.FileInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'name': 'نام برند',
            'country': 'کشور سازنده',
            'logo': 'لوگو یا تصویر برند',
        }
