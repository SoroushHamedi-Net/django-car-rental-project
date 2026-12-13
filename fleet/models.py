from django.apps import apps
from django.db import models
from django.db.models import Count, Q
from django.conf import settings
from django.core.exceptions import ValidationError


MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB


def validate_image_size(value):
    """اعتبارسنجی حداکثر حجم فایل تصویر آپلودی (۵ مگابایت)."""
    if value and value.size > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError('حجم فایل تصویر نباید بیشتر از ۵ مگابایت باشد.')


class CarBrandQuerySet(models.QuerySet):
    """کوئری‌ست سفارشی برندهای خودرو برای محاسبه آمار ناوگان هر برند."""

    def with_car_count(self):
        return self.annotate(car_count=Count('cars'))

    def with_available_car_count(self):
        return self.annotate(
            available_car_count=Count('cars', filter=Q(cars__status='AVAILABLE'))
        )


class CarBrandManager(models.Manager.from_queryset(CarBrandQuerySet)):
    """منیجر سفارشی مدل CarBrand برای بازیابی برندها به همراه تعداد خودروهای آماده."""


class CarQuerySet(models.QuerySet):
    """کوئری‌ست زنجیره‌پذیر ناوگان خودروها جهت فیلتر وضعیت، جستجو، قیمت و ظرفیت در بازه زمانی."""

    def available(self):
        return self.filter(status='AVAILABLE')

    def in_maintenance(self):
        return self.filter(status='MAINTENANCE')

    def rented(self):
        return self.filter(status='RENTED')

    def by_brand(self, brand_id):
        if isinstance(brand_id, CarBrand):
            brand_id = brand_id.pk
        if brand_id:
            return self.filter(brand_id=brand_id)
        return self

    def min_capacity(self, capacity):
        if capacity is not None:
            return self.filter(capacity__gte=capacity)
        return self

    def price_range(self, min_price=None, max_price=None):
        qs = self
        if min_price is not None:
            qs = qs.filter(daily_price__gte=min_price)
        if max_price is not None:
            qs = qs.filter(daily_price__lte=max_price)
        return qs

    def search(self, query):
        if query:
            cleaned = str(query).strip()
            if cleaned:
                return self.filter(
                    Q(model_name__icontains=cleaned)
                    | Q(brand__name__icontains=cleaned)
                    | Q(features__icontains=cleaned)
                    | Q(pickup_address__icontains=cleaned)
                )
        return self

    def available_for_dates(self, start_date, end_date):
        """بازگرداندن خودروهایی که در تعمیرگاه نیستند و در بازه انتخابی تداخل قرارداد ندارند."""
        if not (start_date and end_date):
            return self
        RentalContract = apps.get_model('rentals', 'RentalContract')
        overlapping_car_ids = (
            RentalContract.objects.active_holds()
            .overlapping_dates(start_date, end_date)
            .values_list('car_id', flat=True)
        )
        return self.exclude(status='MAINTENANCE').exclude(id__in=overlapping_car_ids)

    def with_related(self):
        return self.select_related('brand', 'created_by')


class CarManager(models.Manager.from_queryset(CarQuerySet)):
    """منیجر سفارشی ناوگان خودروها برای جلوگیری از تکرار کوئری‌ها و جلوگیری از N+1."""


class CarBrand(models.Model):
    """
    برندهای خودروسازی (مانند بنز، ب‌ام‌و، هیوندای، تویوتا، پژو).
    """
    name = models.CharField(
        max_length=100,
        unique=True,
        verbose_name='نام برند'
    )
    country = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='کشور سازنده'
    )
    logo = models.ImageField(
        upload_to='brands/',
        blank=True,
        null=True,
        validators=[validate_image_size],
        verbose_name='لوگوی برند'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='تاریخ ثبت'
    )

    objects = CarBrandManager()

    class Meta:
        verbose_name = 'برند خودرو'
        verbose_name_plural = 'برندهای خودرو'
        ordering = ['name']

    def __str__(self):
        return self.name


class Car(models.Model):
    """
    مدل اصلی ناوگان خودرو با قابلیت تعیین وضعیت فیزیکی و موقعیت جغرافیایی تحویل بر روی نقشه.
    """
    STATUS_CHOICES = (
        ('AVAILABLE', 'قابل اجاره'),
        ('MAINTENANCE', 'در دست تعمیر یا چک وضعیت'),
        ('RENTED', 'اجاره شده'),
    )

    brand = models.ForeignKey(
        CarBrand,
        on_delete=models.PROTECT,
        related_name='cars',
        verbose_name='برند سازنده'
    )
    model_name = models.CharField(
        max_length=100,
        verbose_name='مدل خودرو'
    )
    year = models.PositiveIntegerField(
        verbose_name='سال ساخت (میلادی)'
    )
    daily_price = models.DecimalField(
        max_digits=12,
        decimal_places=0,
        verbose_name='قیمت اجاره روزانه (تومان)',
        help_text='نرخ پایه کرایه برای هر ۲۴ ساعت به تومان'
    )
    capacity = models.PositiveSmallIntegerField(
        default=4,
        verbose_name='ظرفیت سرنشین (نفر)'
    )
    features = models.TextField(
        blank=True,
        verbose_name='امکانات و آپشن‌ها',
        help_text='مثال: گیربکس اتوماتیک، سانروف، سیستم صوتی حرفه‌ای، بیمه طلایی کامل'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='AVAILABLE',
        verbose_name='وضعیت خودرو'
    )
    pickup_address = models.CharField(
        max_length=255,
        default='تهران، میدان آزادی، دفتر مرکزی سامانه',
        verbose_name='آدرس محل تحویل خودرو'
    )
    latitude = models.FloatField(
        default=35.6892,
        verbose_name='عرض جغرافیایی (Latitude)',
        help_text='مختصات جهت نمایش موقعیت بر روی نقشه Leaflet'
    )
    longitude = models.FloatField(
        default=51.3890,
        verbose_name='طول جغرافیایی (Longitude)',
        help_text='مختصات جهت نمایش موقعیت بر روی نقشه Leaflet'
    )
    image = models.ImageField(
        upload_to='cars/',
        blank=True,
        null=True,
        validators=[validate_image_size],
        verbose_name='تصویر شاخص خودرو'
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='registered_cars',
        verbose_name='ثبت‌کننده (مدیر)'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='تاریخ افزودن به ناوگان'
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='تاریخ آخرین ویرایش'
    )

    objects = CarManager()

    class Meta:
        verbose_name = 'خودرو'
        verbose_name_plural = 'ناوگان خودروها'
        ordering = ['-created_at']
        permissions = [
            ('can_manage_fleet', 'امکان مدیریت کامل ناوگان خودرو'),
        ]

    def __str__(self):
        return f"{self.brand.name} {self.model_name} ({self.year}) - {self.get_status_display()}"

    @property
    def is_available(self):
        return self.status == 'AVAILABLE'
