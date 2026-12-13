import logging
from urllib.parse import urlencode
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Max, Min, ProtectedError, Q
from django.http import JsonResponse
from django.template.loader import render_to_string
from django.views.decorators.http import require_POST
from accounts.decorators import manager_required
from .models import Car, CarBrand
from .forms import CarForm, CarStatusUpdateForm, CarSearchFilterForm, BrandForm
from .utils import (
    SORT_OPTIONS,
    build_cookie_kwargs,
    get_last_search_dates,
    get_last_search_summary,
    get_recently_viewed_cars,
    record_recently_viewed_car,
    resolve_sort_by,
    resolve_view_mode,
    save_last_search,
)
from rentals.forms import RentalRequestForm

logger = logging.getLogger(__name__)

SEARCH_PARAM_KEYS = ('brand', 'model_query', 'min_price', 'max_price', 'capacity', 'start_date', 'end_date')
FLEET_PAGE_SIZE = 6


def car_list_view(request):
    """
    نمای لیست ناوگان خودروها به همراه صفحه‌بندی، فیلتر محدوده قیمت، ذخیره آخرین جستجو در سشن،
    ذخیره ترجیحات نمایش در کوکی و پشتیبانی از فیلتر/مرتب‌سازی زنده AJAX.
    """
    if request.GET.get('clear_search') == '1':
        request.session.pop('last_search', None)
        messages.info(request, 'فیلترهای جستجوی ذخیره‌شده پاک شدند.')
        return redirect('fleet:car_list')

    view_mode, set_view_cookie = resolve_view_mode(request)
    sort_by, set_sort_cookie = resolve_sort_by(request)

    query_data = request.GET.copy()
    if query_data.get('q') and not query_data.get('model_query'):
        query_data['model_query'] = query_data['q']

    cars = Car.objects.with_related()
    has_search_params = any(query_data.get(k) for k in SEARCH_PARAM_KEYS)
    form = CarSearchFilterForm(query_data if has_search_params else None)

    if form.is_bound and form.is_valid():
        brand = form.cleaned_data.get('brand')
        model_query = form.cleaned_data.get('model_query')
        min_price = form.cleaned_data.get('min_price')
        max_price = form.cleaned_data.get('max_price')
        capacity = form.cleaned_data.get('capacity')
        start_date = form.cleaned_data.get('start_date')
        end_date = form.cleaned_data.get('end_date')

        cars = (
            cars.by_brand(brand)
            .search(model_query)
            .price_range(min_price=min_price, max_price=max_price)
            .min_capacity(capacity)
            .available_for_dates(start_date, end_date)
        )
        save_last_search(request.session, form.cleaned_data)

    sort_field = SORT_OPTIONS[sort_by][0]
    cars = cars.order_by(sort_field)

    active_filter_params = {
        k: query_data.get(k)
        for k in SEARCH_PARAM_KEYS
        if query_data.get(k)
    }
    paginator = Paginator(cars, FLEET_PAGE_SIZE)
    page_obj = paginator.get_page(request.GET.get('page'))
    total_results = paginator.count

    price_bounds = Car.objects.aggregate(
        min_bound=Min('daily_price'),
        max_bound=Max('daily_price'),
    )
    min_price_bound = int(price_bounds['min_bound'] or 500000)
    max_price_bound = int(price_bounds['max_bound'] or 20000000)
    if max_price_bound <= min_price_bound:
        max_price_bound = min_price_bound + 5000000

    pagination_params = {**active_filter_params, 'view': view_mode, 'sort': sort_by}
    pagination_query = urlencode(pagination_params)

    if active_filter_params:
        logger.info(
            f'Fleet search executed | filters={active_filter_params} | sort={sort_by} '
            f'| view={view_mode} | page={page_obj.number} | results={total_results}'
        )
    else:
        logger.debug(
            f'Fleet list viewed without filters | sort={sort_by} | view={view_mode} '
            f'| page={page_obj.number} | results={total_results}'
        )

    context = {
        'cars': page_obj,
        'page_obj': page_obj,
        'form': form,
        'total_results': total_results,
        'view_mode': view_mode,
        'sort_by': sort_by,
        'sort_options': SORT_OPTIONS,
        'filter_query': urlencode(active_filter_params),
        'pagination_query': pagination_query,
        'has_active_filters': bool(active_filter_params),
        'last_search': get_last_search_summary(request.session),
        'min_price_bound': min_price_bound,
        'max_price_bound': max_price_bound,
    }

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        results_html = render_to_string('partials/_car_grid_results.html', context, request=request)
        response = JsonResponse({
            'html': results_html,
            'total_results': total_results,
            'page_number': page_obj.number,
            'num_pages': paginator.num_pages,
            'view_mode': view_mode,
            'sort_by': sort_by,
            'filter_query': context['filter_query'],
            'has_active_filters': context['has_active_filters'],
        })
    else:
        response = render(request, 'fleet/car_list.html', context)

    cookie_kwargs = build_cookie_kwargs()
    if set_view_cookie:
        response.set_cookie('car_view_mode', view_mode, **cookie_kwargs)
    if set_sort_cookie:
        response.set_cookie('car_sort_by', sort_by, **cookie_kwargs)

    return response


def car_detail_view(request, pk):
    """
    نمای جزییات مشخصات کامل خودرو، ثبت در لیست اخیراً مشاهده‌شده و پیش‌پرکردن تاریخ رزرو از سشن.
    """
    car = get_object_or_404(Car.objects.with_related(), pk=pk)
    viewer = request.user.username if getattr(request.user, 'is_authenticated', False) else 'anonymous'
    logger.info(f'Car detail viewed | car_id={car.pk} | model={car.brand.name} {car.model_name} | viewer={viewer}')

    # ثبت خودرو در لیست اخیراً مشاهده‌شده در سشن (حداکثر ۴ خودرو)
    record_recently_viewed_car(request.session, car.pk)

    initial_dates = get_last_search_dates(request.session)
    rental_form = RentalRequestForm(car=car, initial=initial_dates or None)
    similar_cars = Car.objects.with_related().by_brand(car.brand).exclude(pk=car.pk)[:3]
    recently_viewed_cars = get_recently_viewed_cars(request.session, exclude_pk=car.pk)

    context = {
        'car': car,
        'rental_form': rental_form,
        'similar_cars': similar_cars,
        'recently_viewed_cars': recently_viewed_cars,
        'prefilled_from_search': bool(initial_dates),
    }
    return render(request, 'fleet/car_detail.html', context)


@manager_required(redirect_to='fleet:car_list', error_message='دسترسی غیرمجاز: این بخش مخصوص مدیران سامانه است.')
@permission_required('fleet.can_manage_fleet', raise_exception=True)
def manager_car_list_view(request):
    """
    پنل مدیریت ناوگان برای مدیر سامانه.
    """
    cars = Car.objects.with_related()
    stats = cars.aggregate(
        total=Count('id'),
        available=Count('id', filter=Q(status='AVAILABLE')),
        maintenance=Count('id', filter=Q(status='MAINTENANCE')),
        rented=Count('id', filter=Q(status='RENTED')),
    )

    context = {
        'cars': cars,
        'stats': stats,
    }
    return render(request, 'fleet/manager_car_list.html', context)


@manager_required(redirect_to='fleet:car_list', error_message='دسترسی غیرمجاز: تنها مدیران مجاز به تعریف خودرو هستند.')
@permission_required('fleet.add_car', raise_exception=True)
def car_create_view(request):
    """
    نمای افزودن خودرو جدید به ناوگان توسط مدیر سامانه.
    """
    if request.method == 'POST':
        form = CarForm(request.POST, request.FILES)
        if form.is_valid():
            car = form.save(commit=False)
            car.created_by = request.user
            car.save()
            logger.info(
                f'Car created | car_id={car.pk} | brand={car.brand.name} | model={car.model_name} '
                f'| manager={request.user.username}'
            )
            messages.success(request, f'خودرو {car.brand.name} {car.model_name} با موفقیت به ناوگان افزوده شد.')
            return redirect('fleet:manager_car_list')
        else:
            logger.warning(
                f'Car creation validation failed | manager={request.user.username} | errors={list(form.errors.keys())}'
            )
            messages.error(request, 'لطفاً خطاهای فرم ثبت خودرو را برطرف کنید.')
    else:
        form = CarForm()

    return render(request, 'fleet/car_form.html', {'form': form, 'title': 'افزودن خودرو جدید به ناوگان'})


@manager_required(redirect_to='fleet:car_list', error_message='دسترسی غیرمجاز: تنها مدیران مجاز به ویرایش خودرو هستند.')
@permission_required('fleet.change_car', raise_exception=True)
def car_update_view(request, pk):
    """
    نمای ویرایش اطلاعات خودرو توسط مدیر سامانه.
    """
    car = get_object_or_404(Car, pk=pk)

    if request.method == 'POST':
        form = CarForm(request.POST, request.FILES, instance=car)
        if form.is_valid():
            form.save()
            logger.info(
                f'Car updated | car_id={car.pk} | model={car.brand.name} {car.model_name} '
                f'| changed={form.changed_data} | manager={request.user.username}'
            )
            messages.success(request, f'اطلاعات خودرو {car.brand.name} {car.model_name} با موفقیت به‌روزرسانی شد.')
            return redirect('fleet:manager_car_list')
        else:
            logger.warning(
                f'Car update validation failed | car_id={car.pk} | manager={request.user.username} | errors={list(form.errors.keys())}'
            )
            messages.error(request, 'لطفاً خطاهای فرم ویرایش را برطرف کنید.')
    else:
        form = CarForm(instance=car)

    return render(request, 'fleet/car_form.html', {'form': form, 'title': f'ویرایش خودرو {car.model_name}', 'car': car})


@manager_required(redirect_to='fleet:car_list', error_message='دسترسی غیرمجاز.')
@permission_required('fleet.change_car', raise_exception=True)
@require_POST
def car_status_change_view(request, pk):
    """
    تغییر سریع وضعیت خودرو توسط مدیر.
    """
    with transaction.atomic():
        car = get_object_or_404(Car.objects.select_for_update(), pk=pk)
        old_status = car.status
        form = CarStatusUpdateForm(request.POST, instance=car)

        if form.is_valid():
            updated_car = form.save()
            logger.info(
                f'Car status changed | car_id={updated_car.pk} | {old_status} -> {updated_car.status} '
                f'| manager={request.user.username}'
            )
            messages.success(request, f'وضعیت خودرو به «{updated_car.get_status_display()}» تغییر یافت.')
        else:
            errors = [err for err_list in form.errors.values() for err in err_list]
            logger.warning(
                f'Car status change rejected | car_id={car.pk} | current_status={old_status} '
                f'| manager={request.user.username} | reason={errors}'
            )
            messages.error(request, errors[0] if errors else 'وضعیت نامعتبر ارسال شده است.')

    return redirect('fleet:manager_car_list')


@manager_required(redirect_to='fleet:car_list', error_message='دسترسی غیرمجاز.')
@permission_required('fleet.delete_car', raise_exception=True)
@require_POST
def car_delete_view(request, pk):
    """
    حذف خودرو از ناوگان توسط مدیر با محافظت در برابر روابط قراردادی (ProtectedError).
    """
    car = get_object_or_404(Car.objects.with_related(), pk=pk)
    car_label = f'{car.brand.name} {car.model_name}'
    try:
        car.delete()
    except ProtectedError:
        logger.warning(
            f'Car deletion blocked by ProtectedError | car_id={pk} | model={car_label} '
            f'| manager={request.user.username}'
        )
        messages.error(
            request,
            f'امکان حذف خودرو «{car_label}» وجود ندارد زیرا قراردادهای اجاره به آن متصل هستند.',
        )
    else:
        logger.info(
            f'Car deleted | car_id={pk} | model={car_label} | manager={request.user.username}'
        )
        messages.success(request, f'خودرو «{car_label}» با موفقیت از ناوگان حذف شد.')
    return redirect('fleet:manager_car_list')


@manager_required(redirect_to='fleet:car_list', error_message='دسترسی غیرمجاز.')
@permission_required('fleet.add_carbrand', raise_exception=True)
def brand_create_view(request):
    """
    نمای افزودن برند جدید خودرو توسط مدیر.
    """
    if request.method == 'POST':
        form = BrandForm(request.POST, request.FILES)
        if form.is_valid():
            brand = form.save()
            logger.info(
                f'Brand created | brand_id={brand.pk} | name={brand.name} | manager={request.user.username}'
            )
            messages.success(request, f'برند {brand.name} با موفقیت در سیستم ثبت گردید.')
            return redirect('fleet:manager_car_list')
        else:
            messages.error(request, 'خطایی در ثبت برند رخ داده است.')
    else:
        form = BrandForm()

    return render(request, 'fleet/brand_form.html', {'form': form})
