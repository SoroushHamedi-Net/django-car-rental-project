from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q
from django.views.decorators.http import require_POST
from accounts.decorators import manager_required
from .models import Car, CarBrand
from .forms import CarForm, CarStatusUpdateForm, CarSearchFilterForm, BrandForm
from rentals.models import RentalContract
from rentals.forms import RentalRequestForm


def car_list_view(request):
    """
    نمای لیست ناوگان خودروها به همراه فیلتر پیشرفته بر اساس برند، مدل، سقف قیمت، ظرفیت و بازه تاریخ.
    """
    cars = Car.objects.select_related('brand').all()
    form = CarSearchFilterForm(request.GET or None)

    if form.is_valid():
        brand = form.cleaned_data.get('brand')
        model_query = form.cleaned_data.get('model_query')
        max_price = form.cleaned_data.get('max_price')
        capacity = form.cleaned_data.get('capacity')
        start_date = form.cleaned_data.get('start_date')
        end_date = form.cleaned_data.get('end_date')

        if brand:
            cars = cars.filter(brand=brand)
        if model_query:
            cars = cars.filter(model_name__icontains=model_query)
        if max_price is not None:
            cars = cars.filter(daily_price__lte=max_price)
        if capacity:
            cars = cars.filter(capacity__gte=capacity)
        if start_date and end_date:
            # حذف خودروهای در دست تعمیر و دارای تداخل رزرو در بازه انتخابی
            overlapping_car_ids = (
                RentalContract.objects.active_blocking()
                .overlapping_dates(start_date, end_date)
                .values_list('car_id', flat=True)
            )
            cars = cars.exclude(status='MAINTENANCE').exclude(id__in=overlapping_car_ids)

    context = {
        'cars': cars,
        'form': form,
        'total_results': cars.count(),
    }
    return render(request, 'fleet/car_list.html', context)


def car_detail_view(request, pk):
    """
    نمای جزییات مشخصات کامل خودرو، امکانات، آدرس تحویل و فرم رزرو.
    """
    car = get_object_or_404(Car.objects.select_related('brand'), pk=pk)
    rental_form = RentalRequestForm(car=car)
    similar_cars = Car.objects.filter(brand=car.brand).exclude(pk=car.pk)[:3]

    context = {
        'car': car,
        'rental_form': rental_form,
        'similar_cars': similar_cars,
    }
    return render(request, 'fleet/car_detail.html', context)


@manager_required(redirect_to='fleet:car_list', error_message='دسترسی غیرمجاز: این بخش مخصوص مدیران سامانه است.')
def manager_car_list_view(request):
    """
    پنل مدیریت ناوگان برای مدیر سامانه.
    """
    cars = Car.objects.select_related('brand').all()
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
            messages.success(request, f'خودرو {car.brand.name} {car.model_name} با موفقیت به ناوگان افزوده شد.')
            return redirect('fleet:manager_car_list')
        else:
            messages.error(request, 'لطفاً خطاهای فرم ثبت خودرو را برطرف کنید.')
    else:
        form = CarForm()

    return render(request, 'fleet/car_form.html', {'form': form, 'title': 'افزودن خودرو جدید به ناوگان'})


@manager_required(redirect_to='fleet:car_list', error_message='دسترسی غیرمجاز: تنها مدیران مجاز به ویرایش خودرو هستند.')
def car_update_view(request, pk):
    """
    نمای ویرایش اطلاعات خودرو توسط مدیر سامانه.
    """
    car = get_object_or_404(Car, pk=pk)

    if request.method == 'POST':
        form = CarForm(request.POST, request.FILES, instance=car)
        if form.is_valid():
            form.save()
            messages.success(request, f'اطلاعات خودرو {car.brand.name} {car.model_name} با موفقیت به‌روزرسانی شد.')
            return redirect('fleet:manager_car_list')
        else:
            messages.error(request, 'لطفاً خطاهای فرم ویرایش را برطرف کنید.')
    else:
        form = CarForm(instance=car)

    return render(request, 'fleet/car_form.html', {'form': form, 'title': f'ویرایش خودرو {car.model_name}', 'car': car})


@manager_required(redirect_to='fleet:car_list', error_message='دسترسی غیرمجاز.')
@require_POST
def car_status_change_view(request, pk):
    """
    تغییر سریع وضعیت خودرو توسط مدیر.
    """
    with transaction.atomic():
        car = get_object_or_404(Car.objects.select_for_update(), pk=pk)
        form = CarStatusUpdateForm(request.POST, instance=car)

        if form.is_valid():
            updated_car = form.save()
            messages.success(request, f'وضعیت خودرو به «{updated_car.get_status_display()}» تغییر یافت.')
        else:
            errors = [err for err_list in form.errors.values() for err in err_list]
            messages.error(request, errors[0] if errors else 'وضعیت نامعتبر ارسال شده است.')

    return redirect('fleet:manager_car_list')


@manager_required(redirect_to='fleet:car_list', error_message='دسترسی غیرمجاز.')
def brand_create_view(request):
    """
    نمای افزودن برند جدید خودرو توسط مدیر.
    """
    if request.method == 'POST':
        form = BrandForm(request.POST, request.FILES)
        if form.is_valid():
            brand = form.save()
            messages.success(request, f'برند {brand.name} با موفقیت در سیستم ثبت گردید.')
            return redirect('fleet:manager_car_list')
        else:
            messages.error(request, 'خطایی در ثبت برند رخ داده است.')
    else:
        form = BrandForm()

    return render(request, 'fleet/brand_form.html', {'form': form})
