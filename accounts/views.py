import logging
from django.conf import settings
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from core.utils import get_client_ip
from .forms import UserRegistrationForm, UserLoginForm, ProfileUpdateForm
from rentals.models import RentalContract

logger = logging.getLogger(__name__)
security_logger = logging.getLogger('car_rental.security')


def register_view(request):
    """
    نمای ثبت‌نام کاربر جدید (مشتری).
    """
    if request.user.is_authenticated:
        return redirect('core:home')

    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            ip = get_client_ip(request)
            logger.info(f'New customer registered | user_id={user.pk} | username={user.username} | ip={ip}')
            security_logger.info(f'User registration and auto-login | username={user.username} | ip={ip}')
            messages.success(request, f'خوش آمدید {user.get_full_name() or user.username}! حساب کاربری شما با موفقیت ایجاد شد.')
            return redirect('core:home')
        else:
            logger.warning(
                f'Registration validation failed | fields={list(form.errors.keys())} | ip={get_client_ip(request)}'
            )
            messages.error(request, 'لطفاً خطاهای موجود در فرم را تصحیح فرمایید.')
    else:
        form = UserRegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    """
    نمای ورود به سامانه با پشتیبانی امن از بازگشت به صفحه قبلی (next) و گزینه مرا به خاطر بسپار.
    """
    if request.user.is_authenticated:
        return redirect('core:home')

    next_url = request.POST.get('next') or request.GET.get('next') or ''

    if request.method == 'POST':
        form = UserLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            remember_me = bool(form.cleaned_data.get('remember_me'))
            if remember_me:
                request.session.set_expiry(settings.SESSION_COOKIE_AGE)
            else:
                request.session.set_expiry(0)

            ip = get_client_ip(request)
            logger.info(f'User logged in | username={user.username} | remember_me={remember_me}')
            security_logger.info(
                f'Login success | username={user.username} | role={user.role} '
                f'| remember_me={remember_me} | ip={ip}'
            )
            messages.success(request, f'{user.get_full_name() or user.username} گرامی، با موفقیت وارد شدید.')
            if next_url and url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)
            return redirect('core:home')
        else:
            attempted_username = request.POST.get('username', 'unknown')
            logger.warning(f'Invalid login form submission | username={attempted_username} | ip={get_client_ip(request)}')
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
