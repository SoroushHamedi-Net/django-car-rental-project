import logging
from datetime import date
from urllib.parse import urlencode
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from accounts.decorators import manager_required
from core.notifications import (
    notify_rental_approved,
    notify_rental_cancelled,
    notify_rental_completed,
    notify_rental_created,
    notify_rental_rejected,
)
from core.utils import get_client_ip
from fleet.models import Car
from .models import MAX_ADVANCE_DAYS, MAX_PENDING_PER_USER, MAX_RENTAL_DAYS, RentalContract
from .forms import ManagerDecisionForm, ManagerReturnForm, RentalRequestForm

logger = logging.getLogger(__name__)
security_logger = logging.getLogger('car_rental.security')


@login_required
@permission_required('rentals.add_rentalcontract', raise_exception=True)
def create_rental_request_view(request, car_id):
    """
    نمای ثبت درخواست اجاره توسط مشتری برای یک خودرو مشخص.
    """
    car = get_object_or_404(Car, pk=car_id)

    if car.status == 'MAINTENANCE':
        logger.warning(
            f'Rental request rejected (car in maintenance) | customer={request.user.username} | car_id={car.pk}'
        )
        messages.error(request, 'متأسفانه این خودرو در حال حاضر در دست تعمیر است و قابل اجاره نمی‌باشد.')
        return redirect('fleet:car_detail', pk=car.pk)

    if request.method == 'POST':
        form = RentalRequestForm(request.POST, car=car, user=request.user)
        if form.is_valid():
            try:
                with transaction.atomic():
                    locked_car = Car.objects.select_for_update().get(pk=car.pk)
                    if locked_car.status == 'MAINTENANCE':
                        raise ValidationError('این خودرو در حال حاضر در دست تعمیر است و قابل اجاره نمی‌باشد.')

                    if RentalContract.objects.pending_count_for_customer(request.user) >= MAX_PENDING_PER_USER:
                        raise ValidationError(
                            f'شما حداکثر مجاز به داشتن {MAX_PENDING_PER_USER} درخواست همزمان در انتظار بررسی هستید.'
                        )

                    contract = form.save(commit=False)
                    contract.car = locked_car
                    contract.customer = request.user
                    contract.status = 'PENDING'
                    contract.full_clean()
                    contract.save()
            except ValidationError as exc:
                logger.warning(
                    f'Rental request rejected (model/transaction validation) | customer={request.user.username} '
                    f'| car_id={car.pk} | reasons={exc.messages}'
                )
                for msg in exc.messages:
                    form.add_error(None, msg)
                messages.error(request, 'لطفاً خطاهای موجود در فرم درخواست اجاره را برطرف فرمایید.')
                similar_cars = Car.objects.with_related().by_brand(car.brand).exclude(pk=car.pk)[:3]
                return render(request, 'fleet/car_detail.html', {
                    'car': car,
                    'rental_form': form,
                    'similar_cars': similar_cars,
                })

            notify_rental_created(contract)
            logger.info(
                f'Rental request created | contract_code={contract.contract_code} | car_id={car.pk} '
                f'| customer={request.user.username} | dates={contract.start_date}..{contract.end_date} '
                f'| total_price={contract.total_price}'
            )
            messages.success(
                request,
                f'درخواست اجاره شما برای {car.brand.name} {car.model_name} با کد رهگیری {contract.contract_code} با موفقیت ثبت شد و در انتظار تایید مدیر است.'
            )
            return redirect('rentals:my_rentals')
        else:
            logger.warning(
                f'Rental request form rejected | customer={request.user.username} | car_id={car.pk} '
                f'| errors={form.errors.as_json()}'
            )
            messages.error(request, 'لطفاً خطاهای موجود در فرم درخواست اجاره را برطرف فرمایید.')
            similar_cars = Car.objects.with_related().by_brand(car.brand).exclude(pk=car.pk)[:3]
            return render(request, 'fleet/car_detail.html', {
                'car': car,
                'rental_form': form,
                'similar_cars': similar_cars,
            })

    return redirect('fleet:car_detail', pk=car.pk)


@login_required
@permission_required('rentals.view_rentalcontract', raise_exception=True)
def my_rentals_view(request):
    """
    نمای مشاهده تاریخچه و قراردادهای جاری مشتری همراه با صفحه‌بندی.
    """
    contracts_qs = RentalContract.objects.for_customer(request.user).with_related().order_by('-created_at')

    stats = contracts_qs.aggregate(
        total=Count('id'),
        pending=Count('id', filter=Q(status='PENDING')),
        approved=Count('id', filter=Q(status='APPROVED')),
        completed=Count('id', filter=Q(status='COMPLETED')),
    )

    paginator = Paginator(contracts_qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'contracts': page_obj,
        'page_obj': page_obj,
        'pagination_query': '',
        'stats': stats,
    }
    return render(request, 'rentals/my_rentals.html', context)


@login_required
@permission_required('rentals.change_rentalcontract', raise_exception=True)
@require_POST
def cancel_rental_request_view(request, pk):
    """
    امکان لغو درخواست معلق یا آینده توسط مشتری پیش از فرا رسیدن تاریخ شروع.
    """
    with transaction.atomic():
        contract = get_object_or_404(
            RentalContract.objects.select_for_update().select_related('car'),
            pk=pk,
        )
        if contract.customer_id != request.user.id:
            security_logger.warning(
                f'Unauthorized contract cancellation attempt | user={request.user.username} '
                f'| contract_id={pk} | owner={contract.customer_id} | ip={get_client_ip(request)}'
            )
            raise PermissionDenied('شما اجازه لغو این قرارداد را ندارید.')

        if contract.status not in ('PENDING', 'APPROVED'):
            logger.warning(
                f'Contract cancellation rejected (invalid status={contract.status}) '
                f'| contract_code={contract.contract_code} | customer={request.user.username}'
            )
            messages.warning(request, 'امکان لغو این قرارداد در وضعیت فعلی وجود ندارد.')
            return redirect('rentals:my_rentals')

        if contract.start_date <= timezone.localdate():
            logger.warning(
                f'Contract cancellation rejected (start_date passed) '
                f'| contract_code={contract.contract_code} | customer={request.user.username}'
            )
            messages.error(request, 'امکان لغو قرارداد پس از فرا رسیدن تاریخ شروع وجود ندارد.')
            return redirect('rentals:my_rentals')

        contract.status = 'CANCELLED'
        contract.save(update_fields=['status', 'updated_at'])

    notify_rental_cancelled(contract)
    logger.info(
        f'Contract cancelled by customer | contract_code={contract.contract_code} '
        f'| customer={request.user.username} | car_id={contract.car_id}'
    )
    messages.success(request, f'قرارداد {contract.contract_code} با موفقیت توسط شما لغو گردید.')
    return redirect('rentals:my_rentals')


@manager_required(redirect_to='core:home', error_message='دسترسی غیرمجاز: این صفحه مخصوص مدیران سامانه است.')
@permission_required('rentals.can_review_rental', raise_exception=True)
def manager_contracts_list_view(request):
    """
    پنل مدیریت کلیه قراردادها و درخواست‌های رزرواسیون برای مدیر سامانه همراه با صفحه‌بندی.
    """
    status_filter = request.GET.get('status')
    contracts_qs = RentalContract.objects.with_related()

    active_params = {}
    if status_filter and status_filter in dict(RentalContract.STATUS_CHOICES):
        contracts_qs = contracts_qs.filter(status=status_filter)
        active_params['status'] = status_filter

    stats = RentalContract.objects.aggregate(
        total=Count('id'),
        pending=Count('id', filter=Q(status='PENDING')),
        approved=Count('id', filter=Q(status='APPROVED')),
        rejected=Count('id', filter=Q(status='REJECTED')),
        cancelled=Count('id', filter=Q(status='CANCELLED')),
        completed=Count('id', filter=Q(status='COMPLETED')),
    )

    paginator = Paginator(contracts_qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'contracts': page_obj,
        'page_obj': page_obj,
        'pagination_query': urlencode(active_params),
        'stats': stats,
        'current_filter': status_filter or 'ALL',
    }
    return render(request, 'rentals/manager_contracts_list.html', context)


@manager_required(redirect_to='core:home', error_message='دسترسی غیرمجاز.')
@permission_required('rentals.can_review_rental', raise_exception=True)
def manager_contract_review_view(request, pk):
    """
    نمای بررسی و اعلام تصمیم مدیر (تأیید یا رد قرارداد) به صورت یک تراکنش امن دیتابیسی.
    """
    contract = get_object_or_404(
        RentalContract.objects.with_related(),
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
                        if locked_contract.start_date < timezone.localdate():
                            raise ValidationError('تاریخ شروع این قرارداد در گذشته است و امکان تأیید آن وجود ندارد.')
                        if locked_car.status == 'MAINTENANCE':
                            raise ValidationError('خودرو در حال حاضر در دست تعمیر است و امکان تأیید این قرارداد وجود ندارد.')
                        if RentalContract.objects.overlapping(
                            locked_car,
                            locked_contract.start_date,
                            locked_contract.end_date,
                            exclude_pk=locked_contract.pk,
                        ).exists():
                            raise ValidationError('این خودرو در بازه انتخابی با قرارداد دیگری تداخل زمانی دارد.')

                    locked_contract.save()
            except ValidationError as exc:
                logger.warning(
                    f'Manager contract review rejected | contract_code={contract.contract_code} '
                    f'| manager={request.user.username} | reasons={exc.messages}'
                )
                contract.refresh_from_db()
                for msg in exc.messages:
                    form.add_error(None, msg)
                messages.error(request, 'امکان تأیید قرارداد به دلیل تداخل، تاریخ گذشته یا وضعیت خودرو وجود ندارد.')
                return render(request, 'rentals/manager_contract_review.html', {
                    'contract': contract,
                    'form': form,
                })

            if locked_contract.status == 'APPROVED':
                notify_rental_approved(locked_contract)
            elif locked_contract.status == 'REJECTED':
                notify_rental_rejected(locked_contract)

            logger.info(
                f'Manager reviewed contract | contract_code={locked_contract.contract_code} '
                f'| new_status={locked_contract.status} | car_id={locked_contract.car_id} '
                f'| manager={request.user.username}'
            )
            messages.success(
                request,
                f'قرارداد {locked_contract.contract_code} با موفقیت بررسی و به وضعیت «{locked_contract.get_status_display()}» تغییر یافت.'
            )
            return redirect('rentals:manager_contracts_list')
        else:
            contract.refresh_from_db()
            messages.error(request, 'لطفاً خطاهای فرم بررسی را اصلاح فرمایید.')
    else:
        form = ManagerDecisionForm(instance=contract)

    return render(request, 'rentals/manager_contract_review.html', {
        'contract': contract,
        'form': form,
        'return_form': ManagerReturnForm() if contract.status == 'APPROVED' else None,
    })


@manager_required(redirect_to='core:home', error_message='دسترسی غیرمجاز: این عملیات مخصوص مدیران سامانه است.')
@permission_required('rentals.can_complete_rental', raise_exception=True)
@require_POST
def complete_rental_view(request, pk):
    """
    ثبت بازگشت خودرو، بازرسی فنی (سالم یا نیازمند تعمیرگاه) و بستن قرارداد به وضعیت COMPLETED.
    """
    form = ManagerReturnForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'اطلاعات بازرسی ارسال‌شده معتبر نیست.')
        return redirect('rentals:manager_contract_review', pk=pk)

    inspection_status = form.cleaned_data['car_status']
    inspection_note = (form.cleaned_data.get('manager_note') or '').strip()

    with transaction.atomic():
        contract = get_object_or_404(
            RentalContract.objects.select_for_update().select_related('car'),
            pk=pk,
        )
        if contract.status != 'APPROVED':
            messages.warning(request, 'تنها قراردادهای تأییدشده (فعال) امکان ثبت بازگشت و اتمام دارند.')
            return redirect('rentals:manager_contract_review', pk=contract.pk)

        locked_car = Car.objects.select_for_update().get(pk=contract.car_id)

        contract.status = 'COMPLETED'
        if not contract.reviewed_by:
            contract.reviewed_by = request.user
        if inspection_note:
            if contract.manager_note:
                contract.manager_note = f"{contract.manager_note}\n[گزارش تحویل خودرو]: {inspection_note}"
            else:
                contract.manager_note = inspection_note
        contract.save()

        if inspection_status == 'MAINTENANCE':
            locked_car.status = 'MAINTENANCE'
            locked_car.save(update_fields=['status', 'updated_at'])
        else:
            has_other_active = RentalContract.objects.active_approved_on(
                locked_car, timezone.localdate(), exclude_pk=contract.pk
            ).exists()
            locked_car.status = 'RENTED' if has_other_active else 'AVAILABLE'
            locked_car.save(update_fields=['status', 'updated_at'])

        contract.car = locked_car

    notify_rental_completed(contract)
    logger.info(
        f'Rental completed and car returned | contract_code={contract.contract_code} '
        f'| car_id={locked_car.pk} | car_status={locked_car.status} | manager={request.user.username}'
    )
    messages.success(
        request,
        f'بازگشت خودرو ثبت و قرارداد {contract.contract_code} با وضعیت «پایان یافته» بسته شد. وضعیت خودرو: «{locked_car.get_status_display()}».'
    )
    return redirect('rentals:manager_contracts_list')


@require_GET
def check_availability_api(request):
    """
    اندپوینت سبک JSON جهت بررسی لحظه‌ای آزاد بودن خودرو در بازه زمانی و محاسبه نرخ اجاره (AJAX/Fetch).
    """
    car_id = request.GET.get('car_id')
    start_raw = (request.GET.get('start_date') or '').strip()
    end_raw = (request.GET.get('end_date') or '').strip()

    if not car_id:
        return JsonResponse({'available': False, 'message': 'شناسه خودرو ارسال نشده است.'}, status=400)

    car = get_object_or_404(Car.objects.with_related(), pk=car_id)

    if car.status == 'MAINTENANCE':
        return JsonResponse({
            'available': False,
            'days': 0,
            'daily_price': int(car.daily_price),
            'total_price': 0,
            'message': 'این خودرو در حال حاضر در تعمیرگاه است و قابل رزرو نمی‌باشد.',
        })

    if not start_raw or not end_raw:
        return JsonResponse({
            'available': False,
            'days': 0,
            'daily_price': int(car.daily_price),
            'total_price': 0,
            'message': 'هر دو تاریخ شروع و پایان را انتخاب کنید.',
        }, status=400)

    try:
        start_date = date.fromisoformat(start_raw)
        end_date = date.fromisoformat(end_raw)
    except ValueError:
        return JsonResponse({
            'available': False,
            'days': 0,
            'daily_price': int(car.daily_price),
            'total_price': 0,
            'message': 'فرمت تاریخ ارسال‌شده معتبر نیست.',
        }, status=400)

    today = timezone.localdate()
    if start_date < today:
        return JsonResponse({
            'available': False,
            'days': 0,
            'daily_price': int(car.daily_price),
            'total_price': 0,
            'message': 'تاریخ شروع اجاره نمی‌تواند در گذشته باشد.',
        })

    if (start_date - today).days > MAX_ADVANCE_DAYS:
        return JsonResponse({
            'available': False,
            'days': 0,
            'daily_price': int(car.daily_price),
            'total_price': 0,
            'message': f'رزرو خودرو حداکثر تا {MAX_ADVANCE_DAYS} روز آینده امکان‌پذیر است.',
        })

    if end_date <= start_date:
        return JsonResponse({
            'available': False,
            'days': 0,
            'daily_price': int(car.daily_price),
            'total_price': 0,
            'message': 'تاریخ پایان اجاره باید حداقل یک روز بعد از تاریخ شروع باشد.',
        })

    days = (end_date - start_date).days
    if days > MAX_RENTAL_DAYS:
        return JsonResponse({
            'available': False,
            'days': days,
            'daily_price': int(car.daily_price),
            'total_price': 0,
            'message': f'حداکثر مدت مجاز هر قرارداد اجاره {MAX_RENTAL_DAYS} روز است.',
        })

    has_overlap = RentalContract.objects.overlapping(car, start_date, end_date).exists()
    total_price = int(days * car.daily_price)
    if has_overlap:
        return JsonResponse({
            'available': False,
            'days': days,
            'daily_price': int(car.daily_price),
            'total_price': total_price,
            'message': 'این خودرو در بازه زمانی انتخابی قبلاً رزرو شده یا در انتظار بررسی است.',
        })

    return JsonResponse({
        'available': True,
        'days': days,
        'daily_price': int(car.daily_price),
        'total_price': total_price,
        'message': f'خودرو در این بازه ({days} روز) آزاد و آماده رزرو است.',
    })
