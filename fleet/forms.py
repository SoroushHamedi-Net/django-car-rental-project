from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from .models import Car, CarBrand


MIN_CAR_YEAR = 1990


def _validate_car_status_transition(car, new_status):
    """جلوگیری از انتقال خودرو به تعمیرگاه در صورت وجود قرارداد تأییدشده فعال یا آینده."""
    if car and car.pk and new_status == 'MAINTENANCE':
        today = timezone.localdate()
        has_blocking_contract = car.rental_contracts.filter(
            status='APPROVED',
            end_date__gt=today,
        ).exists()
        if has_blocking_contract:
            raise ValidationError(
                'این خودرو دارای قرارداد تأییدشده فعال یا آینده است و نمی‌توان آن را در وضعیت تعمیرگاه قرار داد.'
            )


class CarForm(forms.ModelForm):
    """
    فرم ثبت و ویرایش خودرو برای مدیر سامانه / ناوگان.
    """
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
            'features': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'امکانات رفاهی و ایمنی خودرو'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'pickup_address': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'آدرس کامل دفتر یا پارکینگ تحویل'}),
            'latitude': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.0001', 'id': 'id_latitude'}),
            'longitude': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.0001', 'id': 'id_longitude'}),
            'image': forms.FileInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'brand': 'برند سازنده',
            'model_name': 'مدل خودرو',
            'year': 'سال ساخت',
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
            raise ValidationError(f'سال ساخت باید به صورت میلادی بین {MIN_CAR_YEAR} تا {max_year} باشد.')
        return year

    def clean_status(self):
        status = self.cleaned_data.get('status')
        _validate_car_status_transition(self.instance, status)
        return status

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


class CarStatusUpdateForm(forms.ModelForm):
    """
    فرم سریع تغییر وضعیت عملیاتی خودرو توسط مدیر.
    """
    class Meta:
        model = Car
        fields = ['status']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
        }
        labels = {
            'status': 'وضعیت جدید خودرو',
        }

    def clean_status(self):
        status = self.cleaned_data.get('status')
        _validate_car_status_transition(self.instance, status)
        return status


class CarSearchFilterForm(forms.Form):
    """
    فرم جستجو و فیلتر پیشرفته خودروها برای مشتریان و کاربران عمومی.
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
    min_price = forms.DecimalField(
        required=False,
        min_value=0,
        label='حداقل قیمت روزانه (تومان)',
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'مثال: ۵۰۰,۰۰۰', 'min': 0, 'step': 50000})
    )
    max_price = forms.DecimalField(
        required=False,
        min_value=0,
        label='حداکثر قیمت روزانه (تومان)',
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'مثال: ۵,۰۰۰,۰۰۰', 'min': 0, 'step': 50000})
    )
    capacity = forms.IntegerField(
        required=False,
        min_value=1,
        label='حداقل ظرفیت سرنشین',
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'تعداد نفرات'})
    )
    start_date = forms.DateField(
        required=False,
        label='تاریخ تحویل (شروع)',
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )
    end_date = forms.DateField(
        required=False,
        label='تاریخ عودت (پایان)',
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')

        if bool(start_date) != bool(end_date):
            raise ValidationError('برای جستجو بر اساس تاریخ، هر دو تاریخ تحویل و عودت را وارد کنید.')

        if start_date and end_date:
            if start_date < timezone.localdate():
                self.add_error('start_date', 'تاریخ تحویل نمی‌تواند در گذشته باشد.')
            if end_date <= start_date:
                self.add_error('end_date', 'تاریخ عودت باید بعد از تاریخ تحویل باشد.')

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
