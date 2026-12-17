from datetime import timedelta
from django.apps import apps
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import BooleanField, Count, Exists, ExpressionWrapper, OuterRef, Q
from django.utils import timezone


MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
MIN_CAR_YEAR = 1990


def validate_image_size(value):
    """اعتبارسنجی حداکثر حجم فایل تصویر آپلودی (۵ مگابایت)."""
    if value and value.size > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError('حجم فایل تصویر نباید بیشتر از ۵ مگابایت باشد.')


def _effective_availability_q(prefix='', today=None):
    """شرط وضعیت مؤثر AVAILABLE (غیرتعمیرگاه، غیرRENTED و بدون قرارداد فعال/سررسیدگذشته)."""
    RentalContract = apps.get_model('rentals', 'RentalContract')
    today = today if today is not None else timezone.localdate()
    return (
        Q(**{f'{prefix}status': 'AVAILABLE'})
        & ~Exists(
            RentalContract.objects.filter(
                car_id=OuterRef(f'{prefix}pk'),
                status='APPROVED',
                start_date__lte=today,
            )
        )
    )


class CarBrandQuerySet(models.QuerySet):
    """کوئری‌ست سفارشی برندهای خودرو برای محاسبه آمار ناوگان هر برند."""

    def with_car_count(self):
        return self.annotate(car_count=Count('cars'))

    def with_available_car_count(self, today=None):
        today = today if today is not None else timezone.localdate()
        ready_car_ids = Car.objects.ready_today(today=today).values('pk')
        return self.annotate(
            available_car_count=Count(
                'cars',
                filter=Q(cars__pk__in=ready_car_ids),
            )
        )


class CarBrandManager(models.Manager.from_queryset(CarBrandQuerySet)):
    """منیجر سفارشی مدل CarBrand برای بازیابی برندها به همراه تعداد خودروهای آماده."""


class CarQuerySet(models.QuerySet):
    """کوئری‌ست زنجیره‌پذیر ناوگان خودروها جهت فیلتر وضعیت، جستجو، قیمت و ظرفیت در بازه زمانی."""

    def with_effective_status(self, today=None):
        """محاسبه وضعیت واقعی امروز خودروها بر اساس قراردادهای تأییدشده بدون نیاز به save دستی."""
        RentalContract = apps.get_model('rentals', 'RentalContract')
        today = today if today is not None else timezone.localdate()
        return self.annotate(
            _has_active_contract=Exists(
                RentalContract.objects.filter(
                    car_id=OuterRef('pk'),
                    status='APPROVED',
                    start_date__lte=today,
                    end_date__gt=today,
                )
            ),
            _has_overdue_return=Exists(
                RentalContract.objects.filter(
                    car_id=OuterRef('pk'),
                    status='APPROVED',
                    start_date__lte=today,
                    end_date__lte=today,
                )
            ),
            _has_upcoming_approved=Exists(
                RentalContract.objects.filter(
                    car_id=OuterRef('pk'),
                    status='APPROVED',
                    end_date__gt=today,
                )
            ),
            _has_overdue_conflict=ExpressionWrapper(
                Exists(
                    RentalContract.objects.filter(
                        car_id=OuterRef('pk'),
                        status='APPROVED',
                        start_date__lte=today,
                        end_date__lte=today,
                    )
                )
                & Exists(
                    RentalContract.objects.filter(
                        car_id=OuterRef('pk'),
                        status='APPROVED',
                        end_date__gt=today,
                    )
                ),
                output_field=BooleanField(),
            ),
        )

    def available(self, today=None):
        return self.filter(_effective_availability_q(today=today))

    def ready_today(self, today=None):
        """خودروهای واقعاً آماده رزرو و تحویل برای حداقل بازه مجاز امروز [today, tomorrow)."""
        today = today if today is not None else timezone.localdate()
        tomorrow = today + timedelta(days=1)
        return self.available_for_dates(today, tomorrow, today=today)

    def in_maintenance(self):
        return self.filter(status='MAINTENANCE')

    def rented(self, today=None):
        RentalContract = apps.get_model('rentals', 'RentalContract')
        today = today if today is not None else timezone.localdate()
        active_or_overdue = Exists(
            RentalContract.objects.filter(
                car_id=OuterRef('pk'),
                status='APPROVED',
                start_date__lte=today,
            )
        )
        return self.exclude(status='MAINTENANCE').filter(Q(status='RENTED') | active_or_overdue)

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

    def available_for_dates(self, start_date, end_date, today=None):
        """
        بازگرداندن خودروهایی که:
        - در تعمیرگاه نیستند،
        - به‌صورت دستی بدون قرارداد فعال در وضعیت RENTED قرار ندارند،
        - و در بازه نیمه‌باز [start_date, end_date) تداخل با درخواست معتبر ندارند.
        """
        if not (start_date and end_date):
            return self
        RentalContract = apps.get_model('rentals', 'RentalContract')
        today = today if today is not None else timezone.localdate()
        overlapping_car_ids = (
            RentalContract.objects.active_holds(today=today)
            .overlapping_dates(start_date, end_date)
            .values_list('car_id', flat=True)
        )
        has_contract_backed_rental = Exists(
            RentalContract.objects.filter(
                car_id=OuterRef('pk'),
                status='APPROVED',
                start_date__lte=today,
            )
        )
        manual_rented_q = Q(status='RENTED') & ~has_contract_backed_rental
        qs = (
            self.exclude(status='MAINTENANCE')
            .exclude(manual_rented_q)
            .exclude(id__in=overlapping_car_ids)
        )
        if start_date <= today:
            overdue_car_ids = RentalContract.objects.overdue_approved(today=today).values_list(
                'car_id', flat=True
            )
            qs = qs.exclude(id__in=overdue_car_ids)
        return qs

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
        blank=True,
        default='',
        verbose_name='آدرس محل تحویل خودرو'
    )
    latitude = models.FloatField(
        null=True,
        blank=True,
        default=None,
        verbose_name='عرض جغرافیایی (Latitude)',
        help_text='مختصات جهت نمایش موقعیت بر روی نقشه Leaflet (اختیاری)'
    )
    longitude = models.FloatField(
        null=True,
        blank=True,
        default=None,
        verbose_name='طول جغرافیایی (Longitude)',
        help_text='مختصات جهت نمایش موقعیت بر روی نقشه Leaflet (اختیاری)'
    )
    image = models.ImageField(
        upload_to='cars/',
        blank=True,
        null=True,
        validators=[validate_image_size],
        verbose_name='تصویر شاخص خودرو'
    )
    demo_image = models.CharField(
        max_length=255,
        blank=True,
        default='',
        verbose_name='مسیر تصویر نمایشی استاتیک'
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
    version = models.PositiveIntegerField(
        default=1,
        verbose_name='نسخه رکورد'
    )
    demo_seed_key = models.CharField(
        max_length=64,
        unique=True,
        null=True,
        blank=True,
        default=None,
        editable=False,
        verbose_name='کلید داده نمایشی',
    )

    objects = CarManager()

    class Meta:
        verbose_name = 'خودرو'
        verbose_name_plural = 'ناوگان خودروها'
        ordering = ['-created_at']
        permissions = [
            ('can_manage_fleet', 'امکان مدیریت کامل ناوگان خودرو'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(daily_price__gt=0),
                name='car_daily_price_positive',
            ),
            models.CheckConstraint(
                condition=Q(capacity__gte=1) & Q(capacity__lte=30),
                name='car_capacity_range',
            ),
            models.CheckConstraint(
                condition=Q(year__gte=MIN_CAR_YEAR) & Q(year__lte=2100),
                name='car_year_gregorian_range',
            ),
            models.CheckConstraint(
                condition=Q(latitude__isnull=True) | (Q(latitude__gte=-90) & Q(latitude__lte=90)),
                name='car_latitude_range',
            ),
            models.CheckConstraint(
                condition=Q(longitude__isnull=True) | (Q(longitude__gte=-180) & Q(longitude__lte=180)),
                name='car_longitude_range',
            ),
            models.CheckConstraint(
                condition=Q(status__in=['AVAILABLE', 'MAINTENANCE', 'RENTED']),
                name='car_status_valid',
            ),
        ]

    def __str__(self):
        return f"#{self.pk} - {self.brand.name} {self.model_name} ({self.year}) - {self.get_effective_status_display()}"

    @property
    def short_label(self):
        return f"#{self.pk} {self.brand.name} {self.model_name}"

    @property
    def display_image_url(self):
        """Return uploaded media URL first, otherwise tracked demo static image URL."""
        if self.image:
            try:
                return self.image.url
            except ValueError:
                pass
        if self.demo_image:
            from django.templatetags.static import static
            return static(self.demo_image.lstrip('/'))
        return ''

    @property
    def has_coordinates(self):
        return self.latitude is not None and self.longitude is not None

    def _contract_flags(self, today=None):
        """استخراج وضعیت قراردادهای مرتبط با خودرو (با اولویت استفاده از annotate)."""
        if (
            today is None
            and hasattr(self, '_has_active_contract')
            and hasattr(self, '_has_overdue_return')
            and hasattr(self, '_has_upcoming_approved')
        ):
            return (
                bool(self._has_active_contract),
                bool(self._has_overdue_return),
                bool(self._has_upcoming_approved),
            )
        if not self.pk:
            return False, False, False
        RentalContract = apps.get_model('rentals', 'RentalContract')
        today = today if today is not None else timezone.localdate()
        approved_qs = RentalContract.objects.filter(car_id=self.pk, status='APPROVED')
        return (
            approved_qs.filter(start_date__lte=today, end_date__gt=today).exists(),
            approved_qs.filter(start_date__lte=today, end_date__lte=today).exists(),
            approved_qs.filter(end_date__gt=today).exists(),
        )

    def get_effective_status(self, today=None):
        """
        وضعیت واقعی امروز خودرو بر پایه تاریخ محلی و قراردادهای تأییدشده بدون نیاز به save دستی.
        ترتیب اولویت: تعمیرگاه > قرارداد فعال/سررسیدگذشته > اجاره دستی > قابل اجاره.
        """
        if self.status == 'MAINTENANCE':
            return 'MAINTENANCE'
        has_active, has_overdue, _ = self._contract_flags(today=today)
        if has_active or has_overdue or self.status == 'RENTED':
            return 'RENTED'
        return 'AVAILABLE'

    @property
    def effective_status(self):
        return self.get_effective_status()

    def get_effective_status_display(self, today=None):
        status_map = dict(self.STATUS_CHOICES)
        eff = self.get_effective_status(today=today)
        return status_map.get(eff, eff)

    @property
    def effective_status_display(self):
        return self.get_effective_status_display()

    @property
    def is_manual_rented(self):
        if self.status != 'RENTED':
            return False
        has_active, has_overdue, _ = self._contract_flags()
        return not (has_active or has_overdue)

    @property
    def has_overdue_return(self):
        _, has_overdue, _ = self._contract_flags()
        return has_overdue

    @property
    def has_overdue_conflict(self):
        if hasattr(self, '_has_overdue_conflict'):
            return bool(self._has_overdue_conflict)
        _, has_overdue, has_upcoming = self._contract_flags()
        return has_overdue and has_upcoming

    @property
    def has_maintenance_conflict(self):
        if self.status != 'MAINTENANCE':
            return False
        _, _, has_upcoming = self._contract_flags()
        return has_upcoming

    @property
    def is_available(self):
        return self.get_effective_status() == 'AVAILABLE'

    def clean(self):
        super().clean()
        errors = {}
        max_year = timezone.localdate().year + 1
        if self.year is not None and not (MIN_CAR_YEAR <= self.year <= max_year):
            errors['year'] = f'سال ساخت باید به صورت میلادی بین {MIN_CAR_YEAR} تا {max_year} باشد.'
        if self.daily_price is not None and self.daily_price <= 0:
            errors['daily_price'] = 'قیمت اجاره روزانه باید بزرگ‌تر از صفر باشد.'
        if self.capacity is not None and not (1 <= self.capacity <= 30):
            errors['capacity'] = 'ظرفیت سرنشین باید بین ۱ تا ۳۰ نفر باشد.'
        if (self.latitude is None) != (self.longitude is None):
            errors['latitude'] = 'هر دو مختصات عرض و طول جغرافیایی را با هم وارد یا هر دو را خالی بگذارید.'
        if self.latitude is not None and not (-90 <= self.latitude <= 90):
            errors['latitude'] = 'عرض جغرافیایی باید بین ۹۰- تا ۹۰+ باشد.'
        if self.longitude is not None and not (-180 <= self.longitude <= 180):
            errors['longitude'] = 'طول جغرافیایی باید بین ۱۸۰- تا ۱۸۰+ باشد.'
        if errors:
            raise ValidationError(errors)

        if self.pk:
            from rentals.services import validate_car_status_transition
            prev_status = Car.objects.filter(pk=self.pk).values_list('status', flat=True).first()
            if prev_status and prev_status != self.status:
                validate_car_status_transition(self, self.status)

    def save(self, *args, **kwargs):
        if not self._state.adding and self.pk:
            self.version = (self.version or 1) + 1
            update_fields = kwargs.get('update_fields')
            if update_fields is not None:
                fields_set = set(update_fields)
                fields_set.add('version')
                kwargs['update_fields'] = list(fields_set)
        super().save(*args, **kwargs)
