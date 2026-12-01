from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from django.views.decorators.http import require_POST
from accounts.decorators import manager_required
from fleet.models import Car
from .models import RentalContract
from .forms import RentalRequestForm, ManagerDecisionForm


@login_required
def create_rental_request_view(request, car_id):
    """
    نمای ثبت درخواست اجاره توسط مشتری برای یک خودرو مشخص.
    """
    car = get_object_or_404(Car, pk=car_id)

    if car.status == 'MAINTENANCE':
        messages.error(request, 'متأسفانه این خودرو در حال حاضر در دست تعمیر است و قابل اجاره نمی‌باشد.')
        return redirect('fleet:car_detail', pk=car.pk)

    if request.method == 'POST':
        form = RentalRequestForm(request.POST, car=car)
        if form.is_valid():
            try:
                with transaction.atomic():
                    locked_car = Car.objects.select_for_update().get(pk=car.pk)
                    if locked_car.status == 'MAINTENANCE':
                        raise ValidationError('این خودرو در حال حاضر در دست تعمیر است و قابل اجاره نمی‌باشد.')

                    contract = form.save(commit=False)
                    contract.car = locked_car
                    contract.customer = request.user
                    contract.status = 'PENDING'
                    contract.full_clean()
                    contract.save()
            except ValidationError as exc:
                for msg in exc.messages:
                    form.add_error(None, msg)
                messages.error(request, 'لطفاً خطاهای موجود در فرم درخواست اجاره را برطرف فرمایید.')
                similar_cars = Car.objects.filter(brand=car.brand).exclude(pk=car.pk)[:3]
                return render(request, 'fleet/car_detail.html', {
                    'car': car,
                    'rental_form': form,
                    'similar_cars': similar_cars,
                })

            messages.success(
                request,
                f'درخواست اجاره شما برای {car.brand.name} {car.model_name} با کد رهگیری {contract.contract_code} با موفقیت ثبت شد و در انتظار تایید مدیر است.'
            )
            return redirect('rentals:my_rentals')
        else:
            messages.error(request, 'لطفاً خطاهای موجود در فرم درخواست اجاره را برطرف فرمایید.')
            similar_cars = Car.objects.filter(brand=car.brand).exclude(pk=car.pk)[:3]
            return render(request, 'fleet/car_detail.html', {
                'car': car,
                'rental_form': form,
                'similar_cars': similar_cars,
            })

    return redirect('fleet:car_detail', pk=car.pk)


@login_required
def my_rentals_view(request):
    """
    نمای مشاهده تاریخچه و قراردادهای جاری مشتری.
    """
    contracts = RentalContract.objects.filter(customer=request.user).select_related('car', 'car__brand').order_by('-created_at')

    stats = contracts.aggregate(
        total=Count('id'),
        pending=Count('id', filter=Q(status='PENDING')),
        approved=Count('id', filter=Q(status='APPROVED')),
        completed=Count('id', filter=Q(status='COMPLETED')),
    )

    context = {
        'contracts': contracts,
        'stats': stats,
    }
    return render(request, 'rentals/my_rentals.html', context)


@login_required
@require_POST
def cancel_rental_request_view(request, pk):
    """
    امکان لغو درخواست معلق یا آینده توسط مشتری پیش از فرا رسیدن تاریخ شروع.
    """
    with transaction.atomic():
        contract = get_object_or_404(
            RentalContract.objects.select_for_update().select_related('car'),
            pk=pk,
            customer=request.user,
        )

        if contract.status not in ('PENDING', 'APPROVED'):
            messages.warning(request, 'امکان لغو این قرارداد در وضعیت فعلی وجود ندارد.')
            return redirect('rentals:my_rentals')

        if contract.start_date <= timezone.localdate():
            messages.error(request, 'امکان لغو قرارداد پس از فرا رسیدن تاریخ شروع وجود ندارد.')
            return redirect('rentals:my_rentals')

        contract.status = 'CANCELLED'
        contract.save(update_fields=['status', 'updated_at'])
        RentalContract.sync_car_status(contract.car, exclude_pk=contract.pk)

    messages.success(request, f'قرارداد {contract.contract_code} با موفقیت توسط شما لغو گردید.')
    return redirect('rentals:my_rentals')


@manager_required(redirect_to='core:home', error_message='دسترسی غیرمجاز: این صفحه مخصوص مدیران سامانه است.')
def manager_contracts_list_view(request):
    """
    پنل مدیریت کلیه قراردادها و درخواست‌های رزرواسیون برای مدیر سامانه.
    """
    status_filter = request.GET.get('status')
    contracts = RentalContract.objects.select_related('customer', 'car', 'car__brand', 'reviewed_by').all()

    if status_filter and status_filter in dict(RentalContract.STATUS_CHOICES):
        contracts = contracts.filter(status=status_filter)

    stats = RentalContract.objects.aggregate(
        total=Count('id'),
        pending=Count('id', filter=Q(status='PENDING')),
        approved=Count('id', filter=Q(status='APPROVED')),
        rejected=Count('id', filter=Q(status='REJECTED')),
        cancelled=Count('id', filter=Q(status='CANCELLED')),
        completed=Count('id', filter=Q(status='COMPLETED')),
    )

    context = {
        'contracts': contracts,
        'stats': stats,
        'current_filter': status_filter or 'ALL',
    }
    return render(request, 'rentals/manager_contracts_list.html', context)


@manager_required(redirect_to='core:home', error_message='دسترسی غیرمجاز.')
def manager_contract_review_view(request, pk):
    """
    نمای بررسی و اعلام تصمیم مدیر (تأیید یا رد قرارداد) به صورت یک تراکنش امن دیتابیسی.
    """
    contract = get_object_or_404(
        RentalContract.objects.select_related('customer', 'car', 'car__brand'),
        pk=pk
    )

    if request.method == 'POST':
        if contract.status != 'PENDING':
            messages.warning(request, 'این قرارداد قبلاً بررسی و نهایی شده است و امکان تغییر وضعیت آن وجود ندارد.')
            return redirect('rentals:manager_contract_review', pk=contract.pk)

        form = ManagerDecisionForm(request.POST, instance=contract)
        if form.is_valid():
            try:
                with transaction.atomic():
                    locked_contract = (
                        RentalContract.objects.select_for_update()
                        .select_related('car')
                        .get(pk=contract.pk)
                    )
                    if locked_contract.status != 'PENDING':
                        messages.warning(request, 'این قرارداد همزمان توسط مدیر دیگری بررسی شده است.')
                        return redirect('rentals:manager_contracts_list')

                    locked_car = Car.objects.select_for_update().get(pk=locked_contract.car_id)
                    new_status = form.cleaned_data['status']
                    locked_contract.status = new_status
                    locked_contract.manager_note = form.cleaned_data['manager_note']
                    locked_contract.reviewed_by = request.user

                    if new_status == 'APPROVED':
                        if locked_car.status == 'MAINTENANCE':
                            raise ValidationError('خودرو در حال حاضر در دست تعمیر است و امکان تأیید این قرارداد وجود ندارد.')
                        if RentalContract.objects.overlapping_for_car(
                            locked_car,
                            locked_contract.start_date,
                            locked_contract.end_date,
                            exclude_pk=locked_contract.pk,
                        ).exists():
                            raise ValidationError('این خودرو در بازه انتخابی با قرارداد دیگری تداخل زمانی دارد.')

                    locked_contract.save()
                    RentalContract.sync_car_status(locked_car)
            except ValidationError as exc:
                for msg in exc.messages:
                    form.add_error(None, msg)
                messages.error(request, 'امکان تأیید قرارداد به دلیل تداخل یا وضعیت خودرو وجود ندارد.')
                return render(request, 'rentals/manager_contract_review.html', {
                    'contract': contract,
                    'form': form,
                })

            messages.success(
                request,
                f'قرارداد {locked_contract.contract_code} با موفقیت بررسی و به وضعیت «{locked_contract.get_status_display()}» تغییر یافت.'
            )
            return redirect('rentals:manager_contracts_list')
        else:
            messages.error(request, 'لطفاً خطاهای فرم بررسی را اصلاح فرمایید.')
    else:
        form = ManagerDecisionForm(instance=contract)

    return render(request, 'rentals/manager_contract_review.html', {
        'contract': contract,
        'form': form,
    })
