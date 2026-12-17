from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
import logging

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from core.jalali import format_toman_persian, to_persian_digits

logger = logging.getLogger(__name__)

MAX_RENTAL_DAYS = 30
MAX_ADVANCE_DAYS = 180
MAX_PENDING_PER_USER = 3


@dataclass
class AvailabilityResult:
    available: bool
    days: int = 0
    daily_price: Decimal = Decimal('0')
    total_price: Decimal = Decimal('0')
    message: str = ''
    error_code: str = ''
    field_errors: dict = field(default_factory=dict)


@dataclass
class PriceChangeInfo:
    expected_rate: Decimal
    actual_rate: Decimal
    old_total: Decimal
    new_total: Decimal
    days: int = 0


class PriceChangeConfirmationRequired(ValidationError):
    """خطای کنترل‌شده زمانی که نرخ روزانه خودرو پیش از ثبت نهایی تغییر کرده و نیازمند تأیید مشتری است."""

    def __init__(self, price_change: PriceChangeInfo):
        self.price_change = price_change
        super().__init__(
            f'نرخ روزانه این خودرو از {format_toman_persian(price_change.expected_rate)} به '
            f'{format_toman_persian(price_change.actual_rate)} تومان تغییر کرده است. لطفاً مبلغ جدید را بررسی و تأیید کنید.',
            code='price_changed',
        )


def get_today(today=None):
    return today if today is not None else timezone.localdate()


def validate_rental_dates(
    start_date,
    end_date,
    *,
    today=None,
    require_not_past=True,
    enforce_advance_limit=True,
):
    """
    قواعد مشترک اعتبارسنجی بازه نیمه‌باز [start_date, end_date) در جستجو،
    پیش‌نمایش API، فرم رزرو و مدل قرارداد.
    """
    today = get_today(today)
    errors = {}

    if start_date is not None:
        if require_not_past and start_date < today:
            errors['start_date'] = 'تاریخ شروع اجاره نمی‌تواند در گذشته باشد.'
        elif enforce_advance_limit and (start_date - today).days > MAX_ADVANCE_DAYS:
            errors['start_date'] = f'رزرو خودرو حداکثر تا {MAX_ADVANCE_DAYS} روز آینده امکان‌پذیر است.'

    if start_date is not None and end_date is not None:
        if end_date <= start_date:
            errors['end_date'] = 'تاریخ پایان اجاره باید حداقل یک روز بعد از تاریخ شروع باشد.'
        elif (end_date - start_date).days > MAX_RENTAL_DAYS:
            errors['end_date'] = f'حداکثر مدت مجاز هر قرارداد اجاره {MAX_RENTAL_DAYS} روز است.'

    return errors


def calculate_rental_quote(car, start_date, end_date):
    """محاسبه دقیق مبلغ با Decimal بر مبنای بازه نیمه‌باز [start_date, end_date)."""
    daily_price = Decimal(car.daily_price)
    if not (start_date and end_date) or end_date <= start_date:
        return 0, daily_price, Decimal('0')
    days = (end_date - start_date).days
    return days, daily_price, daily_price * days


def get_active_or_overdue_approved_contracts(car, *, today=None, exclude_pk=None):
    """
    قراردادهای تأییدشده‌ای که تاریخ شروع آن‌ها رسیده و هنوز بازگشت واقعی آن‌ها ثبت نشده است.
    پایان تقویمی به‌تنهایی بازگشت واقعی محسوب نمی‌شود.
    """
    from .models import RentalContract

    today = get_today(today)
    qs = RentalContract.objects.approved().filter(car=car, start_date__lte=today)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    return qs


def get_overdue_approved_contracts(car, *, today=None, exclude_pk=None):
    """
    قراردادهای تأییدشده‌ای که پایان تقویمی آن‌ها رسیده یا گذشته است (end_date <= today)
    اما بازگشت واقعی خودرو هنوز ثبت نشده و همچنان در وضعیت APPROVED هستند.
    """
    from .models import RentalContract

    today = get_today(today)
    qs = RentalContract.objects.approved().filter(
        car=car,
        start_date__lte=today,
        end_date__lte=today,
    )
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    return qs


def get_overdue_return_conflicts(car, *, today=None, exclude_pk=None):
    """
    یافتن رزروهای تأییدشده جاری/آینده (end_date > today) که هم‌زمان با یک بازگشت معوق
    روی همان خودرو وجود دارند و نیازمند هشدار و هماهنگی مدیر هستند.
    """
    from .models import RentalContract

    today = get_today(today)
    overdue_qs = get_overdue_approved_contracts(car, today=today, exclude_pk=exclude_pk)
    if not overdue_qs.exists():
        return []
    upcoming_qs = RentalContract.objects.approved().filter(car=car, end_date__gt=today)
    if exclude_pk is not None:
        upcoming_qs = upcoming_qs.exclude(pk=exclude_pk)
    return list(upcoming_qs.select_related('customer', 'car', 'car__brand').order_by('start_date', 'pk'))


def get_fleet_overdue_return_conflicts(*, today=None):
    """
    گزارش متمرکز تعارض بازگشت‌های معوق با رزروهای تأییدشده آینده در سطح کل ناوگان
    برای نمایش هشدار روشن در داشبورد مدیر و لیست قراردادها.
    """
    from .models import RentalContract

    today = get_today(today)
    overdue_list = list(
        RentalContract.objects.approved()
        .filter(start_date__lte=today, end_date__lte=today)
        .select_related('car', 'car__brand', 'customer')
        .order_by('end_date', 'pk')
    )
    if not overdue_list:
        return []

    overdue_car_ids = {c.car_id for c in overdue_list}
    upcoming_by_car = {}
    for up in (
        RentalContract.objects.approved()
        .filter(car_id__in=overdue_car_ids, end_date__gt=today)
        .select_related('car', 'car__brand', 'customer')
        .order_by('start_date', 'pk')
    ):
        upcoming_by_car.setdefault(up.car_id, []).append(up)

    conflicts = []
    overdue_by_car = {}
    for ov in overdue_list:
        overdue_by_car.setdefault(ov.car_id, []).append(ov)

    for car_id, ov_contracts in overdue_by_car.items():
        up_contracts = upcoming_by_car.get(car_id, [])
        if up_contracts:
            conflicts.append({
                'car': ov_contracts[0].car,
                'overdue_contracts': ov_contracts,
                'upcoming_contracts': up_contracts,
            })
    return conflicts


def validate_customer_pending_quota(customer, *, today=None, exclude_pk=None):
    """
    قاعده یکتا و مشترک سهمیه حداکثر ۳ درخواست معلق معتبر هم‌زمان برای هر مشتری.
    """
    from .models import RentalContract

    if customer is None or not getattr(customer, 'pk', None):
        return 0
    today = get_today(today)
    qs = RentalContract.objects.for_customer(customer).active_pending(today=today)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    active_count = qs.count()
    if active_count >= MAX_PENDING_PER_USER:
        raise ValidationError(
            f'شما حداکثر مجاز به داشتن {MAX_PENDING_PER_USER} درخواست هم‌زمان معتبر در انتظار بررسی هستید. '
            'لطفاً پس از تعیین تکلیف یا لغو یکی از درخواست‌های قبلی اقدام کنید.'
        )
    return active_count


def is_car_manually_rented(car, *, today=None):
    """
    تشخیص وضعیت دستی RENTED بدون قرارداد فعال تأییدشده:
    چون تاریخ پایان مشخص نیست، خودرو تا تغییر صریح وضعیت توسط مدیر غیرقابل رزرو محسوب می‌شود.
    """
    if car.status != 'RENTED':
        return False
    today = get_today(today)
    return not get_active_or_overdue_approved_contracts(car, today=today).exists()


def validate_car_status_transition(
    car,
    new_status,
    *,
    allow_maintenance_with_future=False,
    today=None,
):
    """
    قاعده مشترک تغییر وضعیت خودرو در همه مسیرهای ویرایش، تغییر سریع، مدل و ادمین.
    """
    if not car or not car.pk:
        return []

    from .models import RentalContract

    today = get_today(today)
    active_or_overdue_qs = get_active_or_overdue_approved_contracts(car, today=today)
    upcoming_approved_qs = RentalContract.objects.approved().filter(car=car, end_date__gt=today)

    if new_status == 'AVAILABLE' and active_or_overdue_qs.exists():
        raise ValidationError(
            'این خودرو دارای قرارداد تأییدشده فعال یا منتظر ثبت بازگشت است و نمی‌توان آن را «قابل اجاره» اعلام کرد.'
        )

    if new_status == 'MAINTENANCE' and not allow_maintenance_with_future:
        if active_or_overdue_qs.exists() or upcoming_approved_qs.exists():
            raise ValidationError(
                'این خودرو دارای قرارداد تأییدشده فعال یا آینده است و نمی‌توان آن را به‌صورت دستی به وضعیت تعمیرگاه منتقل کرد.'
            )

    return list(upcoming_approved_qs.order_by('start_date', 'pk'))


def get_future_maintenance_conflicts(car, *, today=None, exclude_pk=None):
    """یافتن قراردادهای تأییدشده آینده که با وضعیت تعمیرگاه تعارض دارند."""
    from .models import RentalContract

    today = get_today(today)
    qs = RentalContract.objects.approved().filter(car=car, end_date__gt=today)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    return list(qs.select_related('customer').order_by('start_date', 'pk'))


def check_car_availability(
    car,
    start_date,
    end_date,
    *,
    exclude_pk=None,
    today=None,
    require_not_past=True,
    enforce_advance_limit=True,
):
    """بررسی یکپارچه در دسترس بودن خودرو و برآورد هزینه با قواعد مشترک."""
    from .models import RentalContract

    today = get_today(today)
    daily_price = Decimal(car.daily_price)

    if car.status == 'MAINTENANCE':
        return AvailabilityResult(
            available=False,
            daily_price=daily_price,
            error_code='MAINTENANCE',
            message='این خودرو در حال حاضر در تعمیرگاه است و قابل رزرو نمی‌باشد.',
        )

    if is_car_manually_rented(car, today=today):
        return AvailabilityResult(
            available=False,
            daily_price=daily_price,
            error_code='MANUAL_RENTED',
            message='این خودرو به‌صورت دستی در وضعیت «اجاره شده» بدون تاریخ پایان مشخص قرار دارد و تا آزادسازی توسط مدیر قابل رزرو نیست.',
        )

    if not (start_date and end_date):
        return AvailabilityResult(
            available=False,
            daily_price=daily_price,
            error_code='MISSING_DATES',
            message='هر دو تاریخ شروع و پایان را انتخاب کنید.',
        )

    date_errors = validate_rental_dates(
        start_date,
        end_date,
        today=today,
        require_not_past=require_not_past,
        enforce_advance_limit=enforce_advance_limit,
    )
    if date_errors:
        first_msg = next(iter(date_errors.values()))
        return AvailabilityResult(
            available=False,
            days=max(0, (end_date - start_date).days),
            daily_price=daily_price,
            error_code='INVALID_DATES',
            message=first_msg,
            field_errors=date_errors,
        )

    days, daily_price, total_price = calculate_rental_quote(car, start_date, end_date)
    if start_date <= today and get_overdue_approved_contracts(
        car, today=today, exclude_pk=exclude_pk
    ).exists():
        return AvailabilityResult(
            available=False,
            days=days,
            daily_price=daily_price,
            total_price=total_price,
            error_code='OVERDUE_RETURN',
            message='این خودرو دارای قرارداد سررسیدگذشته‌ای است که بازگشت واقعی آن هنوز ثبت نشده است؛ رزرو برای شروع امروز تا ثبت بازگشت امکان‌پذیر نیست (تاریخ‌های آینده قابل بررسی هستند).',
        )

    if RentalContract.objects.overlapping(
        car, start_date, end_date, exclude_pk=exclude_pk, today=today
    ).exists():
        return AvailabilityResult(
            available=False,
            days=days,
            daily_price=daily_price,
            total_price=total_price,
            error_code='OVERLAP',
            message='این خودرو در بازه زمانی انتخابی قبلاً رزرو شده است یا در انتظار بررسی می‌باشد. لطفاً تاریخ دیگری انتخاب کنید.',
        )

    return AvailabilityResult(
        available=True,
        days=days,
        daily_price=daily_price,
        total_price=total_price,
        message=f'خودرو در این بازه ({to_persian_digits(days)} روز) آزاد و آماده ثبت درخواست است.',
    )


def get_allowed_max_start_date(today=None):
    return get_today(today) + timedelta(days=MAX_ADVANCE_DAYS)


def _lock_car_and_contract(contract_id, *, with_related_car=True):
    """
    قفل‌گذاری با ترتیب ثابت سراسری: CustomUser (در ایجاد) -> Car -> RentalContract
    جهت جلوگیری کامل از deadlock در PostgreSQL.
    استفاده از of=('self',) مانع خطای PostgreSQL برای FOR UPDATE روی LEFT OUTER JOIN می‌شود.
    """
    from fleet.models import Car
    from .models import RentalContract

    car_id = RentalContract.objects.values_list('car_id', flat=True).get(pk=contract_id)
    car_qs = Car.objects.select_for_update(of=('self',))
    if with_related_car:
        car_qs = car_qs.select_related('brand')
    locked_car = car_qs.get(pk=car_id)
    locked_contract = (
        RentalContract.objects.select_for_update(of=('self',))
        .select_related('customer', 'car', 'car__brand', 'reviewed_by')
        .get(pk=contract_id)
    )
    return locked_car, locked_contract


def create_rental_request(
    *,
    car_id,
    customer,
    start_date,
    end_date,
    expected_daily_rate=None,
    require_price_confirmation=False,
    notify_callback=None,
):
    """
    ایجاد تراکنشی درخواست اجاره با ترتیب قفل ثابت (CustomUser -> Car)،
    بازبینی سهمیه ۳ درخواست معتبر و تداخل بازه زیر قفل، و تثبیت نرخ از خودروی قفل‌شده.
    در صورت require_price_confirmation=True و تغییر نرخ نسبت به پیش‌نمایش، پیش از ایجاد قرارداد و مصرف سهمیه
    PriceChangeConfirmationRequired صادر می‌شود.
    """
    from fleet.models import Car
    from .models import RentalContract

    UserModel = get_user_model()
    today = timezone.localdate()

    with transaction.atomic():
        locked_user = UserModel.objects.select_for_update(of=('self',)).get(pk=customer.pk)
        locked_car = Car.objects.select_for_update(of=('self',)).select_related('brand').get(pk=car_id)

        avail = check_car_availability(
            locked_car,
            start_date,
            end_date,
            today=today,
        )
        if not avail.available:
            raise ValidationError(avail.field_errors if avail.field_errors else avail.message)

        validate_customer_pending_quota(locked_user, today=today)

        actual_rate = Decimal(locked_car.daily_price)
        days = (end_date - start_date).days
        price_change = None
        if expected_daily_rate is not None:
            try:
                expected_dec = Decimal(str(expected_daily_rate))
            except Exception:
                expected_dec = None
            if expected_dec is not None and expected_dec != actual_rate:
                price_change = PriceChangeInfo(
                    expected_rate=expected_dec,
                    actual_rate=actual_rate,
                    old_total=expected_dec * days,
                    new_total=actual_rate * days,
                    days=days,
                )
                if require_price_confirmation:
                    raise PriceChangeConfirmationRequired(price_change)

        contract = RentalContract(
            customer=locked_user,
            car=locked_car,
            start_date=start_date,
            end_date=end_date,
            daily_rate_snapshot=actual_rate,
            total_price=actual_rate * days,
            status='PENDING',
        )
        contract.full_clean()
        contract.save()

        if notify_callback is not None:
            contract_pk = contract.pk
            transaction.on_commit(lambda: notify_callback(contract_pk))

    return contract, price_change


def review_rental_contract(
    *,
    contract_id,
    manager,
    decision,
    manager_note='',
    notify_approved_callback=None,
    notify_rejected_callback=None,
):
    """
    بررسی صریح (تأیید یا رد) درخواست معلق توسط مدیر مستقل (نه مالک درخواست).
    """
    from .models import RentalContract

    if decision not in ('APPROVED', 'REJECTED'):
        raise ValidationError({'status': 'لطفاً تصمیم خود را به‌صورت صریح (تأیید یا رد) انتخاب کنید.'})

    today = timezone.localdate()

    with transaction.atomic():
        locked_car, locked_contract = _lock_car_and_contract(contract_id)

        if locked_contract.customer_id == manager.pk:
            raise PermissionDenied('مدیر نمی‌تواند درخواست اجاره ثبت‌شده توسط خودش را بررسی، تأیید یا رد کند.')

        if locked_contract.status != 'PENDING':
            raise ValidationError(
                'این قرارداد قبلاً بررسی و نهایی شده است یا هم‌زمان تغییر وضعیت داده است.',
                code='already_reviewed',
            )

        locked_contract.status = decision
        locked_contract.manager_note = (manager_note or '').strip()
        locked_contract.reviewed_by = manager

        if decision == 'APPROVED':
            if locked_contract.start_date < today:
                raise ValidationError('تاریخ شروع این درخواست گذشته است و امکان تأیید آن وجود ندارد.')
            if locked_car.status == 'MAINTENANCE':
                raise ValidationError('این خودرو در حال حاضر در تعمیرگاه است و امکان تأیید قرارداد وجود ندارد.')
            if is_car_manually_rented(locked_car, today=today):
                raise ValidationError(
                    'این خودرو به‌صورت دستی در وضعیت «اجاره شده» بدون تاریخ پایان مشخص قرار دارد و امکان تأیید نیست.'
                )
            if locked_contract.start_date <= today and get_overdue_approved_contracts(
                locked_car, today=today, exclude_pk=locked_contract.pk
            ).exists():
                raise ValidationError(
                    'این خودرو دارای قرارداد سررسیدگذشته است که بازگشت واقعی آن هنوز ثبت نشده و تا زمان ثبت بازگشت امکان تأیید قرارداد برای شروع جاری وجود ندارد.'
                )
            if RentalContract.objects.overlapping(
                locked_car,
                locked_contract.start_date,
                locked_contract.end_date,
                exclude_pk=locked_contract.pk,
                today=today,
            ).exists():
                raise ValidationError('این خودرو در بازه انتخابی با قرارداد دیگری تداخل زمانی دارد.')

        locked_contract.save(update_fields=['status', 'manager_note', 'reviewed_by', 'updated_at'])

        # همگام‌سازی صریح وضعیت خودرو فقط اگر شروع قرارداد امروز باشد
        if decision == 'APPROVED' and locked_contract.start_date <= today:
            if locked_car.status != 'RENTED':
                locked_car.status = 'RENTED'
                locked_car.save(update_fields=['status', 'updated_at'])

        contract_pk = locked_contract.pk
        if decision == 'APPROVED' and notify_approved_callback is not None:
            transaction.on_commit(lambda: notify_approved_callback(contract_pk))
        elif decision == 'REJECTED' and notify_rejected_callback is not None:
            transaction.on_commit(lambda: notify_rejected_callback(contract_pk))

        locked_contract.car = locked_car

    return locked_contract


def cancel_rental_request(*, contract_id, actor, notify_callback=None):
    """لغو درخواست معلق یا تأییدشده توسط مالک قرارداد پیش از شروع."""
    from .models import RentalContract

    today = timezone.localdate()

    with transaction.atomic():
        locked_car, locked_contract = _lock_car_and_contract(contract_id)

        if locked_contract.customer_id != actor.pk:
            raise PermissionDenied('شما اجازه لغو این قرارداد را ندارید.')

        if locked_contract.status not in ('PENDING', 'APPROVED'):
            raise ValidationError('امکان لغو این قرارداد در وضعیت فعلی وجود ندارد.', code='invalid_status')

        if locked_contract.start_date <= today:
            raise ValidationError('امکان لغو قرارداد پس از فرا رسیدن تاریخ شروع وجود ندارد.', code='deadline_passed')

        locked_contract.status = 'CANCELLED'
        locked_contract.save(update_fields=['status', 'updated_at'])

        # اگر هیچ قرارداد فعال/سررسیدگذشته دیگری روی خودرو نباشد و وضعیت آن دستی نبود، آزاد بماند
        if locked_car.status == 'RENTED' and not get_active_or_overdue_approved_contracts(
            locked_car, today=today
        ).exists():
            # NOTE: اگر شروع قرارداد آینده بوده (start_date > today)، نباید RENTED دستی را بازنویسی کنیم!
            pass

        if notify_callback is not None:
            contract_pk = locked_contract.pk
            transaction.on_commit(lambda: notify_callback(contract_pk))

        locked_contract.car = locked_car

    return locked_contract


def complete_rental_contract(
    *,
    contract_id,
    manager,
    inspection_status,
    inspection_note='',
    notify_callback=None,
):
    """
    ثبت بازگشت واقعی خودرو و پایان قرارداد پس از فرا رسیدن تاریخ شروع.
    در صورت نیاز به تعمیرگاه، قراردادهای آینده APPROVED بدون حذف خودکار به‌عنوان تعارض برگردانده می‌شوند.
    """
    if inspection_status not in ('AVAILABLE', 'MAINTENANCE'):
        raise ValidationError('وضعیت بازرسی انتخاب‌شده معتبر نیست.')

    today = timezone.localdate()
    note = (inspection_note or '').strip()

    with transaction.atomic():
        locked_car, locked_contract = _lock_car_and_contract(contract_id)

        if locked_contract.status != 'APPROVED':
            raise ValidationError(
                'تنها قراردادهای تأییدشده (فعال) امکان ثبت بازگشت و اتمام دارند.',
                code='invalid_status',
            )

        if locked_contract.start_date > today:
            raise ValidationError(
                'امکان ثبت بازگشت خودرو پیش از فرا رسیدن تاریخ شروع اجاره وجود ندارد.',
                code='before_start',
            )

        locked_contract.status = 'COMPLETED'
        update_fields = ['status', 'updated_at']
        if not locked_contract.reviewed_by_id:
            locked_contract.reviewed_by = manager
            update_fields.append('reviewed_by')
        if note:
            if locked_contract.manager_note:
                locked_contract.manager_note = f"{locked_contract.manager_note}\n[گزارش بازگشت خودرو]: {note}"
            else:
                locked_contract.manager_note = note
            update_fields.append('manager_note')
        locked_contract.save(update_fields=update_fields)

        conflicting_contracts = []
        if inspection_status == 'MAINTENANCE':
            locked_car.status = 'MAINTENANCE'
            locked_car.save(update_fields=['status', 'updated_at'])
            conflicting_contracts = get_future_maintenance_conflicts(
                locked_car, today=today, exclude_pk=locked_contract.pk
            )
        else:
            has_other_active = get_active_or_overdue_approved_contracts(
                locked_car, today=today, exclude_pk=locked_contract.pk
            ).exists()
            locked_car.status = 'RENTED' if has_other_active else 'AVAILABLE'
            locked_car.save(update_fields=['status', 'updated_at'])

        locked_contract.car = locked_car

        if notify_callback is not None:
            contract_pk = locked_contract.pk
            transaction.on_commit(lambda: notify_callback(contract_pk))

    return locked_contract, conflicting_contracts
