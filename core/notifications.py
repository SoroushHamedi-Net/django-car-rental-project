import logging
import secrets
from django.conf import settings
from django.core.mail import get_connection, send_mail
from django.db import IntegrityError, transaction
from django.urls import reverse
from accounts.models import CustomUser, VerificationToken, hash_verification_token
from .jalali import format_jalali_date, format_toman_persian, to_persian_digits
from .models import NotificationLog
from .utils import mask_email, mask_phone

logger = logging.getLogger('core')

VERIFICATION_RESEND_COOLDOWN_SECONDS = 60

_SIMULATED_EMAIL_BACKENDS = {
    'django.core.mail.backends.console.EmailBackend',
    'django.core.mail.backends.dummy.EmailBackend',
}


def _reserve_notification_log(*, recipient, channel, subject, message, event_key='', allow_retry=False):
    """
    رزرو اتمیک مالکیت رویداد پیش از فراخوانی درگاه بیرونی.
    - با وجود event_key، تنها یک فراخوانی موفق به ایجاد ردیف PENDING می‌شود.
    - در صورت allow_retry=True، تنها ردیف‌های FAILED به‌صورت اتمیک به PENDING تغییر داده می‌شوند.
    - ردیف‌های PENDING / SENT / SIMULATED / SKIPPED / UNKNOWN هرگز دوباره ارسال نمی‌شوند.
    خروجی: (NotificationLog, acquired: bool)
    """
    if not event_key:
        log = NotificationLog.objects.create(
            recipient=recipient,
            channel=channel,
            status='PENDING',
            event_key='',
            subject=(subject or '')[:200],
            message=message,
            is_sent=False,
        )
        return log, True

    try:
        with transaction.atomic():
            log = NotificationLog.objects.create(
                recipient=recipient,
                channel=channel,
                status='PENDING',
                event_key=event_key,
                subject=(subject or '')[:200],
                message=message,
                is_sent=False,
            )
            return log, True
    except IntegrityError:
        if allow_retry:
            with transaction.atomic():
                claimed = NotificationLog.objects.filter(
                    event_key=event_key,
                    status='FAILED',
                ).update(
                    status='PENDING',
                    is_sent=False,
                    subject=(subject or '')[:200],
                    message=message,
                )
                if claimed == 1:
                    return NotificationLog.objects.get(event_key=event_key), True
        existing = NotificationLog.objects.filter(event_key=event_key).first()
        return existing, False


def _finalize_notification_log(log, *, status, is_sent, message=None):
    """ثبت وضعیت نهایی اعلان پس از تلاش ارسال (یا انتقال به UNKNOWN در صورت خطای ثبت)."""
    try:
        update_fields = ['status', 'is_sent']
        log.status = status
        log.is_sent = is_sent
        if message is not None:
            log.message = message
            update_fields.append('message')
        log.save(update_fields=update_fields)
        return log
    except Exception as exc:
        logger.exception(f'Failed to persist final notification state | log_id={log.pk} | error={exc}')
        try:
            NotificationLog.objects.filter(pk=log.pk).update(status='UNKNOWN', is_sent=False)
            log.status = 'UNKNOWN'
            log.is_sent = False
        except Exception:
            pass
        return log


def send_email_notification(
    recipient,
    subject,
    message,
    *,
    html_message=None,
    log_message=None,
    event_key='',
    allow_retry=False,
):
    """
    ارسال ایمیل از طریق django.core.mail با رزرو اتمیک پیش از ارسال، timeout مشخص و ثبت صادقانه نتیجه.
    - پیش از ارسال، ردیف PENDING رزرو می‌شود تا دو فراخوانی هم‌زمان با event_key یکسان دو بار ارسال نکنند.
    - در صورت استفاده از console/dummy backend، وضعیت SIMULATED و is_sent=False ثبت می‌شود.
    - اگر وضعیت ردیف قبلی FAILED باشد و allow_retry=True داده شود، تلاش مجدد اتمیک انجام می‌شود.
    - اگر ارسال بیرونی نتیجه نامعلوم بدهد یا ثبت نهایی ناموفق شود، وضعیت UNKNOWN ثبت می‌شود.
    """
    recipient_email = (getattr(recipient, 'email', '') or '').strip()
    backend_path = getattr(settings, 'EMAIL_BACKEND', '')
    timeout_seconds = getattr(settings, 'EMAIL_TIMEOUT', 5)
    stored_message = log_message if log_message is not None else message

    log, acquired = _reserve_notification_log(
        recipient=recipient,
        channel='EMAIL',
        subject=subject,
        message=stored_message,
        event_key=event_key,
        allow_retry=allow_retry,
    )
    if not acquired:
        logger.info(
            f'Duplicate email notification suppressed | event_key={event_key} '
            f'| existing_status={getattr(log, "status", "UNKNOWN")}'
        )
        return log

    is_sent = False
    status = 'SKIPPED'

    if not recipient_email:
        logger.warning(
            f'Email notification skipped (missing email) | user={recipient.username} | subject={subject}'
        )
    elif backend_path in _SIMULATED_EMAIL_BACKENDS:
        try:
            connection = get_connection(backend=backend_path, fail_silently=False)
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[recipient_email],
                html_message=html_message,
                fail_silently=False,
                connection=connection,
            )
            status = 'SIMULATED'
            is_sent = False
            logger.info(
                f'Email notification simulated via {backend_path} | user={recipient.username} '
                f'| to={mask_email(recipient_email)} | subject={subject}'
            )
        except Exception as exc:
            status = 'FAILED'
            is_sent = False
            logger.exception(
                f'Simulated email notification failed | user={recipient.username} '
                f'| to={mask_email(recipient_email)} | error={exc}'
            )
    else:
        try:
            connection = get_connection(backend=backend_path, fail_silently=False, timeout=timeout_seconds)
            sent_count = send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[recipient_email],
                html_message=html_message,
                fail_silently=False,
                connection=connection,
            )
            if sent_count and sent_count > 0:
                status = 'SENT'
                is_sent = True
                logger.info(
                    f'Email notification dispatched | user={recipient.username} '
                    f'| to={mask_email(recipient_email)} | subject={subject}'
                )
            else:
                status = 'FAILED'
                is_sent = False
                logger.warning(
                    f'Email notification returned 0 sent | user={recipient.username} '
                    f'| to={mask_email(recipient_email)} | subject={subject}'
                )
        except TypeError:
            # برخی backendهای آزمایشی (مانند locmem) آرگومان timeout را در __init__ نمی‌پذیرند
            try:
                sent_count = send_mail(
                    subject=subject,
                    message=message,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[recipient_email],
                    html_message=html_message,
                    fail_silently=False,
                )
                is_sent = bool(sent_count and sent_count > 0)
                status = 'SENT' if is_sent else 'FAILED'
                logger.info(
                    f'Email notification dispatched | user={recipient.username} '
                    f'| to={mask_email(recipient_email)} | subject={subject}'
                )
            except Exception as exc:
                status = 'FAILED'
                is_sent = False
                logger.exception(
                    f'Email notification failed | user={recipient.username} '
                    f'| to={mask_email(recipient_email)} | subject={subject} | error={exc}'
                )
        except Exception as exc:
            status = 'FAILED'
            is_sent = False
            logger.exception(
                f'Email notification failed | user={recipient.username} '
                f'| to={mask_email(recipient_email)} | subject={subject} | error={exc}'
            )

    return _finalize_notification_log(log, status=status, is_sent=is_sent)


def send_sms_notification(recipient, subject, message, *, log_message=None, event_key='', allow_retry=False):
    """
    شبیه‌سازی پیامک برای محیط دانشگاهی (درگاه واقعی متصل نیست).
    پیش از اجرا مالکیت رویداد را رزرو کرده و صادقانه با status='SIMULATED' و is_sent=False ثبت می‌کند.
    """
    phone = (getattr(recipient, 'phone_number', '') or '').strip()
    stored_message = log_message if log_message is not None else message
    final_message = f'[شبیه‌سازی محلی — پیامک واقعی ارسال نشده است] {stored_message}'

    log, acquired = _reserve_notification_log(
        recipient=recipient,
        channel='SMS',
        subject=subject,
        message=final_message,
        event_key=event_key,
        allow_retry=allow_retry,
    )
    if not acquired:
        logger.info(
            f'Duplicate simulated SMS suppressed | event_key={event_key} '
            f'| existing_status={getattr(log, "status", "UNKNOWN")}'
        )
        return log

    if phone:
        status = 'SIMULATED'
        logger.info(
            f'SMS notification simulated (no real gateway connected) | user={recipient.username} '
            f'| phone={mask_phone(phone)} | subject={subject}'
        )
    else:
        status = 'SKIPPED'
        logger.warning(
            f'SMS notification skipped (missing phone_number) | user={recipient.username} | subject={subject}'
        )

    return _finalize_notification_log(log, status=status, is_sent=False, message=final_message)


def set_local_demo_notice(request, *, title, message, link_url=None, link_label=None, code=None):
    """
    ذخیره پیام موقت «حالت تست محلی» در سشن فقط زمانی که DEBUG=True است
    تا لینک تأیید ایمیل یا کد OTP در محیط توسعه بدون سرویس خارجی قابل آزمایش باشد.
    """
    if not settings.DEBUG or request is None or not hasattr(request, 'session'):
        return
    request.session['local_demo_notice'] = {
        'title': title,
        'message': message,
        'link_url': link_url,
        'link_label': link_label,
        'code': code,
    }


def _build_verify_url(token, request=None):
    relative_url = reverse('accounts:verify_email', kwargs={'token': token})
    if request is not None:
        return request.build_absolute_uri(relative_url)
    return relative_url


def issue_email_verification(user, request=None):
    """
    تولید توکن تصادفی امن برای تأیید ایمیل، ذخیره صرفاً هش کلیددار آن در دیتابیس،
    متصل‌کردن توکن به نشانی ایمیل فعلی، باطل‌کردن توکن‌های قبلی و ثبت اعلان ماسک‌شده.
    ترتیب قفل ثابت: CustomUser -> VerificationToken.
    """
    with transaction.atomic():
        locked_user = CustomUser.objects.select_for_update().get(pk=user.pk)
        target_email = (locked_user.email or '').strip().lower()
        VerificationToken.objects.for_user(locked_user).by_type('EMAIL').filter(is_used=False).update(is_used=True)

        raw_token = secrets.token_urlsafe(32)
        token_obj = VerificationToken.objects.create(
            user=locked_user,
            token=hash_verification_token('EMAIL', raw_token),
            token_type='EMAIL',
            target_value=target_email,
        )
    verify_url = _build_verify_url(raw_token, request=request)
    full_name = locked_user.get_full_name() or locked_user.username

    subject = 'تأیید آدرس ایمیل در سامانه اجاره خودرو'
    email_body = (
        f'{full_name} گرامی، سلام!\n\n'
        f'برای تأیید آدرس ایمیل خود در سامانه اجاره خودرو، روی پیوند زیر کلیک کنید:\n'
        f'{verify_url}\n\n'
        f'این پیوند به مدت ۲۴ ساعت معتبر و یک‌بارمصرف است.'
    )
    masked_log = (
        f'پیوند یک‌بارمصرف تأیید ایمیل برای نشانی {mask_email(target_email)} صادر شد '
        '(محتوای پیوند به‌دلیل محرمانگی در تاریخچه ذخیره نمی‌شود).'
    )
    send_email_notification(locked_user, subject, email_body, log_message=masked_log)
    return token_obj, verify_url


def issue_sms_otp(user):
    """
    تولید کد ۶ رقمی یک‌بارمصرف پیامکی (OTP)، ذخیره صرفاً هش کلیددار آن در دیتابیس،
    اتصال به شماره فعلی، باطل‌کردن کدهای قبلی و ثبت اعلان ماسک‌شده (بدون کد خام).
    ترتیب قفل ثابت: CustomUser -> VerificationToken.
    خروجی: (token_obj, raw_otp_code)
    """
    with transaction.atomic():
        locked_user = CustomUser.objects.select_for_update().get(pk=user.pk)
        target_phone = (locked_user.phone_number or '').strip()
        VerificationToken.objects.for_user(locked_user).by_type('SMS').filter(is_used=False).update(is_used=True)

        otp_code = f'{secrets.randbelow(900000) + 100000}'
        token_obj = VerificationToken.objects.create(
            user=locked_user,
            token=hash_verification_token('SMS', otp_code),
            token_type='SMS',
            target_value=target_phone,
        )
    subject = 'کد تأیید شماره همراه (OTP)'
    raw_msg = (
        f'کد تأیید شش‌رقمی شما در سامانه اجاره خودرو: {otp_code}\n'
        f'این کد تا ۱۰ دقیقه معتبر است و حداکثر ۵ تلاش مجاز دارد.'
    )
    masked_log = (
        f'کد تأیید ۶ رقمی یک‌بارمصرف (******) برای شماره {mask_phone(target_phone)} صادر شد '
        '(کد به‌دلیل محرمانگی در تاریخچه ذخیره نمی‌شود).'
    )
    send_sms_notification(locked_user, subject, raw_msg, log_message=masked_log)
    return token_obj, otp_code


def _format_toman(amount):
    return format_toman_persian(amount)


def notify_rental_created(contract):
    """ارسال ایمیل و ثبت شبیه‌سازی پیامک برای ثبت اولیه درخواست اجاره (PENDING)."""
    customer = contract.customer
    car_label = f'{contract.car.short_label}'
    price_str = _format_toman(contract.total_price)
    start_fa = format_jalali_date(contract.start_date)
    end_fa = format_jalali_date(contract.end_date)
    days_fa = to_persian_digits(contract.total_days)

    email_subject = f'ثبت درخواست اجاره خودرو | کد پیگیری {contract.contract_code}'
    email_body = (
        f'{customer.get_full_name() or customer.username} گرامی،\n\n'
        f'درخواست اجاره خودروی «{car_label}» با موفقیت ثبت شد و در صف بررسی مدیر قرار گرفت.\n'
        f'کد پیگیری قرارداد: {contract.contract_code}\n'
        f'بازه زمانی: {start_fa} تا {end_fa} ({days_fa} روز)\n'
        f'مبلغ کل برآوردی (با نرخ ثبت‌شده هنگام درخواست): {price_str} تومان\n'
        f'وضعیت فعلی: در انتظار بررسی مدیر\n'
    )
    sms_body = (
        f'درخواست اجاره {car_label} (کد {contract.contract_code}) '
        f'از {start_fa} تا {end_fa} ثبت شد. مبلغ: {price_str} تومان.'
    )

    send_email_notification(
        customer, email_subject, email_body,
        event_key=f'rental:{contract.pk}:created:EMAIL',
    )
    send_sms_notification(
        customer, 'ثبت درخواست رزرو خودرو', sms_body,
        event_key=f'rental:{contract.pk}:created:SMS',
    )


def notify_rental_approved(contract):
    """ارسال ایمیل و ثبت شبیه‌سازی پیامک تأیید قرارداد (APPROVED) با آدرس محل تحویل."""
    customer = contract.customer
    car_label = f'{contract.car.short_label}'
    price_str = _format_toman(contract.total_price)
    start_fa = format_jalali_date(contract.start_date)
    end_fa = format_jalali_date(contract.end_date)
    days_fa = to_persian_digits(contract.total_days)
    year_fa = to_persian_digits(contract.car.year)
    pickup = contract.car.pickup_address or 'ثبت نشده (با پشتیبانی هماهنگ شود)'
    note_line = f'\nتوضیحات مدیر: {contract.manager_note}' if contract.manager_note else ''

    email_subject = f'تأیید قرارداد اجاره {contract.contract_code}'
    email_body = (
        f'{customer.get_full_name() or customer.username} گرامی،\n\n'
        f'درخواست اجاره شما با کد پیگیری {contract.contract_code} توسط مدیر سامانه تأیید شد.\n'
        f'خودرو: {car_label} (مدل {year_fa})\n'
        f'تاریخ تحویل و عودت: {start_fa} تا {end_fa} ({days_fa} روز)\n'
        f'مبلغ نهایی قرارداد: {price_str} تومان\n'
        f'آدرس محل تحویل خودرو: {pickup}'
        f'{note_line}\n'
    )
    sms_body = (
        f'رزرو {contract.contract_code} ({car_label}) تأیید شد. '
        f'بازه: {start_fa} تا {end_fa} | مبلغ: {price_str} تومان | '
        f'محل تحویل: {pickup}'
    )

    send_email_notification(
        customer, email_subject, email_body,
        event_key=f'rental:{contract.pk}:approved:EMAIL',
    )
    send_sms_notification(
        customer, 'تأیید قرارداد اجاره', sms_body,
        event_key=f'rental:{contract.pk}:approved:SMS',
    )


def notify_rental_rejected(contract):
    """ارسال ایمیل و ثبت شبیه‌سازی پیامک رد درخواست اجاره (REJECTED)."""
    customer = contract.customer
    car_label = f'{contract.car.short_label}'
    reason = contract.manager_note or 'دلیل تکمیلی ثبت نشده است.'

    email_subject = f'نتیجه بررسی درخواست اجاره {contract.contract_code}'
    email_body = (
        f'{customer.get_full_name() or customer.username} گرامی،\n\n'
        f'متأسفانه درخواست اجاره خودروی «{car_label}» با کد پیگیری {contract.contract_code} تأیید نشد.\n'
        f'توضیحات مدیر: {reason}\n'
    )
    sms_body = (
        f'درخواست رزرو {contract.contract_code} ({car_label}) رد شد. '
        f'توضیحات مدیر: {reason}'
    )

    send_email_notification(
        customer, email_subject, email_body,
        event_key=f'rental:{contract.pk}:rejected:EMAIL',
    )
    send_sms_notification(
        customer, 'عدم تأیید درخواست اجاره', sms_body,
        event_key=f'rental:{contract.pk}:rejected:SMS',
    )


def notify_rental_cancelled(contract):
    """ارسال ایمیل و ثبت شبیه‌سازی پیامک لغو قرارداد (CANCELLED) توسط مشتری."""
    customer = contract.customer
    car_label = f'{contract.car.short_label}'

    email_subject = f'لغو قرارداد اجاره {contract.contract_code}'
    email_body = (
        f'{customer.get_full_name() or customer.username} گرامی،\n\n'
        f'قرارداد اجاره خودروی «{car_label}» با کد پیگیری {contract.contract_code} '
        f'بنا بر درخواست شما با موفقیت لغو شد و بازه زمانی خودرو آزاد گردید.\n'
    )
    sms_body = f'قرارداد اجاره {contract.contract_code} ({car_label}) با موفقیت لغو شد.'

    send_email_notification(
        customer, email_subject, email_body,
        event_key=f'rental:{contract.pk}:cancelled:EMAIL',
    )
    send_sms_notification(
        customer, 'لغو قرارداد اجاره', sms_body,
        event_key=f'rental:{contract.pk}:cancelled:SMS',
    )


def notify_rental_completed(contract):
    """ارسال ایمیل و ثبت شبیه‌سازی پیامک اتمام قرارداد و ثبت بازگشت خودرو (COMPLETED)."""
    customer = contract.customer
    car_label = f'{contract.car.short_label}'
    price_str = _format_toman(contract.total_price)
    note_line = f'\nگزارش بازگشت: {contract.manager_note}' if contract.manager_note else ''

    email_subject = f'پایان قرارداد و تحویل خودرو {contract.contract_code}'
    email_body = (
        f'{customer.get_full_name() or customer.username} گرامی،\n\n'
        f'بازگشت خودروی «{car_label}» ثبت و قرارداد شماره {contract.contract_code} به پایان رسید.\n'
        f'مبلغ نهایی قرارداد: {price_str} تومان\n'
        f'وضعیت ثبت‌شده خودرو: {contract.car.get_status_display()}'
        f'{note_line}\n\n'
        f'از همراهی شما با سامانه اجاره خودرو سپاسگزاریم.'
    )
    sms_body = f'قرارداد {contract.contract_code} ({car_label}) پس از تحویل خودرو با موفقیت بسته شد.'

    send_email_notification(
        customer, email_subject, email_body,
        event_key=f'rental:{contract.pk}:completed:EMAIL',
    )
    send_sms_notification(
        customer, 'اتمام قرارداد اجاره', sms_body,
        event_key=f'rental:{contract.pk}:completed:SMS',
    )
