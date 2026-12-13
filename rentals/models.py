import uuid
from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone
from fleet.models import Car


MAX_RENTAL_DAYS = 30
MAX_ADVANCE_DAYS = 180
MAX_PENDING_PER_USER = 3


class RentalContractQuerySet(models.QuerySet):
    """کوئری‌ست سفارشی قراردادها برای مدیریت وضعیت‌ها، تداخل زمانی و جلوگیری از N+1."""

    def pending(self):
        return self.filter(status='PENDING')

    def approved(self):
        return self.filter(status='APPROVED')

    def rejected(self):
        return self.filter(status='REJECTED')

    def cancelled(self):
        return self.filter(status='CANCELLED')

    def completed(self):
        return self.filter(status='COMPLETED')

    def active_holds(self):
        return self.filter(status__in=['PENDING', 'APPROVED'])

    def active_blocking(self):
        return self.active_holds()

    def overlapping_dates(self, start_date, end_date):
        return self.filter(start_date__lt=end_date, end_date__gt=start_date)

    def overlapping(self, car, start_date, end_date, exclude_pk=None):
        qs = self.active_holds().filter(car=car).overlapping_dates(start_date, end_date)
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        return qs

    def overlapping_for_car(self, car, start_date, end_date, exclude_pk=None):
        return self.overlapping(car, start_date, end_date, exclude_pk=exclude_pk)

    def active_approved_on(self, car, on_date, exclude_pk=None):
        qs = self.approved().filter(
            car=car,
            start_date__lte=on_date,
            end_date__gt=on_date,
        )
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        return qs

    def for_customer(self, user):
        return self.filter(customer=user)

    def cancellable(self):
        return self.active_holds().filter(start_date__gt=timezone.localdate())

    def pending_count_for_customer(self, user):
        return self.for_customer(user).pending().count()

    def with_related(self):
        return self.select_related('car', 'car__brand', 'customer', 'reviewed_by')


class RentalContractManager(models.Manager.from_queryset(RentalContractQuerySet)):
    """منیجر سفارشی قراردادهای اجاره برای کنترل تداخل زمانی، فیلترهای مشتری و کاهش کوئری‌ها."""


class RentalContract(models.Model):
    """
    قرارداد و درخواست اجاره خودرو شامل اعتبارسنجی تداخل تاریخی،
    گردش‌کار تایید/رد مدیر، و ذخیره نرخ اسنپ‌شات مالی.
    """
    STATUS_CHOICES = (
        ('PENDING', 'در انتظار بررسی مدیر'),
        ('APPROVED', 'تأیید شده / قرارداد فعال'),
        ('REJECTED', 'رد شده توسط مدیر'),
        ('CANCELLED', 'لغو شده توسط مشتری'),
        ('COMPLETED', 'تحویل داده شده / پایان یافته'),
    )

    contract_code = models.CharField(
        max_length=24,
        unique=True,
        editable=False,
        verbose_name='کد پیگیری قرارداد'
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='rentals',
        verbose_name='مشتری'
    )
    car = models.ForeignKey(
        Car,
        on_delete=models.PROTECT,
        related_name='rental_contracts',
        verbose_name='خودرو مورد اجاره'
    )
    start_date = models.DateField(
        verbose_name='تاریخ شروع اجاره'
    )
    end_date = models.DateField(
        verbose_name='تاریخ پایان اجاره'
    )
    daily_rate_snapshot = models.DecimalField(
        max_digits=12,
        decimal_places=0,
        verbose_name='نرخ روزانه در زمان عقد (تومان)',
        help_text='ثبت قطعی قیمت روزانه در زمان درخواست جهت ثبات مالی قرارداد'
    )
    total_price = models.DecimalField(
        max_digits=14,
        decimal_places=0,
        verbose_name='مبلغ کل قرارداد (تومان)'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='PENDING',
        verbose_name='وضعیت قرارداد'
    )
    manager_note = models.TextField(
        blank=True,
        verbose_name='یادداشت مدیر',
        help_text='توضیحات تکمیلی یا علت تایید/رد درخواست توسط مدیر'
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_contracts',
        verbose_name='بررسی‌کننده (مدیر)'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='زمان ثبت درخواست'
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='زمان آخرین تغییر'
    )

    objects = RentalContractManager()

    class Meta:
        verbose_name = 'قرارداد اجاره'
        verbose_name_plural = 'قراردادهای اجاره'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['car', 'status', 'start_date', 'end_date'], name='rental_overlap_idx'),
        ]
        permissions = [
            ('can_review_rental', 'امکان بررسی، تأیید یا رد قراردادهای اجاره'),
            ('can_complete_rental', 'امکان ثبت بازگشت خودرو و اتمام قرارداد'),
        ]

    def __str__(self):
        return f"قرارداد {self.contract_code} - {self.car} ({self.get_status_display()})"

    @property
    def total_days(self):
        if self.start_date and self.end_date:
            delta = (self.end_date - self.start_date).days
            return max(delta, 1)
        return 1

    @property
    def can_cancel(self):
        return self.status in ('PENDING', 'APPROVED') and bool(self.start_date) and self.start_date > timezone.localdate()

    @classmethod
    def sync_car_status(cls, car, exclude_pk=None):
        """همگام‌سازی وضعیت عملیاتی خودرو بر اساس قراردادهای تاییدشده فعال در روز جاری."""
        car.refresh_from_db(fields=['status'])
        if car.status == 'MAINTENANCE':
            return
        today = timezone.localdate()
        has_active_rental = cls.objects.active_approved_on(car, today, exclude_pk=exclude_pk).exists()
        target_status = 'RENTED' if has_active_rental else 'AVAILABLE'
        if car.status != target_status and (has_active_rental or car.status == 'RENTED'):
            car.status = target_status
            car.save(update_fields=['status', 'updated_at'])

    def _get_car(self):
        try:
            return self.car
        except (RentalContract.car.RelatedObjectDoesNotExist, AttributeError):
            return None

    def _populate_pricing(self):
        car = self._get_car()
        if car and not self.daily_rate_snapshot:
            self.daily_rate_snapshot = car.daily_price
        if self.start_date and self.end_date and self.daily_rate_snapshot is not None:
            days = (self.end_date - self.start_date).days
            self.total_price = max(days, 1) * self.daily_rate_snapshot

    def clean_fields(self, exclude=None):
        self._populate_pricing()
        super().clean_fields(exclude=exclude)

    def clean(self):
        """
        اعتبارسنجی در سطح مدل برای جلوگیری از تناقض تاریخ‌ها، محدودیت مدت و بازه رزرو، وضعیت تعمیرگاه و هم‌پوشانی.
        """
        super().clean()
        today = timezone.localdate()

        if self.start_date:
            if self.start_date < today:
                if not self.pk:
                    raise ValidationError({'start_date': 'تاریخ شروع نمی‌تواند در گذشته باشد.'})
                if self.status == 'APPROVED':
                    prev_status = (
                        RentalContract.objects.filter(pk=self.pk)
                        .values_list('status', flat=True)
                        .first()
                    )
                    if prev_status == 'PENDING':
                        raise ValidationError(
                            'تاریخ شروع این درخواست گذشته است و امکان تأیید آن وجود ندارد.'
                        )

            if (self.start_date - today).days > MAX_ADVANCE_DAYS:
                raise ValidationError(
                    {'start_date': f'رزرو خودرو حداکثر تا {MAX_ADVANCE_DAYS} روز آینده امکان‌پذیر است.'}
                )

        if self.start_date and self.end_date:
            if self.end_date <= self.start_date:
                raise ValidationError({'end_date': 'تاریخ پایان اجاره باید بعد از تاریخ شروع باشد.'})

            if (self.end_date - self.start_date).days > MAX_RENTAL_DAYS:
                raise ValidationError(
                    {'end_date': f'حداکثر مدت مجاز هر قرارداد اجاره {MAX_RENTAL_DAYS} روز است.'}
                )

            car = self._get_car()
            if car:
                if car.status == 'MAINTENANCE' and self.status in ('PENDING', 'APPROVED'):
                    raise ValidationError('این خودرو در حال حاضر در دست تعمیر است و امکان رزرو آن وجود ندارد.')

                if self.status in ('PENDING', 'APPROVED'):
                    if RentalContract.objects.overlapping(
                        car, self.start_date, self.end_date, exclude_pk=self.pk
                    ).exists():
                        raise ValidationError(
                            'این خودرو در بازه زمانی انتخابی قبلاً رزرو شده است یا در حال بررسی می‌باشد. لطفاً تاریخ‌های دیگری انتخاب کنید.'
                        )

    def save(self, *args, **kwargs):
        # تولید کد یکتای قرارداد در صورت عدم وجود
        if not self.contract_code:
            code = f"CR-{uuid.uuid4().hex[:8].upper()}"
            while RentalContract.objects.filter(contract_code=code).exists():
                code = f"CR-{uuid.uuid4().hex[:8].upper()}"
            self.contract_code = code

        # محاسبه خودکار نرخ اسنپ‌شات و مبلغ کل بر اساس تعداد روزها
        self._populate_pricing()

        super().save(*args, **kwargs)
        if self.car_id:
            RentalContract.sync_car_status(self.car)
