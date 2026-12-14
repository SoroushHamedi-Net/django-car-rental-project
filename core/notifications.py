import logging
import secrets
from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse
from accounts.models import VerificationToken
from .models import NotificationLog

logger = logging.getLogger('core')

VERIFICATION_RESEND_COOLDOWN_SECONDS = 60


def send_email_notification(recipient, subject, message, *, html_message=None):
    """
    ارسال ایمیل از طریق django.core.mail و ثبت نتیجه آن در NotificationLog.
    در صورت نبود ایمیل یا بروز خطا، خطا در لاگ ثبت و رکورد ناموفق ذخیره می‌شود.
    """
    recipient_email = (getattr(recipient, 'email', '') or '').strip()
    is_sent = False

    if not recipient_email:
        logger.warning(
            f'Email notification skipped (missing email) | user={recipient.username} | subject={subject}'
        )
    else:
        try:
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[recipient_email],
                html_message=html_message,
                fail_silently=False,
            )
            is_sent = True
            logger.info(
                f'Email notification dispatched | user={recipient.username} | to={recipient_email} | subject={subject}'
            )
        except Exception as exc:
            logger.exception(
                f'Email notification failed | user={recipient.username} | to={recipient_email} '
                f'| subject={subject} | error={exc}'
            )

    return NotificationLog.objects.create(
        recipient=recipient,
        channel='EMAIL',
        subject=subject[:200],
        message=message,
        is_sent=is_sent,
    )


def send_sms_notification(recipient, subject, message):
    """
    ارسال شبیه‌سازی‌شده پیامک (مناسب محیط توسعه محلی) و ثبت قطعی آن در NotificationLog.
    """
    phone = (getattr(recipient, 'phone_number', '') or '').strip()
    is_sent = bool(phone)

    if is_sent:
        logger.info(
            f'SMS notification dispatched (local gateway) | user={recipient.username} '
            f'| phone={phone} | subject={subject}'
        )
    else:
        logger.warning(
            f'SMS notification skipped (missing phone_number) | user={recipient.username} | subject={subject}'
        )

    return NotificationLog.objects.create(
        recipient=recipient,
        channel='SMS',
        subject=subject[:200],
        message=message,
        is_sent=is_sent,
    )


def set_local_demo_notice(request, *, title, message, link_url=None, link_label=None, code=None):
    """
    ذخیره پیام موقت «حالت تست محلی» در سشن فقط زمانی که DEBUG=True است
    تا لینک تأیید ایمیل یا کد OTP ۶ رقمی در ارائه کلاسی بلافاصله قابل مشاهده باشد.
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
    تولید توکن تصادفی ایمن برای تأیید ایمیل، باطل‌کردن توکن‌های قبلی،
    ارسال ایمیل و ثبت گزارش در NotificationLog.
    """
    VerificationToken.objects.for_user(user).by_type('EMAIL').filter(is_used=False).update(is_used=True)

    raw_token = secrets.token_urlsafe(32)
    token_obj = VerificationToken.objects.create(
        user=user,
        token=raw_token,
        token_type='EMAIL',
    )
    verify_url = _build_verify_url(raw_token, request=request)
    full_name = user.get_full_name() or user.username

    subject = 'تأیید آدرس ایمیل در سامانه اجاره خودرو'
    message = (
        f'{full_name} گرامی، سلام!\n\n'
        f'برای تکمیل ثبت‌نام و تأیید آدرس ایمیل خود در سامانه اجاره خودرو، روی پیوند زیر کلیک کنید:\n'
        f'{verify_url}\n\n'
        f'این پیوند به مدت ۲۴ ساعت معتبر و یک‌بارمصرف است.'
    )
    send_email_notification(user, subject, message)
    return token_obj, verify_url


def issue_sms_otp(user):
    """
    تولید کد ۶ رقمی یک‌بارمصرف پیامکی (OTP)، باطل‌کردن کدهای قبلی
    و ثبت پیامک در NotificationLog.
    """
    VerificationToken.objects.for_user(user).by_type('SMS').filter(is_used=False).update(is_used=True)

    otp_code = f'{secrets.randbelow(900000) + 100000}'
    token_obj = VerificationToken.objects.create(
        user=user,
        token=otp_code,
        token_type='SMS',
    )
    subject = 'کد تأیید شماره همراه (OTP)'
    message = (
        f'کد تأیید شش‌رقمی شما در سامانه اجاره خودرو: {otp_code}\n'
        f'این کد تا ۱۰ دقیقه معتبر است و حداکثر ۵ بار امکان ورود آن وجود دارد.'
    )
    send_sms_notification(user, subject, message)
    return token_obj


def _format_toman(amount):
    try:
        return f'{int(amount):,}'
    except (TypeError, ValueError):
        return str(amount)


def notify_rental_created(contract):
    """ارسال ایمیل و پیامک تأیید ثبت اولیه درخواست اجاره (PENDING) به مشتری."""
    customer = contract.customer
    car_label = f'{contract.car.brand.name} {contract.car.model_name}'
    price_str = _format_toman(contract.total_price)

    email_subject = f'ثبت درخواست اجاره خودرو | کد پیگیری {contract.contract_code}'
    email_body = (
        f'{customer.get_full_name() or customer.username} گرامی،\n\n'
        f'درخواست اجاره خودروی «{car_label}» با موفقیت ثبت شد و در صف بررسی مدیر قرار گرفت.\n'
        f'کد پیگیری قرارداد: {contract.contract_code}\n'
        f'بازه زمانی: {contract.start_date} تا {contract.end_date} ({contract.total_days} روز)\n'
        f'مبلغ کل برآوردی: {price_str} تومان\n'
        f'وضعیت فعلی: در انتظار بررسی مدیر\n'
    )
    sms_body = (
        f'درخواست اجاره {car_label} (کد {contract.contract_code}) '
        f'از {contract.start_date} تا {contract.end_date} ثبت شد. مبلغ: {price_str} تومان.'
    )

    send_email_notification(customer, email_subject, email_body)
    send_sms_notification(customer, 'ثبت درخواست رزرو خودرو', sms_body)


def notify_rental_approved(contract):
    """ارسال ایمیل و پیامک تأیید قرارداد اجاره (APPROVED) با جزئیات کامل و آدرس تحویل."""
    customer = contract.customer
    car_label = f'{contract.car.brand.name} {contract.car.model_name}'
    price_str = _format_toman(contract.total_price)
    note_line = f'\nتوضیحات مدیر: {contract.manager_note}' if contract.manager_note else ''

    email_subject = f'تأیید قرارداد اجاره {contract.contract_code}'
    email_body = (
        f'{customer.get_full_name() or customer.username} گرامی،\n\n'
        f'درخواست اجاره شما با کد پیگیری {contract.contract_code} توسط مدیر سامانه تأیید شد.\n'
        f'خودرو: {car_label} (مدل {contract.car.year})\n'
        f'تاریخ تحویل و عودت: {contract.start_date} تا {contract.end_date} ({contract.total_days} روز)\n'
        f'مبلغ نهایی قرارداد: {price_str} تومان\n'
        f'آدرس محل تحویل خودرو: {contract.car.pickup_address}'
        f'{note_line}\n'
    )
    sms_body = (
        f'رزرو {contract.contract_code} ({car_label}) تأیید شد. '
        f'بازه: {contract.start_date} تا {contract.end_date} | مبلغ: {price_str} تومان | '
        f'محل تحویل: {contract.car.pickup_address}'
    )

    send_email_notification(customer, email_subject, email_body)
    send_sms_notification(customer, 'تأیید قرارداد اجاره', sms_body)


def notify_rental_rejected(contract):
    """ارسال ایمیل و پیامک رد درخواست اجاره (REJECTED) به همراه یادداشت مدیر."""
    customer = contract.customer
    car_label = f'{contract.car.brand.name} {contract.car.model_name}'
    reason = contract.manager_note or 'دلیل تکمیلی ثبت نشده است.'

    email_subject = f'نتیجه بررسی درخواست اجاره {contract.contract_code}'
    email_body = (
        f'{customer.get_full_name() or customer.username} گرامی،\n\n'
        f'متأسفانه درخواست اجاره خودروی «{car_label}» با کد پیگیری {contract.contract_code} تأیید نشد.\n'
        f'توضیحات / علت اعلام‌شده توسط مدیر: {reason}\n'
    )
    sms_body = (
        f'درخواست رزرو {contract.contract_code} ({car_label}) رد شد. '
        f'توضیحات مدیر: {reason}'
    )

    send_email_notification(customer, email_subject, email_body)
    send_sms_notification(customer, 'عدم تأیید درخواست اجاره', sms_body)


def notify_rental_cancelled(contract):
    """ارسال ایمیل و پیامک تأیید لغو قرارداد (CANCELLED) توسط مشتری."""
    customer = contract.customer
    car_label = f'{contract.car.brand.name} {contract.car.model_name}'

    email_subject = f'لغو قرارداد اجاره {contract.contract_code}'
    email_body = (
        f'{customer.get_full_name() or customer.username} گرامی،\n\n'
        f'قرارداد اجاره خودروی «{car_label}» با کد پیگیری {contract.contract_code} '
        f'بنا بر درخواست شما با موفقیت لغو شد و خودرو در تقویم ناوگان آزاد گردید.\n'
    )
    sms_body = (
        f'قرارداد اجاره {contract.contract_code} ({car_label}) با موفقیت لغو شد.'
    )

    send_email_notification(customer, email_subject, email_body)
    send_sms_notification(customer, 'لغو قرارداد اجاره', sms_body)


def notify_rental_completed(contract):
    """ارسال ایمیل و پیامک اتمام قرارداد و ثبت بازگشت خودرو (COMPLETED)."""
    customer = contract.customer
    car_label = f'{contract.car.brand.name} {contract.car.model_name}'
    price_str = _format_toman(contract.total_price)
    note_line = f'\nگزارش بازرسی: {contract.manager_note}' if contract.manager_note else ''

    email_subject = f'پایان قرارداد و تحویل خودرو {contract.contract_code}'
    email_body = (
        f'{customer.get_full_name() or customer.username} گرامی،\n\n'
        f'بازگشت خودروی «{car_label}» ثبت و قرارداد شماره {contract.contract_code} با موفقیت به پایان رسید.\n'
        f'مبلغ نهایی تسویه: {price_str} تومان\n'
        f'وضعیت ثبت‌شده خودرو: {contract.car.get_status_display()}'
        f'{note_line}\n\n'
        f'از اعتماد شما به سامانه اجاره خودرو سپاسگزاریم.'
    )
    sms_body = (
        f'قرارداد {contract.contract_code} ({car_label}) پس از تحویل خودرو با موفقیت بسته شد. '
        f'سپاس از همراهی شما.'
    )

    send_email_notification(customer, email_subject, email_body)
    send_sms_notification(customer, 'اتمام قرارداد اجاره', sms_body)
