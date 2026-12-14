import logging
from django.shortcuts import render, redirect
from django.db.models import Count, Q
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from core.utils import get_client_ip
from fleet.models import Car, CarBrand
from fleet.utils import CONSENT_COOKIE_MAX_AGE, build_cookie_kwargs, get_recently_viewed_cars
from rentals.models import RentalContract
from fleet.forms import CarSearchFilterForm

logger = logging.getLogger(__name__)
security_logger = logging.getLogger('car_rental.security')


def home_view(request):
    """
    نمای صفحه اصلی سامانه شامل بخش هیرو، جستجوی سریع، خودروهای منتخب و اخیراً مشاهده‌شده.
    """
    featured_cars = Car.objects.available().with_related().order_by('-created_at')[:6]
    brands = CarBrand.objects.with_available_car_count()[:8]
    recently_viewed_cars = get_recently_viewed_cars(request.session)

    # آمار کلیدی سامانه
    car_stats = Car.objects.aggregate(
        total=Count('id'),
        available=Count('id', filter=Q(status='AVAILABLE')),
    )
    total_rentals_count = RentalContract.objects.count()

    search_form = CarSearchFilterForm()

    viewer = request.user.username if getattr(request.user, 'is_authenticated', False) else 'anonymous'
    logger.info(
        f'Home page rendered | user={viewer} | featured_count={len(featured_cars)} '
        f'| recently_viewed={len(recently_viewed_cars)}'
    )

    context = {
        'featured_cars': featured_cars,
        'brands': brands,
        'recently_viewed_cars': recently_viewed_cars,
        'total_cars_count': car_stats['total'],
        'available_cars_count': car_stats['available'],
        'total_rentals_count': total_rentals_count,
        'search_form': search_form,
    }
    return render(request, 'core/home.html', context)


@require_POST
def accept_cookies_view(request):
    """
    ثبت کوکی پذیرش اطلاعیه کوکی‌ها (cookie_consent=accepted) با بازگشت امن به صفحه مبدأ.
    """
    next_url = request.POST.get('next', '')
    if not (
        next_url
        and url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        )
    ):
        next_url = 'core:home'

    viewer = request.user.username if getattr(request.user, 'is_authenticated', False) else 'anonymous'
    logger.info(f'Cookie consent accepted | user={viewer}')

    response = redirect(next_url)
    response.set_cookie(
        'cookie_consent',
        'accepted',
        **build_cookie_kwargs(max_age=CONSENT_COOKIE_MAX_AGE),
    )
    return response


def custom_403_view(request, exception=None):
    """
    صفحه اختصاصی خطای ۴۰۳ (عدم دسترسی مجاز) با ثبت رویداد امنیتی.
    """
    user = getattr(request, 'user', None)
    username = user.username if getattr(user, 'is_authenticated', False) else 'anonymous'
    security_logger.warning(
        f'403 Forbidden handler triggered | user={username} | path={request.path} '
        f'| ip={get_client_ip(request)} | reason={exception}'
    )
    return render(request, '403.html', {'exception': exception}, status=403)


def custom_404_view(request, exception=None):
    """
    صفحه اختصاصی خطای ۴۰۴ (صفحه یافت نشد) مطابق سیستم طراحی سامانه.
    """
    return render(request, '404.html', {'request_path': request.path}, status=404)
