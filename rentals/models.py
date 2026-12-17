import uuid
from decimal import Decimal
from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeOperators
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.db import models, transaction
from django.db.models import F, Func, Q, Value
from django.utils import timezone
from fleet.models import Car
from .services import (
    MAX_ADVANCE_DAYS,
    MAX_PENDING_PER_USER,
    MAX_RENTAL_DAYS,
    get_overdue_approved_contracts,
    is_car_manually_rented,
    validate_customer_pending_quota,
    validate_rental_dates,
)


class RentalContractQuerySet(models.QuerySet):
    """کوئری‌ست سفارشی قراردادها برای مدیریت وضعیت‌ها، تداخل زمانی و جلوگیری از N+1."""

    def pending(self):
        return self.filter(status='PENDING')

    def active_pending(self, today=None):
        """درخواست‌های معلق معتبر که تاریخ شروع آن‌ها نگذشته است."""
        today = today if today is not None else timezone.localdate()
        return self.filter(status='PENDING', start_date__gte=today)

    def expired_pending(self, today=None):
        """درخواست‌های معلق گذشته که سهمیه و بازه خودرو را مسدود نمی‌کنند."""
        today = today if today is not None else timezone.localdate()
        return self.filter(status='PENDING', start_date__lt=today)

    def approved(self):
        return self.filter(status='APPROVED')

    def rejected(self):
        return self.filter(status='REJECTED')

    def cancelled(self):
        return self.filter(status='CANCELLED')

    def completed(self):
        return self.filter(status='COMPLETED')

    def active_holds(self, today=None):
        """رزروهای مسدودکننده بازه: همه APPROVED و تنها PENDINGهایی که تاریخ شروع آن‌ها نگذشته است."""
        today = today if today is not None else timezone.localdate()
        return self.filter(Q(status='APPROVED') | Q(status='PENDING', start_date__gte=today))

    def overlapping_dates(self, start_date, end_date):
        """بررسی هم‌پوشانی روی بازه نیمه‌باز [start_date, end_date)."""
        return self.filter(start_date__lt=end_date, end_date__gt=start_date)

    def overlapping(self, car, start_date, end_date, exclude_pk=None, today=None):
        qs = self.active_holds(today=today).filter(car=car).overlapping_dates(start_date, end_date)
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        return qs

    def active_approved_on(self, car, on_date, exclude_pk=None):
        qs = self.approved().filter(
            car=car,
            start_date__lte=on_date,
            end_date__gt=on_date,
        )
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        return qs

    def active_unreturned_on_or_before(self, car, on_date, exclude_pk=None):
        qs = self.approved().filter(car=car, start_date__lte=on_date)
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        return qs

    def overdue_approved(self, today=None):
        """قراردادهای تأییدشده که پایان تقویمی آن‌ها رسیده یا گذشته ولی بازگشت ثبت نشده است."""
        today = today if today is not None else timezone.localdate()
        return self.approved().filter(start_date__lte=today, end_date__lte=today)

    def upcoming_approved(self, today=None):
        """قراردادهای تأییدشده با پایان در آینده."""
        today = today if today is not None else timezone.localdate()
        return self.approved().filter(end_date__gt=today)

    def for_customer(self, user):
        return self.filter(customer=user)

    def cancellable(self, today=None):
        today = today if today is not None else timezone.localdate()
        return self.filter(status__in=['PENDING', 'APPROVED'], start_date__gt=today)

    def pending_count_for_customer(self, user, today=None):
        return self.for_customer(user).active_pending(today=today).count()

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
    demo_seed_key = models.CharField(
        max_length=64,
        unique=True,
        null=True,
        blank=True,
        default=None,
        editable=False,
        verbose_name='کلید داده نمایشی',
    )

    objects = RentalContractManager()

    class Meta:
        verbose_name = 'قرارداد اجاره'
        verbose_name_plural = 'قراردادهای اجاره'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['car', 'status', 'start_date', 'end_date'], name='rental_overlap_idx'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gt=F('start_date')),
                name='rental_end_after_start',
            ),
            models.CheckConstraint(
                condition=Q(daily_rate_snapshot__gt=0),
                name='rental_daily_rate_positive',
            ),
            models.CheckConstraint(
                condition=Q(total_price__gt=0),
                name='rental_total_price_positive',
            ),
            models.CheckConstraint(
                condition=Q(status__in=['PENDING', 'APPROVED', 'REJECTED', 'CANCELLED', 'COMPLETED']),
                name='rental_status_valid',
            ),
            ExclusionConstraint(
                name='rental_approved_no_overlap',
                expressions=[
                    (
                        Func(
                            F('start_date'),
                            F('end_date'),
                            Value('[)'),
                            function='daterange',
                            output_field=DateRangeField(),
                        ),
                        RangeOperators.OVERLAPS,
                    ),
                    ('car', RangeOperators.EQUAL),
                ],
                condition=Q(status='APPROVED'),
            ),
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

    @property
    def can_complete(self):
        return self.status == 'APPROVED' and bool(self.start_date) and self.start_date <= timezone.localdate()

    @property
    def is_expired_pending(self):
        return self.status == 'PENDING' and bool(self.start_date) and self.start_date < timezone.localdate()

    @property
    def is_overdue_return(self):
        return self.status == 'APPROVED' and bool(self.end_date) and self.end_date <= timezone.localdate()

    @classmethod
    def sync_car_status(cls, car, exclude_pk=None):
        """
        همگام‌سازی صریح وضعیت عملیاتی خودرو بر اساس قراردادهای تأییدشده فعال/سررسیدگذشته.
        این متد به‌صورت خودکار در save قرارداد فراخوانی نمی‌شود تا عارضه جانبی ایجاد نشود.
        """
        car.refresh_from_db(fields=['status', 'version'])
        if car.status == 'MAINTENANCE':
            return
        today = timezone.localdate()
        has_active_rental = cls.objects.active_unreturned_on_or_before(car, today, exclude_pk=exclude_pk).exists()
        if has_active_rental and car.status != 'RENTED':
            car.status = 'RENTED'
            car.save(update_fields=['status', 'updated_at'])

    def _get_car(self):
        try:
            return self.car
        except (RentalContract.car.RelatedObjectDoesNotExist, AttributeError):
            return None

    def _populate_pricing(self, *, is_new=False, update_fields=None):
        # ویرایش یادداشت یا وضعیت روی قرارداد موجود نباید نرخ تاریخی را تغییر دهد
        pricing_fields = {'start_date', 'end_date', 'daily_rate_snapshot', 'total_price'}
        if not is_new and update_fields is not None and not pricing_fields.intersection(update_fields):
            return

        if is_new:
            car = self._get_car()
            if car and self.daily_rate_snapshot is None:
                self.daily_rate_snapshot = Decimal(car.daily_price)
            if self.start_date and self.end_date and self.daily_rate_snapshot is not None:
                days = (self.end_date - self.start_date).days
                if days > 0:
                    self.total_price = Decimal(self.daily_rate_snapshot) * days
        elif self.total_price is None and self.start_date and self.end_date and self.daily_rate_snapshot is not None:
            days = (self.end_date - self.start_date).days
            if days > 0:
                self.total_price = Decimal(self.daily_rate_snapshot) * days

    def clean_fields(self, exclude=None):
        self._populate_pricing(is_new=self._state.adding)
        super().clean_fields(exclude=exclude)

    def clean(self):
        """
        اعتبارسنجی یکپارچه در سطح مدل برای تاریخ‌ها، محدودیت‌ها، اجاره دستی، تعمیرگاه و هم‌پوشانی.
        """
        super().clean()
        today = timezone.localdate()
        is_new = self._state.adding
        prev = None
        if not is_new and self.pk:
            prev = RentalContract.objects.filter(pk=self.pk).values(
                'status', 'start_date', 'end_date', 'car_id', 'customer_id', 'daily_rate_snapshot'
            ).first()

        errors = {}
        # بازبینی قواعد تاریخ برای رکورد جدید یا در صورت تغییر تاریخ‌ها
        dates_changed = prev is None or prev['start_date'] != self.start_date or prev['end_date'] != self.end_date
        if is_new or dates_changed:
            date_errors = validate_rental_dates(
                self.start_date,
                self.end_date,
                today=today,
                require_not_past=is_new,
                enforce_advance_limit=True,
            )
            errors.update(date_errors)
        elif self.start_date and self.end_date and self.end_date <= self.start_date:
            errors['end_date'] = 'تاریخ پایان اجاره باید حداقل یک روز بعد از تاریخ شروع باشد.'

        if prev is not None and self.status == 'APPROVED' and prev['status'] == 'PENDING':
            if self.start_date and self.start_date < today:
                errors.setdefault(NON_FIELD_ERRORS, 'تاریخ شروع این درخواست گذشته است و امکان تأیید آن وجود ندارد.')

        if prev is not None and self.status == 'COMPLETED' and prev['status'] == 'APPROVED':
            if self.start_date and self.start_date > today:
                errors.setdefault(NON_FIELD_ERRORS, 'امکان ثبت بازگشت خودرو پیش از فرا رسیدن تاریخ شروع اجاره وجود ندارد.')

        if self.daily_rate_snapshot is not None and self.daily_rate_snapshot <= 0:
            errors['daily_rate_snapshot'] = 'نرخ روزانه قرارداد باید بزرگ‌تر از صفر باشد.'
        if self.total_price is not None and self.total_price <= 0:
            errors['total_price'] = 'مبلغ کل قرارداد باید بزرگ‌تر از صفر باشد.'

        if errors:
            raise ValidationError(errors)

        if self.start_date and self.end_date and self.end_date > self.start_date:
            car = self._get_car()
            transitioning_to_active = (
                is_new and self.status in ('PENDING', 'APPROVED')
            ) or (
                prev is not None
                and self.status in ('PENDING', 'APPROVED')
                and (
                    prev['status'] not in ('PENDING', 'APPROVED')
                    or prev['start_date'] != self.start_date
                    or prev['end_date'] != self.end_date
                    or prev['car_id'] != self.car_id
                )
            )
            if car and transitioning_to_active:
                if car.status == 'MAINTENANCE':
                    raise ValidationError('این خودرو در حال حاضر در دست تعمیر است و امکان رزرو آن وجود ندارد.')
                if is_car_manually_rented(car, today=today):
                    raise ValidationError(
                        'این خودرو به‌صورت دستی در وضعیت «اجاره شده» بدون تاریخ پایان مشخص قرار دارد و امکان رزرو آن نیست.'
                    )
                if self.start_date <= today and get_overdue_approved_contracts(
                    car, today=today, exclude_pk=self.pk
                ).exists():
                    raise ValidationError(
                        'این خودرو دارای قرارداد سررسیدگذشته است که بازگشت واقعی آن هنوز ثبت نشده و امکان رزرو/تأیید برای شروع جاری وجود ندارد.'
                    )
                if RentalContract.objects.overlapping(
                    car, self.start_date, self.end_date, exclude_pk=self.pk, today=today
                ).exists():
                    raise ValidationError(
                        'این خودرو در بازه زمانی انتخابی قبلاً رزرو شده است یا در انتظار بررسی می‌باشد. لطفاً تاریخ دیگری انتخاب کنید.'
                    )

        if (
            self.customer_id
            and self.status == 'PENDING'
            and self.start_date
            and self.start_date >= today
            and (
                is_new
                or prev is None
                or prev['status'] != 'PENDING'
                or prev['start_date'] != self.start_date
                or prev['customer_id'] != self.customer_id
            )
        ):
            validate_customer_pending_quota(self.customer, today=today, exclude_pk=self.pk)

    def save(self, *args, **kwargs):
        is_new = self._state.adding
        update_fields = kwargs.get('update_fields')
        today = timezone.localdate()

        # تولید کد یکتای قرارداد در صورت عدم وجود
        if not self.contract_code:
            code = f"CR-{uuid.uuid4().hex[:8].upper()}"
            while RentalContract.objects.filter(contract_code=code).exists():
                code = f"CR-{uuid.uuid4().hex[:8].upper()}"
            self.contract_code = code

        # تعیین نرخ اسنپ‌شات و مبلغ کل فقط هنگام ایجاد (بدون بازنویسی در ویرایش‌های بعدی)
        self._populate_pricing(is_new=is_new, update_fields=update_fields)

        # تضمین اتمیک سهمیه حداکثر ۳ درخواست معلق معتبر حتی در ایجاد مستقیم ORM.
        # توجه: عملیات سطح پایین خارج از این متد مانند bulk_create، QuerySet.update یا loaddata (save_base raw=True)
        # مسیر استاندارد اپلیکیشن نیستند و برای بازیابی بکاپ‌های تاریخی حفظ شده‌اند.
        needs_quota_check = False
        if self.customer_id and self.status == 'PENDING' and self.start_date and self.start_date >= today:
            if is_new:
                needs_quota_check = True
            elif update_fields is None or {'status', 'start_date', 'customer', 'customer_id'}.intersection(update_fields):
                prev = RentalContract.objects.filter(pk=self.pk).values(
                    'status', 'start_date', 'customer_id'
                ).first()
                if prev is None or (
                    prev['status'] != 'PENDING'
                    or prev['start_date'] != self.start_date
                    or prev['customer_id'] != self.customer_id
                ):
                    needs_quota_check = True

        if needs_quota_check:
            from accounts.models import CustomUser
            with transaction.atomic():
                list(
                    CustomUser.objects.select_for_update(of=('self',))
                    .filter(pk=self.customer_id)
                    .values_list('pk', flat=True)
                )
                validate_customer_pending_quota(self.customer, today=today, exclude_pk=self.pk)
                super().save(*args, **kwargs)
            return

        super().save(*args, **kwargs)


class RentalQuote(models.Model):
    """
    پیش‌فاکتور یا وضعیت جریان رزرو مستقل برای هر تب در یک نشست احراز هویت‌شده.
    جایگزین اشاره‌گر یکتا به ازای هر خودرو برای ایزوله‌سازی کامل چند تب هم‌زمان روی یک خودرو.
    """
    KIND_CHOICES = (
        ('page_offer', 'پیشنهاد اولیه صفحه'),
        ('price_confirmation', 'تأییدیه پیش‌فاکتور قطعی'),
        ('form_error', 'خطای موقت فرم'),
    )

    quote_id = models.CharField(max_length=64, unique=True, db_index=True)
    flow_id = models.CharField(max_length=64, unique=True, db_index=True)
    session_key = models.CharField(max_length=64, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='rental_quotes',
    )
    car = models.ForeignKey(
        Car,
        on_delete=models.CASCADE,
        related_name='rental_quotes',
    )
    kind = models.CharField(max_length=24, choices=KIND_CHOICES)
    daily_rate = models.DecimalField(max_digits=12, decimal_places=0)
    previous_rate = models.DecimalField(max_digits=12, decimal_places=0, null=True, blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    days = models.PositiveIntegerField(default=0)
    total_price = models.DecimalField(max_digits=14, decimal_places=0, default=0)
    reason = models.CharField(max_length=64, blank=True, default='')
    errors_json = models.JSONField(default=dict, blank=True)
    form_data_json = models.JSONField(default=dict, blank=True)
    created_at_ts = models.FloatField()
    expires_at_ts = models.FloatField()
    consumed = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'پیش‌فاکتور رزرو'
        verbose_name_plural = 'پیش‌فاکتورهای رزرو'
        indexes = [
            models.Index(fields=['session_key', 'user', 'car', 'consumed']),
            models.Index(fields=['expires_at_ts']),
        ]

    def to_dict(self):
        return {
            'quote_id': self.quote_id,
            'flow_id': self.flow_id,
            'kind': self.kind,
            'user_id': self.user_id,
            'car_id': self.car_id,
            'daily_rate': str(int(self.daily_rate)),
            'previous_rate': str(int(self.previous_rate)) if self.previous_rate is not None else None,
            'start_date': self.start_date.isoformat() if self.start_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'days': self.days,
            'total_price': str(int(self.total_price)),
            'reason': self.reason,
            'errors': self.errors_json or {},
            'form_data': self.form_data_json or {},
            'created_at': self.created_at_ts,
            'expires_at': self.expires_at_ts,
            'consumed': self.consumed,
        }
