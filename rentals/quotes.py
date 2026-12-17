import secrets
import time
from datetime import date
from decimal import Decimal, InvalidOperation

from django.core import signing
from django.db import transaction

from .models import RentalQuote

_QUOTE_SIGNER_SALT = 'rentino.rental.quote.v3'
PAGE_QUOTE_TTL_SECONDS = 1800      # 30 minutes
CONFIRM_QUOTE_TTL_SECONDS = 900    # 15 minutes
FORM_ERROR_TTL_SECONDS = 900       # 15 minutes
MAX_SESSION_QUOTES = 25


def sign_quote_id(quote_id: str) -> str:
    signer = signing.Signer(salt=_QUOTE_SIGNER_SALT)
    return signer.sign(quote_id)


def unsign_quote_id(token: str) -> str | None:
    if not token or not isinstance(token, str):
        return None
    signer = signing.Signer(salt=_QUOTE_SIGNER_SALT)
    try:
        return signer.unsign(token.strip())
    except signing.BadSignature:
        return None


def _ensure_session_key(session) -> str:
    if not session.session_key:
        session.create()
    return session.session_key


def _prune_session_quotes(session_key: str) -> None:
    if not session_key:
        return
    now = time.time()
    RentalQuote.objects.filter(session_key=session_key, expires_at_ts__lte=now - 300).delete()
    overflow_ids = list(
        RentalQuote.objects.filter(session_key=session_key)
        .order_by('-created_at_ts', '-pk')
        .values_list('pk', flat=True)[MAX_SESSION_QUOTES:]
    )
    if overflow_ids:
        RentalQuote.objects.filter(pk__in=overflow_ids).delete()


def _get_quotes_store(session) -> dict:
    """بازگرداندن دیکشنری پیش‌فاکتورهای نشست جاری (برای سازگاری با ابزارهای آزمون)."""
    skey = getattr(session, 'session_key', None)
    if not skey:
        return {}
    return {
        q.quote_id: q.to_dict()
        for q in RentalQuote.objects.filter(session_key=skey)
    }


def _save_quotes_store(session, store: dict) -> None:
    """همگام‌سازی تغییرات دیکشنری پیش‌فاکتورهای نشست با ردیف‌های پایگاه‌داده."""
    skey = getattr(session, 'session_key', None)
    if not skey or not isinstance(store, dict):
        return
    for qid, data in store.items():
        if not isinstance(data, dict):
            continue
        updates = {}
        if 'expires_at' in data:
            updates['expires_at_ts'] = float(data['expires_at'])
        if 'consumed' in data:
            updates['consumed'] = bool(data['consumed'])
        if updates:
            RentalQuote.objects.filter(session_key=skey, quote_id=qid).update(**updates)
    _prune_session_quotes(skey)


def create_page_quote(session, *, user, car, start_date=None, end_date=None) -> tuple[str, dict]:
    """ایجاد پیش‌فاکتور اولیه متصل به نشست، کاربر، خودرو و نرخ فعلی سرور هنگام بازشدن صفحه جزئیات."""
    skey = _ensure_session_key(session)
    now = time.time()
    qid = secrets.token_urlsafe(16)
    fid = secrets.token_urlsafe(12)
    days = 0
    total_price = Decimal('0')
    if start_date and end_date and end_date > start_date:
        days = (end_date - start_date).days
        total_price = Decimal(car.daily_price) * days

    quote = RentalQuote.objects.create(
        quote_id=qid,
        flow_id=fid,
        session_key=skey,
        user=user,
        car=car,
        kind='page_offer',
        daily_rate=Decimal(int(Decimal(car.daily_price))),
        previous_rate=None,
        start_date=start_date,
        end_date=end_date,
        days=days,
        total_price=Decimal(int(total_price)),
        reason='',
        errors_json={},
        form_data_json={},
        created_at_ts=now,
        expires_at_ts=now + PAGE_QUOTE_TTL_SECONDS,
        consumed=False,
    )
    _prune_session_quotes(skey)
    return sign_quote_id(qid), quote.to_dict()


def create_confirmation_quote(
    session,
    *,
    user,
    car,
    start_date,
    end_date,
    actual_rate,
    previous_rate=None,
    reason='',
    errors=None,
    set_as_pending=True,
) -> tuple[str, dict]:
    """
    ایجاد پیش‌فاکتور قطعی مستقل با شناسه جریان اختصاصی (flow_id)، متصل به نشست، کاربر، خودرو،
    بازه، تعداد روز، نرخ روزانه، مبلغ کل و زمان انقضا.
    """
    skey = _ensure_session_key(session)
    now = time.time()
    qid = secrets.token_urlsafe(16)
    fid = secrets.token_urlsafe(12)
    days = max(1, (end_date - start_date).days)
    rate_dec = Decimal(str(actual_rate))
    total_dec = rate_dec * days
    prev_dec = None
    if previous_rate is not None:
        try:
            prev_dec = Decimal(int(Decimal(str(previous_rate))))
        except (InvalidOperation, ValueError, TypeError):
            prev_dec = None

    quote = RentalQuote.objects.create(
        quote_id=qid,
        flow_id=fid,
        session_key=skey,
        user=user,
        car=car,
        kind='price_confirmation',
        daily_rate=Decimal(int(rate_dec)),
        previous_rate=prev_dec,
        start_date=start_date,
        end_date=end_date,
        days=days,
        total_price=Decimal(int(total_dec)),
        reason=reason or '',
        errors_json=errors or {},
        form_data_json={},
        created_at_ts=now,
        expires_at_ts=now + CONFIRM_QUOTE_TTL_SECONDS,
        consumed=False,
    )
    _prune_session_quotes(skey)
    return sign_quote_id(qid), quote.to_dict()


def create_form_error_flow(
    session,
    *,
    user,
    car,
    form_data: dict,
    errors: dict,
) -> tuple[str, dict]:
    """ایجاد جریان مستقل خطای فرم برای الگوی PRG بدون تداخل بین تب‌های هم‌زمان یک خودرو."""
    skey = _ensure_session_key(session)
    now = time.time()
    qid = secrets.token_urlsafe(16)
    fid = secrets.token_urlsafe(12)
    quote = RentalQuote.objects.create(
        quote_id=qid,
        flow_id=fid,
        session_key=skey,
        user=user,
        car=car,
        kind='form_error',
        daily_rate=Decimal(int(Decimal(car.daily_price))),
        previous_rate=None,
        start_date=None,
        end_date=None,
        days=0,
        total_price=Decimal('0'),
        reason='form_error',
        errors_json=errors or {},
        form_data_json=form_data or {},
        created_at_ts=now,
        expires_at_ts=now + FORM_ERROR_TTL_SECONDS,
        consumed=False,
    )
    _prune_session_quotes(skey)
    return fid, quote.to_dict()


def get_valid_quote(session, signed_token: str, *, user, car, lock_for_update: bool = False) -> dict | None:
    """بازیابی و اعتبارسنجی پیش‌فاکتور امضاشده؛ بازگشت None در صورت انقضا، مصرف یا عدم تطابق نشست/کاربر/خودرو."""
    qid = unsign_quote_id(signed_token)
    skey = getattr(session, 'session_key', None)
    user_pk = getattr(user, 'pk', None)
    if not (qid and skey and user_pk):
        return None
    qs = RentalQuote.objects.filter(
        quote_id=qid,
        session_key=skey,
        user_id=user_pk,
        car_id=car.pk,
        kind__in=('page_offer', 'price_confirmation'),
    )
    if lock_for_update and transaction.get_connection().in_atomic_block:
        qs = qs.select_for_update(of=('self',))
    quote = qs.first()
    if quote is None or quote.consumed or quote.expires_at_ts < time.time():
        return None
    return quote.to_dict()


def is_consumed_quote_token(session, signed_token: str, *, user, car) -> bool:
    """تشخیص اینکه توکن ارسال‌شده قبلاً مصرف یا باطل شده است."""
    qid = unsign_quote_id(signed_token)
    skey = getattr(session, 'session_key', None)
    user_pk = getattr(user, 'pk', None)
    if not (qid and skey and user_pk):
        return False
    return RentalQuote.objects.filter(
        quote_id=qid,
        session_key=skey,
        user_id=user_pk,
        car_id=car.pk,
        consumed=True,
    ).exists()


def get_quote_for_flow(session, *, flow_id: str, user, car) -> tuple[str | None, dict | None]:
    """
    بازیابی جریان مستقل پیش‌فاکتور یا خطا بر اساس flow_id غیرحساس در URL
    با کنترل کامل نشست، کاربر، خودرو، وضعیت مصرف و زمان انقضا.
    """
    skey = getattr(session, 'session_key', None)
    user_pk = getattr(user, 'pk', None)
    if not (flow_id and skey and user_pk):
        return None, None
    now = time.time()
    with transaction.atomic():
        quote = (
            RentalQuote.objects.select_for_update(of=('self',))
            .filter(
                flow_id=flow_id,
                session_key=skey,
                user_id=user_pk,
                car_id=car.pk,
                kind__in=('price_confirmation', 'form_error'),
            )
            .first()
        )
        if quote is None or quote.consumed or quote.expires_at_ts < now:
            return None, None
        payload = quote.to_dict()
        if quote.kind == 'form_error':
            quote.consumed = True
            quote.save(update_fields=['consumed'])
            return None, payload
        return sign_quote_id(quote.quote_id), payload


def update_confirmation_errors(session, quote_id: str, errors: dict) -> None:
    skey = getattr(session, 'session_key', None)
    if not (skey and quote_id):
        return
    RentalQuote.objects.filter(session_key=skey, quote_id=quote_id, consumed=False).update(
        errors_json=errors or {}
    )


def mark_quote_consumed(session, quote_id: str | None, *, car_id: int | None = None) -> None:
    skey = getattr(session, 'session_key', None)
    if not (skey and quote_id):
        return
    qs = RentalQuote.objects.filter(session_key=skey, quote_id=quote_id)
    if car_id is not None:
        qs = qs.filter(car_id=car_id)
    qs.update(consumed=True)


def abandon_confirmation_quote(session, *, flow_id: str, user, car) -> bool:
    """ابطال صریح یک جریان تأیید پیش‌فاکتور توسط کاربر بدون اثرگذاری بر سایر تب‌های همان خودرو."""
    skey = getattr(session, 'session_key', None)
    user_pk = getattr(user, 'pk', None)
    if not (flow_id and skey and user_pk):
        return False
    updated = RentalQuote.objects.filter(
        flow_id=flow_id,
        session_key=skey,
        user_id=user_pk,
        car_id=car.pk,
        kind='price_confirmation',
        consumed=False,
    ).update(consumed=True)
    return updated > 0
