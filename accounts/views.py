import hashlib
import logging
import secrets
from decimal import Decimal
from django.conf import settings
from django.core.cache import cache
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.views.generic import TemplateView
from core.models import NotificationLog
from core.notifications import (
    VERIFICATION_RESEND_COOLDOWN_SECONDS,
    issue_email_verification,
    issue_sms_otp,
    set_local_demo_notice,
)
from core.utils import get_client_ip
from fleet.models import Car
from fleet.utils import get_recently_viewed_cars
from .forms import ProfileUpdateForm, SmsOtpVerifyForm, UserLoginForm, UserRegistrationForm
from .models import MAX_OTP_ATTEMPTS, CustomUser, VerificationToken, hash_verification_token
from rentals.models import RentalContract
from rentals.services import get_fleet_overdue_return_conflicts

logger = logging.getLogger(__name__)
security_logger = logging.getLogger('car_rental.security')


def _is_safe_next_url(request, next_url):
    return bool(
        next_url
        and url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        )
    )


def _login_throttle_key(username, ip):
    raw = f'{(username or "").strip().lower()}|{ip or "unknown"}'
    digest = hashlib.sha256(raw.encode('utf-8')).hexdigest()
    return f'login_fail:{digest}'


def register_view(request):
    """
    نمای ثبت‌نام کاربر جدید (مشتری) با پشتیبانی از بازگشت امن به صفحه مبدأ (next).
    """
    if request.user.is_authenticated:
        return redirect('core:home')

    next_url = request.POST.get('next') or request.GET.get('next') or ''

    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            ip = get_client_ip(request)
            _, verify_url = issue_email_verification(user, request=request)
            set_local_demo_notice(
                request,
                title='حالت تست محلی — لینک تأیید ایمیل',
                message='پیوند تأیید فقط در محیط توسعه نمایش داده می‌شود (ایمیل واقعی ارسال نشده اگر console فعال باشد).',
                link_url=verify_url,
                link_label='تأیید ایمیل کاربری',
            )
            logger.info(f'New customer registered | user_id={user.pk} | username={user.username} | ip={ip}')
            security_logger.info(f'User registration and auto-login | username={user.username} | ip={ip}')
            messages.success(
                request,
                f'خوش آمدید {user.get_full_name() or user.username}! حساب کاربری شما ایجاد و درخواست تأیید ایمیل ثبت شد.'
            )
            if _is_safe_next_url(request, next_url):
                return redirect(next_url)
            return redirect('core:home')
        else:
            logger.warning(
                f'Registration validation failed | fields={list(form.errors.keys())} | ip={get_client_ip(request)}'
            )
            messages.error(request, 'لطفاً خطاهای موجود در فرم را تصحیح فرمایید.')
    else:
        form = UserRegistrationForm()

    return render(request, 'accounts/register.html', {'form': form, 'next': next_url})


def login_view(request):
    """
    نمای ورود به سامانه با پشتیبانی امن از next، گزینه remember_me و محدودیت موقت تلاش ناموفق.
    """
    if request.user.is_authenticated:
        return redirect('core:home')

    next_url = request.POST.get('next') or request.GET.get('next') or ''
    max_attempts = getattr(settings, 'LOGIN_MAX_ATTEMPTS', 5)
    lockout_seconds = getattr(settings, 'LOGIN_LOCKOUT_SECONDS', 300)

    if request.method == 'POST':
        attempted_username = (request.POST.get('username') or '').strip()
        ip = get_client_ip(request)
        throttle_key = _login_throttle_key(attempted_username, ip)
        state = cache.get(throttle_key) or {'count': 0, 'blocked_until': None}
        now_ts = timezone.now().timestamp()

        if state.get('blocked_until') and state['blocked_until'] > now_ts:
            remaining = max(1, int(state['blocked_until'] - now_ts))
            security_logger.warning(
                f'Login throttled | username={attempted_username} | ip={ip} | remaining={remaining}s'
            )
            form = UserLoginForm(request)
            messages.error(
                request,
                f'تعداد تلاش‌های ناموفق ورود بیش از حد مجاز است. لطفاً {remaining} ثانیه دیگر مجدداً تلاش کنید.'
            )
            return render(request, 'accounts/login.html', {'form': form, 'next': next_url}, status=429)

        form = UserLoginForm(request, data=request.POST)
        if form.is_valid():
            cache.delete(throttle_key)
            user = form.get_user()
            login(request, user)
            remember_me = bool(form.cleaned_data.get('remember_me'))
            if remember_me:
                request.session.set_expiry(settings.SESSION_COOKIE_AGE)
            else:
                request.session.set_expiry(0)

            logger.info(f'User logged in | username={user.username} | remember_me={remember_me}')
            security_logger.info(
                f'Login success | username={user.username} | role={user.role} '
                f'| remember_me={remember_me} | ip={ip}'
            )
            messages.success(request, f'{user.get_full_name() or user.username} گرامی، با موفقیت وارد شدید.')
            if _is_safe_next_url(request, next_url):
                return redirect(next_url)
            return redirect('core:home')
        else:
            count = int(state.get('count', 0)) + 1
            blocked_until = now_ts + lockout_seconds if count >= max_attempts else None
            cache.set(throttle_key, {'count': count, 'blocked_until': blocked_until}, timeout=lockout_seconds)
            logger.warning(
                f'Invalid login form submission | username={attempted_username or "unknown"} | ip={ip} | attempts={count}'
            )
            if blocked_until is not None:
                messages.error(
                    request,
                    f'به دلیل {max_attempts} تلاش ناموفق پیاپی، ورود برای این حساب موقتاً به مدت {lockout_seconds} ثانیه محدود شد.'
                )
                return render(request, 'accounts/login.html', {'form': form, 'next': next_url}, status=429)
            messages.error(request, 'نام کاربری یا رمز عبور اشتباه است.')
    else:
        form = UserLoginForm()

    return render(request, 'accounts/login.html', {'form': form, 'next': next_url})


@require_POST
def logout_view(request):
    """
    نمای خروج کاربر از سامانه (فقط با متد POST جهت جلوگیری از CSRF).
    """
    if request.user.is_authenticated:
        username = request.user.username
        ip = get_client_ip(request)
        logout(request)
        logger.info(f'User logged out | username={username}')
        security_logger.info(f'Logout success | username={username} | ip={ip}')
        messages.info(request, 'با موفقیت از حساب کاربری خود خارج شدید.')
    return redirect('core:home')


@login_required
def profile_view(request):
    """
    نمای پروفایل کاربری و ویرایش مشخصات فردی.
    """
    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            logger.info(
                f'Profile updated | username={request.user.username} | changed_fields={form.changed_data}'
            )
            messages.success(request, 'اطلاعات پروفایل شما با موفقیت به‌روزرسانی شد.')
            return redirect('accounts:profile')
        else:
            logger.warning(
                f'Profile update validation failed | username={request.user.username} | fields={list(form.errors.keys())}'
            )
            messages.error(request, 'لطفاً خطاهای فرم پروفایل را برطرف نمایید.')
    else:
        form = ProfileUpdateForm(instance=request.user)

    # خلاصه آخرین رزروهای کاربر
    recent_rentals = RentalContract.objects.for_customer(request.user).with_related().order_by('-created_at')[:5]

    context = {
        'form': form,
        'recent_rentals': recent_rentals,
    }
    return render(request, 'accounts/profile.html', context)


def verify_email_view(request, token):
    """
    تأیید آدرس ایمیل کاربر از طریق توکن هش‌شده یک‌بارمصرف، زمان‌دار و متصل به نشانی صدور.
    """
    token_hash = hash_verification_token('EMAIL', token)
    token_obj = (
        VerificationToken.objects.select_related('user')
        .by_type('EMAIL')
        .filter(token=token_hash)
        .first()
    )
    fallback_redirect = 'accounts:profile' if request.user.is_authenticated else 'accounts:login'

    if not token_obj or not token_obj.is_valid():
        security_logger.warning(
            f'Invalid or expired email verification token attempt | token_found={bool(token_obj)} '
            f'| ip={get_client_ip(request)}'
        )
        messages.error(request, 'پیوند تأیید ایمیل نامعتبر یا منقضی شده است. لطفاً درخواست ارسال مجدد دهید.')
        return redirect(fallback_redirect)

    with transaction.atomic():
        # ترتیب قفل ثابت سراسری: CustomUser -> VerificationToken جهت جلوگیری از deadlock
        locked_user = CustomUser.objects.select_for_update().get(pk=token_obj.user_id)
        locked_token = VerificationToken.objects.select_for_update(of=('self',)).get(pk=token_obj.pk)
        current_email = (locked_user.email or '').strip().lower()

        if not locked_token.is_valid():
            messages.error(request, 'این پیوند تأیید قبلاً استفاده شده یا منقضی گردیده است.')
            return redirect(fallback_redirect)

        if locked_token.target_value and locked_token.target_value != current_email:
            locked_token.is_used = True
            locked_token.save(update_fields=['is_used'])
            security_logger.warning(
                f'Email verification token destination mismatch | user={locked_user.username} | ip={get_client_ip(request)}'
            )
            messages.error(request, 'این پیوند متعلق به نشانی ایمیل قبلی است و با ایمیل فعلی مطابقت ندارد. لطفاً پیوند جدید دریافت کنید.')
            return redirect(fallback_redirect)

        locked_token.is_used = True
        locked_token.save(update_fields=['is_used'])
        VerificationToken.objects.for_user(locked_user).by_type('EMAIL').filter(is_used=False).update(is_used=True)

        locked_user.is_email_verified = True
        locked_user.save(update_fields=['is_email_verified'])

    logger.info(f'Email verified successfully | user={locked_user.username}')
    messages.success(request, 'آدرس ایمیل شما با موفقیت تأیید شد.')
    return redirect(fallback_redirect)


@login_required
@require_POST
def resend_email_verification_view(request):
    """
    ارسال مجدد ایمیل تأیید با محدودیت زمانی جهت جلوگیری از سوءاستفاده (Rate Limit).
    """
    next_url = request.POST.get('next', '')
    safe_redirect = next_url if _is_safe_next_url(request, next_url) else 'accounts:profile'

    if request.user.is_email_verified:
        messages.info(request, 'ایمیل شما قبلاً تأیید شده است.')
        return redirect(safe_redirect)

    latest_token = (
        VerificationToken.objects.for_user(request.user)
        .by_type('EMAIL')
        .order_by('-created_at')
        .first()
    )
    if latest_token:
        elapsed = (timezone.now() - latest_token.created_at).total_seconds()
        if elapsed < VERIFICATION_RESEND_COOLDOWN_SECONDS:
            remaining = max(1, int(VERIFICATION_RESEND_COOLDOWN_SECONDS - elapsed))
            logger.warning(f'Email verification resend throttled | user={request.user.username} | remaining={remaining}s')
            messages.warning(
                request,
                f'برای جلوگیری از ارسال مکرر، لطفاً {remaining} ثانیه دیگر مجدداً درخواست ارسال ایمیل دهید.'
            )
            return redirect(safe_redirect)

    _, verify_url = issue_email_verification(request.user, request=request)
    set_local_demo_notice(
        request,
        title='حالت تست محلی — لینک تأیید ایمیل',
        message='پیوند تأیید فقط در محیط توسعه نمایش داده می‌شود.',
        link_url=verify_url,
        link_label='تأیید ایمیل کاربری',
    )
    logger.info(f'Email verification resent | user={request.user.username}')
    messages.success(request, 'درخواست جدید تأیید ایمیل ثبت شد.')
    return redirect(safe_redirect)


@login_required
def verify_sms_view(request):
    """
    نمای ارسال و بررسی کد تأیید پیامکی ۶ رقمی (OTP — شبیه‌سازی محلی در توسعه).
    کد خام هرگز از دیتابیس خوانده نمی‌شود و فقط هش کلیددار آن مقایسه می‌گردد.
    """
    if request.user.is_phone_verified:
        messages.info(request, 'شماره همراه شما قبلاً تأیید شده است.')
        return redirect('accounts:profile')

    current_phone = (request.user.phone_number or '').strip()
    active_token = (
        VerificationToken.objects.for_user(request.user)
        .by_type('SMS')
        .valid()
        .filter(target_value=current_phone)
        .order_by('-created_at')
        .first()
    )
    form = SmsOtpVerifyForm()

    if request.method == 'POST':
        action = request.POST.get('action', 'verify')
        if action == 'send':
            with transaction.atomic():
                locked_user = CustomUser.objects.select_for_update().get(pk=request.user.pk)
                if locked_user.is_phone_verified:
                    messages.info(request, 'شماره همراه شما قبلاً تأیید شده است.')
                    return redirect('accounts:profile')
                current_phone = (locked_user.phone_number or '').strip()
                latest_sms = (
                    VerificationToken.objects.for_user(locked_user)
                    .by_type('SMS')
                    .order_by('-created_at')
                    .first()
                )
                if latest_sms:
                    elapsed = (timezone.now() - latest_sms.created_at).total_seconds()
                    if elapsed < VERIFICATION_RESEND_COOLDOWN_SECONDS and latest_sms.is_valid() and latest_sms.target_value == current_phone:
                        remaining = max(1, int(VERIFICATION_RESEND_COOLDOWN_SECONDS - elapsed))
                        messages.warning(
                            request,
                            f'کد قبلی هنوز معتبر است. برای دریافت کد جدید {remaining} ثانیه صبر کنید.'
                        )
                        return redirect('accounts:verify_sms')

                active_token, raw_otp = issue_sms_otp(locked_user)
            if settings.DEBUG:
                request.session['local_demo_sms_code'] = raw_otp
            set_local_demo_notice(
                request,
                title='حالت تست محلی — کد تأیید پیامکی (شبیه‌سازی)',
                message='پیامک واقعی ارسال نشده است؛ این کد فقط برای آزمایش در حالت DEBUG=True نمایش داده می‌شود.',
                code=raw_otp,
            )
            logger.info(f'SMS OTP issued (simulated) | user={request.user.username}')
            messages.success(request, 'کد تأیید ۶ رقمی صادر شد (در محیط توسعه شبیه‌سازی می‌شود).')
            return redirect('accounts:verify_sms')

        form = SmsOtpVerifyForm(request.POST)
        if form.is_valid():
            entered_otp = form.cleaned_data['otp_code']
            entered_hash = hash_verification_token('SMS', entered_otp)
            with transaction.atomic():
                # ترتیب قفل ثابت: CustomUser -> VerificationToken
                locked_user = CustomUser.objects.select_for_update().get(pk=request.user.pk)
                locked_phone = (locked_user.phone_number or '').strip()
                locked_token = (
                    VerificationToken.objects.for_user(locked_user)
                    .by_type('SMS')
                    .valid()
                    .filter(target_value=locked_phone)
                    .select_for_update()
                    .order_by('-created_at')
                    .first()
                )
                if not locked_token or not locked_token.is_valid():
                    security_logger.warning(
                        f'SMS OTP verification failed (no active token) | user={locked_user.username} '
                        f'| ip={get_client_ip(request)}'
                    )
                    messages.error(request, 'کد تأیید فعالی یافت نشد یا منقضی شده است. لطفاً کد جدید دریافت کنید.')
                    active_token = None
                elif locked_token.target_value and locked_token.target_value != locked_phone:
                    locked_token.is_used = True
                    locked_token.save(update_fields=['is_used'])
                    messages.error(request, 'این کد متعلق به شماره قبلی است. لطفاً کد جدید دریافت کنید.')
                    active_token = None
                elif secrets.compare_digest(locked_token.token, entered_hash):
                    locked_token.is_used = True
                    locked_token.save(update_fields=['is_used'])
                    VerificationToken.objects.for_user(locked_user).by_type('SMS').filter(is_used=False).update(is_used=True)
                    locked_user.is_phone_verified = True
                    locked_user.save(update_fields=['is_phone_verified'])
                    request.user.is_phone_verified = True
                    request.session.pop('local_demo_sms_code', None)
                    logger.info(f'Phone verified via SMS OTP | user={locked_user.username}')
                    messages.success(request, 'شماره همراه شما با موفقیت تأیید شد.')
                    return redirect('accounts:profile')
                else:
                    locked_token.register_failed_attempt()
                    remaining_attempts = max(0, MAX_OTP_ATTEMPTS - locked_token.failed_attempts)
                    security_logger.warning(
                        f'Invalid SMS OTP entered | user={locked_user.username} '
                        f'| failed_attempts={locked_token.failed_attempts} | ip={get_client_ip(request)}'
                    )
                    if remaining_attempts == 0:
                        request.session.pop('local_demo_sms_code', None)
                        messages.error(
                            request,
                            'به دلیل ورود مکرر کد اشتباه، این کد باطل شد. لطفاً درخواست کد جدید بدهید.'
                        )
                        active_token = None
                    else:
                        active_token = locked_token
                        messages.error(
                            request,
                            f'کد واردشده نادرست است. ({remaining_attempts} تلاش دیگر باقی‌مانده است)'
                        )

    context = {
        'form': form,
        'active_token': active_token,
        'demo_otp_code': request.session.get('local_demo_sms_code') if (settings.DEBUG and active_token) else None,
    }
    return render(request, 'accounts/verify_sms.html', context)


@login_required
def dashboard_redirect_view(request):
    """
    مسیریابی هوشمند داشبورد بر اساس نقش کاربر (مدیر یا مشتری).
    """
    if getattr(request.user, 'is_manager', False):
        return redirect('accounts:manager_dashboard')
    return redirect('accounts:customer_dashboard')


class CustomerDashboardView(LoginRequiredMixin, TemplateView):
    """
    داشبورد اختصاصی مشتری شامل شاخص‌های قراردادها، وضعیت تأیید ایمیل/موبایل،
    رزروهای اخیر، اعلان‌ها و خودروهای اخیراً مشاهده‌شده.
    """
    template_name = 'accounts/customer_dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        contracts_qs = RentalContract.objects.for_customer(user)

        today = timezone.localdate()
        stats = contracts_qs.aggregate(
            total=Count('id'),
            approved=Count('id', filter=Q(status='APPROVED')),
            pending=Count('id', filter=Q(status='PENDING', start_date__gte=today)),
            completed=Count('id', filter=Q(status='COMPLETED')),
            total_contract_value=Coalesce(
                Sum('total_price', filter=Q(status__in=['APPROVED', 'COMPLETED'])),
                Decimal('0'),
            ),
        )

        context.update({
            'stats': stats,
            'recent_contracts': contracts_qs.with_related().order_by('-created_at')[:6],
            'recent_notifications': NotificationLog.objects.for_user(user).recent(8),
            'recently_viewed_cars': get_recently_viewed_cars(self.request.session),
        })
        return context


class ManagerDashboardView(LoginRequiredMixin, PermissionRequiredMixin, TemplateView):
    """
    داشبورد مدیریتی و اجرایی ویژه مدیران سامانه با کنترل دسترسی مبتنی بر نقش و مجوزهای جنگو.
    """
    template_name = 'accounts/manager_dashboard.html'
    permission_required = ('fleet.can_manage_fleet', 'rentals.can_review_rental')
    raise_exception = True

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not getattr(request.user, 'is_manager', False):
            security_logger.warning(
                f'Unauthorized manager-dashboard access attempt | user={request.user.username} '
                f'| role={getattr(request.user, "role", "UNKNOWN")} | ip={get_client_ip(request)}'
            )
            raise PermissionDenied('دسترسی غیرمجاز: این داشبورد مخصوص مدیران سامانه است.')
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()

        fleet_stats = {
            'total': Car.objects.count(),
            'available': Car.objects.available(today=today).count(),
            'rented': Car.objects.rented(today=today).count(),
            'maintenance': Car.objects.in_maintenance().count(),
        }
        rental_stats = RentalContract.objects.aggregate(
            total=Count('id'),
            pending=Count('id', filter=Q(status='PENDING', start_date__gte=today)),
            expired_pending=Count('id', filter=Q(status='PENDING', start_date__lt=today)),
            approved=Count('id', filter=Q(status='APPROVED')),
            overdue=Count('id', filter=Q(status='APPROVED', end_date__lte=today)),
            completed=Count('id', filter=Q(status='COMPLETED')),
            rejected=Count('id', filter=Q(status='REJECTED')),
            cancelled=Count('id', filter=Q(status='CANCELLED')),
            total_contract_value=Coalesce(
                Sum('total_price', filter=Q(status__in=['APPROVED', 'COMPLETED'])),
                Decimal('0'),
            ),
        )
        total_customers = CustomUser.objects.customers().count()

        fleet_total = fleet_stats['total'] or 1
        fleet_percentages = {
            'available': round((fleet_stats['available'] * 100) / fleet_total),
            'rented': round((fleet_stats['rented'] * 100) / fleet_total),
            'maintenance': round((fleet_stats['maintenance'] * 100) / fleet_total),
        }

        context.update({
            'fleet_stats': fleet_stats,
            'rental_stats': rental_stats,
            'total_customers': total_customers,
            'fleet_percentages': fleet_percentages,
            'pending_contracts': RentalContract.objects.active_pending(today=today).with_related().order_by('created_at')[:6],
            'overdue_conflicts': get_fleet_overdue_return_conflicts(today=today),
            'recent_notifications': NotificationLog.objects.select_related('recipient').recent(10),
            'chart_payload': {
                'fleet_labels': ['قابل اجاره', 'اجاره شده', 'در تعمیرگاه'],
                'fleet_values': [
                    fleet_stats['available'],
                    fleet_stats['rented'],
                    fleet_stats['maintenance'],
                ],
                'rental_labels': ['در انتظار معتبر', 'تأیید شده', 'پایان یافته', 'رد شده', 'لغو شده'],
                'rental_values': [
                    rental_stats['pending'],
                    rental_stats['approved'],
                    rental_stats['completed'],
                    rental_stats['rejected'],
                    rental_stats['cancelled'],
                ],
            },
        })
        return context
