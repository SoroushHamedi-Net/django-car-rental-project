import logging
import re
from datetime import date
from decimal import Decimal
from urllib.parse import urlencode
from django import forms as django_forms
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from accounts.decorators import manager_required
from core.jalali import format_jalali_date, format_toman_persian
from core.notifications import (
    notify_rental_approved,
    notify_rental_cancelled,
    notify_rental_completed,
    notify_rental_created,
    notify_rental_rejected,
)
from core.utils import get_client_ip
from fleet.models import Car
from fleet.utils import get_recently_viewed_cars
from .models import RentalContract
from .forms import ManagerDecisionForm, ManagerReturnForm, RentalRequestForm
from .quotes import (
    abandon_confirmation_quote,
    create_confirmation_quote,
    create_form_error_flow,
    get_valid_quote,
    is_consumed_quote_token,
    mark_quote_consumed,
    unsign_quote_id,
    update_confirmation_errors,
)
from .services import (
    PriceChangeConfirmationRequired,
    cancel_rental_request,
    check_car_availability,
    complete_rental_contract,
    create_rental_request,
    get_fleet_overdue_return_conflicts,
    get_future_maintenance_conflicts,
    get_overdue_return_conflicts,
    is_car_manually_rented,
    review_rental_contract,
)

logger = logging.getLogger(__name__)
security_logger = logging.getLogger('car_rental.security')


def _dispatch_notification_by_id(notify_func, contract_id):
    contract = RentalContract.objects.with_related().filter(pk=contract_id).first()
    if contract is not None:
        notify_func(contract)


def _format_toman(value):
    return format_toman_persian(value)


def _render_car_detail_with_form(request, car, form):
    recently_viewed_cars = get_recently_viewed_cars(request.session, exclude_pk=car.pk)
    similar_cars = Car.objects.with_related().with_effective_status().by_brand(car.brand).exclude(pk=car.pk)[:3]
    return render(request, 'fleet/car_detail.html', {
        'car': car,
        'rental_form': form,
        'similar_cars': similar_cars,
        'recently_viewed_cars': recently_viewed_cars,
        'is_manual_rented': is_car_manually_rented(car),
    })


def _detail_flow_url(car_pk, flow_id=None):
    base = reverse('fleet:car_detail', kwargs={'pk': car_pk})
    return f'{base}?qflow={flow_id}' if flow_id else base


def _store_rental_form_flash(request, car, *, errors, expected_daily_rate=None):
    """ذخیره موقت خطاها و تاریخ‌های واردشده به‌صورت جریان مستقل برای الگوی PRG در صفحه جزئیات خودرو."""
    rate_val = expected_daily_rate if expected_daily_rate is not None else car.daily_price
    try:
        rate_str = str(int(Decimal(str(rate_val))))
    except Exception:
        rate_str = str(int(car.daily_price))
    form_data = {
        'start_date': (request.POST.get('start_date') or '').strip(),
        'end_date': (request.POST.get('end_date') or '').strip(),
        'expected_daily_rate': rate_str,
    }
    serialized_errors = {
        field: [str(e) for e in err_list]
        for field, err_list in errors.items()
    }
    flow_id, _ = create_form_error_flow(
        request.session,
        user=request.user,
        car=car,
        form_data=form_data,
        errors=serialized_errors,
    )
    return flow_id


@login_required
@permission_required('rentals.add_rentalcontract', raise_exception=True)
def create_rental_request_view(request, car_id):
    """
    نمای ثبت درخواست اجاره توسط مشتری با الگوی PRG، جلوگیری از ثبت تکراری،
    قفل‌گذاری ثابت، تثبیت نرخ و اخذ تأیید مجدد در صورت تغییر قیمت پیش از ثبت.
    """
    car = get_object_or_404(Car.objects.with_related().with_effective_status(), pk=car_id)

    if car.status == 'MAINTENANCE':
        logger.warning(
            f'Rental request rejected (car in maintenance) | customer={request.user.username} | car_id={car.pk}'
        )
        messages.error(request, 'متأسفانه این خودرو در حال حاضر در دست تعمیر است و قابل اجاره نمی‌باشد.')
        return redirect('fleet:car_detail', pk=car.pk)

    if request.method == 'POST':
        submission_token = (request.POST.get('submission_token') or '').strip()
        consumed_tokens = list(request.session.get('consumed_rental_submission_tokens') or [])
        if submission_token and submission_token in consumed_tokens:
            messages.info(request, 'این درخواست قبلاً با موفقیت ثبت شده است و از ثبت تکراری جلوگیری شد.')
            return redirect('rentals:my_rentals')

        form = RentalRequestForm(request.POST, car=car, user=request.user)
        if form.is_valid():
            start_date = form.cleaned_data['start_date']
            end_date = form.cleaned_data['end_date']
            quote_token = (form.cleaned_data.get('quote_token') or '').strip()
            expected_rate = form.cleaned_data.get('expected_daily_rate')

            with transaction.atomic():
                quote = get_valid_quote(
                    request.session,
                    quote_token,
                    user=request.user,
                    car=car,
                    lock_for_update=True,
                )

                if quote is None:
                    if quote_token and is_consumed_quote_token(request.session, quote_token, user=request.user, car=car):
                        logger.warning(
                            f'Consumed/invalidated quote token replayed | customer={request.user.username} | car_id={car.pk}'
                        )
                        err_flow = _store_rental_form_flash(
                            request,
                            car,
                            errors={'__all__': ['این پیش‌فاکتور قبلاً مصرف یا باطل شده است. لطفاً پیش‌فاکتور فعلی را بررسی و دوباره اقدام کنید.']},
                        )
                        return redirect(_detail_flow_url(car.pk, err_flow))
                    logger.info(
                        f'Rental quote missing/expired/invalid; requiring explicit review | customer={request.user.username} | car_id={car.pk}'
                    )
                    _, confirm_payload = create_confirmation_quote(
                        request.session,
                        user=request.user,
                        car=car,
                        start_date=start_date,
                        end_date=end_date,
                        actual_rate=car.daily_price,
                        previous_rate=expected_rate,
                        reason='quote_review_required',
                        errors={'__all__': ['برای نهایی‌سازی درخواست، لطفاً نرخ روزانه، بازه زمانی و مبلغ کل پیش‌فاکتور زیر را بررسی و تأیید کنید.']},
                    )
                    return redirect(_detail_flow_url(car.pk, confirm_payload['flow_id']))

                if quote.get('kind') == 'page_offer':
                    try:
                        quote_rate = Decimal(str(quote['daily_rate']))
                    except Exception:
                        quote_rate = Decimal(car.daily_price)

                    if expected_rate is None or Decimal(str(expected_rate)) != quote_rate:
                        mark_quote_consumed(request.session, quote['quote_id'], car_id=car.pk)
                        _, confirm_payload = create_confirmation_quote(
                            request.session,
                            user=request.user,
                            car=car,
                            start_date=start_date,
                            end_date=end_date,
                            actual_rate=car.daily_price,
                            previous_rate=quote_rate if expected_rate is None else expected_rate,
                            reason='incomplete_quote_data',
                            errors={'__all__': ['اطلاعات نرخ پیش‌فاکتور ناقص یا ناهماهنگ بود. لطفاً مبلغ کل نهایی زیر را بررسی و تأیید کنید.']},
                        )
                        return redirect(_detail_flow_url(car.pk, confirm_payload['flow_id']))

                    effective_expected_rate = quote_rate
                elif quote.get('kind') == 'price_confirmation':
                    if quote.get('start_date') != start_date.isoformat() or quote.get('end_date') != end_date.isoformat():
                        mark_quote_consumed(request.session, quote['quote_id'], car_id=car.pk)
                        _, confirm_payload = create_confirmation_quote(
                            request.session,
                            user=request.user,
                            car=car,
                            start_date=start_date,
                            end_date=end_date,
                            actual_rate=car.daily_price,
                            previous_rate=quote.get('previous_rate') or quote.get('daily_rate'),
                            reason='dates_changed',
                            errors={'__all__': ['بازه زمانی انتخابی نسبت به پیش‌فاکتور قبلی تغییر کرده و تأیید قبلی ابطال شد. لطفاً مبلغ جدید را بررسی و تأیید کنید.']},
                        )
                        return redirect(_detail_flow_url(car.pk, confirm_payload['flow_id']))

                    if not form.cleaned_data.get('confirm_price_change'):
                        update_confirmation_errors(
                            request.session,
                            quote['quote_id'],
                            {'confirm_price_change': ['برای ثبت درخواست با مبلغ به‌روزشده، لطفاً تأیید صریح را انتخاب کنید.']},
                        )
                        return redirect(_detail_flow_url(car.pk, quote.get('flow_id')))

                    effective_expected_rate = Decimal(str(quote['daily_rate']))
                else:
                    mark_quote_consumed(request.session, quote.get('quote_id'), car_id=car.pk)
                    return redirect('fleet:car_detail', pk=car.pk)

                try:
                    contract, price_change = create_rental_request(
                        car_id=car.pk,
                        customer=request.user,
                        start_date=start_date,
                        end_date=end_date,
                        expected_daily_rate=effective_expected_rate,
                        require_price_confirmation=True,
                        notify_callback=lambda cid: _dispatch_notification_by_id(notify_rental_created, cid),
                    )
                except PriceChangeConfirmationRequired as exc:
                    pc = exc.price_change
                    logger.info(
                        f'Price change confirmation required | customer={request.user.username} '
                        f'| car_id={car.pk} | expected={pc.expected_rate} | actual={pc.actual_rate}'
                    )
                    mark_quote_consumed(request.session, quote['quote_id'], car_id=car.pk)
                    _, confirm_payload = create_confirmation_quote(
                        request.session,
                        user=request.user,
                        car=car,
                        start_date=start_date,
                        end_date=end_date,
                        actual_rate=pc.actual_rate,
                        previous_rate=pc.expected_rate,
                        reason='price_changed',
                        errors={'__all__': [exc.messages[0]]},
                    )
                    return redirect(_detail_flow_url(car.pk, confirm_payload['flow_id']))
                except ValidationError as exc:
                    logger.warning(
                        f'Rental request rejected (transaction validation) | customer={request.user.username} '
                        f'| car_id={car.pk} | reasons={exc.messages}'
                    )
                    mark_quote_consumed(request.session, quote['quote_id'], car_id=car.pk)
                    err_dict = {}
                    if hasattr(exc, 'error_dict') and exc.error_dict:
                        for field, err_list in exc.error_dict.items():
                            err_dict[field] = [str(e.message if hasattr(e, 'message') else e) for e in err_list]
                    else:
                        err_dict['__all__'] = [str(m) for m in exc.messages]
                    err_flow = _store_rental_form_flash(request, car, errors=err_dict)
                    return redirect(_detail_flow_url(car.pk, err_flow))

                mark_quote_consumed(request.session, quote['quote_id'], car_id=car.pk)

            if submission_token:
                consumed_tokens.append(submission_token)
                request.session['consumed_rental_submission_tokens'] = consumed_tokens[-20:]

            logger.info(
                f'Rental request created | contract_code={contract.contract_code} | car_id={car.pk} '
                f'| customer={request.user.username} | dates={contract.start_date}..{contract.end_date} '
                f'| total_price={contract.total_price}'
            )
            messages.success(
                request,
                f'درخواست اجاره شما برای {car.short_label} با کد رهگیری {contract.contract_code} با موفقیت ثبت شد '
                'و تا زمان بررسی مدیر یا پایان روز شروع، بازه انتخابی نگهداری می‌شود.'
            )
            return redirect('rentals:my_rentals')
        else:
            logger.warning(
                f'Rental request form rejected | customer={request.user.username} | car_id={car.pk} '
                f'| errors={form.errors.as_json()}'
            )
            raw_qt = (request.POST.get('quote_token') or '').strip()
            qid = unsign_quote_id(raw_qt)
            if qid:
                mark_quote_consumed(request.session, qid, car_id=car.pk)
            err_flow = _store_rental_form_flash(request, car, errors=form.errors)
            return redirect(_detail_flow_url(car.pk, err_flow))

    return redirect('fleet:car_detail', pk=car.pk)


@login_required
@require_POST
def abandon_quote_view(request, car_id):
    """لغو یک جریان تأیید پیش‌فاکتور توسط مشتری بدون اثرگذاری بر سایر تب‌های فعال."""
    car = get_object_or_404(Car, pk=car_id)
    flow_id = (request.POST.get('qflow') or '').strip()
    if flow_id and abandon_confirmation_quote(request.session, flow_id=flow_id, user=request.user, car=car):
        messages.info(request, 'پیش‌فاکتور انتخابی لغو شد. می‌توانید بازه زمانی جدیدی انتخاب کنید.')
    return redirect('fleet:car_detail', pk=car.pk)


@login_required
@permission_required('rentals.view_rentalcontract', raise_exception=True)
def my_rentals_view(request):
    """
    نمای مشاهده تاریخچه و قراردادهای جاری مشتری همراه با صفحه‌بندی.
    """
    today = timezone.localdate()
    contracts_qs = RentalContract.objects.for_customer(request.user).with_related().order_by('-created_at')

    stats = contracts_qs.aggregate(
        total=Count('id'),
        pending=Count('id', filter=Q(status='PENDING', start_date__gte=today)),
        expired_pending=Count('id', filter=Q(status='PENDING', start_date__lt=today)),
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
    try:
        contract = cancel_rental_request(
            contract_id=pk,
            actor=request.user,
            notify_callback=lambda cid: _dispatch_notification_by_id(notify_rental_cancelled, cid),
        )
    except RentalContract.DoesNotExist:
        from django.http import Http404
        raise Http404('قرارداد مورد نظر یافت نشد.')
    except PermissionDenied:
        security_logger.warning(
            f'Unauthorized contract cancellation attempt | user={request.user.username} '
            f'| contract_id={pk} | ip={get_client_ip(request)}'
        )
        raise
    except ValidationError as exc:
        if exc.code == 'invalid_status':
            messages.warning(request, exc.messages[0])
        else:
            messages.error(request, exc.messages[0])
        return redirect('rentals:my_rentals')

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
    today = timezone.localdate()
    status_filter = request.GET.get('status')
    contracts_qs = RentalContract.objects.with_related().order_by('-created_at', '-pk')

    active_params = {}
    if status_filter and status_filter in dict(RentalContract.STATUS_CHOICES):
        contracts_qs = contracts_qs.filter(status=status_filter)
        active_params['status'] = status_filter
    elif status_filter == 'EXPIRED_PENDING':
        contracts_qs = contracts_qs.expired_pending(today=today)
        active_params['status'] = status_filter
    elif status_filter == 'OVERDUE':
        contracts_qs = contracts_qs.approved().filter(end_date__lte=today)
        active_params['status'] = status_filter

    stats = RentalContract.objects.aggregate(
        total=Count('id'),
        pending=Count('id', filter=Q(status='PENDING', start_date__gte=today)),
        expired_pending=Count('id', filter=Q(status='PENDING', start_date__lt=today)),
        approved=Count('id', filter=Q(status='APPROVED')),
        overdue=Count('id', filter=Q(status='APPROVED', end_date__lte=today)),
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
        'overdue_conflicts': get_fleet_overdue_return_conflicts(today=today),
    }
    return render(request, 'rentals/manager_contracts_list.html', context)


@manager_required(redirect_to='core:home', error_message='دسترسی غیرمجاز.')
@permission_required('rentals.can_review_rental', raise_exception=True)
def manager_contract_review_view(request, pk):
    """
    نمای بررسی و اعلام تصمیم صریح مدیر مستقل (تأیید یا رد) در یک تراکنش اتمیک.
    """
    contract = get_object_or_404(
        RentalContract.objects.with_related(),
        pk=pk
    )
    is_self_request = contract.customer_id == request.user.pk
    conflicting_future = (
        get_future_maintenance_conflicts(contract.car, exclude_pk=contract.pk)
        if contract.car.status == 'MAINTENANCE'
        else []
    )
    overdue_return_conflicts = get_overdue_return_conflicts(contract.car)

    if request.method == 'POST':
        if is_self_request:
            security_logger.warning(
                f'Manager attempted self-review of own contract | contract_code={contract.contract_code} '
                f'| manager={request.user.username} | ip={get_client_ip(request)}'
            )
            raise PermissionDenied('مدیر نمی‌تواند درخواست اجاره ثبت‌شده توسط خودش را بررسی، تأیید یا رد کند.')

        if contract.status != 'PENDING':
            messages.warning(request, 'این قرارداد قبلاً بررسی و نهایی شده است و امکان تغییر وضعیت آن وجود ندارد.')
            return redirect('rentals:manager_contract_review', pk=contract.pk)

        form = ManagerDecisionForm(request.POST, instance=contract)
        if form.is_valid():
            try:
                locked_contract = review_rental_contract(
                    contract_id=contract.pk,
                    manager=request.user,
                    decision=form.cleaned_data['status'],
                    manager_note=form.cleaned_data['manager_note'],
                    notify_approved_callback=lambda cid: _dispatch_notification_by_id(notify_rental_approved, cid),
                    notify_rejected_callback=lambda cid: _dispatch_notification_by_id(notify_rental_rejected, cid),
                )
            except PermissionDenied:
                raise
            except ValidationError as exc:
                if exc.code == 'already_reviewed':
                    messages.warning(request, exc.messages[0])
                    return redirect('rentals:manager_contracts_list')
                logger.warning(
                    f'Manager contract review rejected | contract_code={contract.contract_code} '
                    f'| manager={request.user.username} | reasons={exc.messages}'
                )
                contract.refresh_from_db()
                for msg in exc.messages:
                    form.add_error(None, msg)
                return render(request, 'rentals/manager_contract_review.html', {
                    'contract': contract,
                    'form': form,
                    'return_form': ManagerReturnForm() if contract.can_complete else None,
                    'is_self_request': is_self_request,
                    'conflicting_future_contracts': conflicting_future,
                    'overdue_return_conflicts': overdue_return_conflicts,
                })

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
    else:
        form = ManagerDecisionForm(instance=contract, initial={'status': '', 'manager_note': contract.manager_note})

    return render(request, 'rentals/manager_contract_review.html', {
        'contract': contract,
        'form': form,
        'return_form': ManagerReturnForm() if contract.can_complete else None,
        'is_self_request': is_self_request,
        'conflicting_future_contracts': conflicting_future,
        'overdue_return_conflicts': overdue_return_conflicts,
    })


@manager_required(redirect_to='core:home', error_message='دسترسی غیرمجاز: این عملیات مخصوص مدیران سامانه است.')
@permission_required('rentals.can_complete_rental', raise_exception=True)
@require_POST
def complete_rental_view(request, pk):
    """
    ثبت بازگشت واقعی خودرو، بررسی سلامت یا ارجاع به تعمیرگاه و بستن قرارداد به وضعیت COMPLETED.
    """
    form = ManagerReturnForm(request.POST)
    if not form.is_valid():
        err_msg = next(iter(next(iter(form.errors.values()), ['اطلاعات بازگشت ارسال‌شده معتبر نیست.'])))
        messages.error(request, err_msg)
        return redirect('rentals:manager_contract_review', pk=pk)

    try:
        contract, conflicting_contracts = complete_rental_contract(
            contract_id=pk,
            manager=request.user,
            inspection_status=form.cleaned_data['car_status'],
            inspection_note=form.cleaned_data.get('manager_note') or '',
            notify_callback=lambda cid: _dispatch_notification_by_id(notify_rental_completed, cid),
        )
    except RentalContract.DoesNotExist:
        from django.http import Http404
        raise Http404('قرارداد مورد نظر یافت نشد.')
    except ValidationError as exc:
        logger.warning(
            f'Complete rental rejected | contract_id={pk} | manager={request.user.username} | reason={exc.messages}'
        )
        if exc.code == 'invalid_status':
            messages.warning(request, exc.messages[0])
        else:
            messages.error(request, exc.messages[0])
        return redirect('rentals:manager_contract_review', pk=pk)

    logger.info(
        f'Rental completed and car returned | contract_code={contract.contract_code} '
        f'| car_id={contract.car_id} | car_status={contract.car.status} | manager={request.user.username} '
        f'| conflicts={len(conflicting_contracts)}'
    )
    messages.success(
        request,
        f'بازگشت خودرو ثبت و قرارداد {contract.contract_code} با وضعیت «پایان یافته» بسته شد. '
        f'وضعیت خودرو: «{contract.car.get_status_display()}».'
    )
    if conflicting_contracts:
        codes = '، '.join(
            f'{c.contract_code} ({format_jalali_date(c.start_date)} تا {format_jalali_date(c.end_date)})'
            for c in conflicting_contracts
        )
        messages.warning(
            request,
            f'هشدار تعارض تعمیرگاه: خودرو به تعمیرگاه منتقل شد اما قراردادهای تأییدشده آینده ({codes}) '
            'حذف یا لغو نشده‌اند. لطفاً با مشتریان هماهنگ و تعیین تکلیف کنید.',
        )
    return redirect('rentals:manager_contracts_list')


@require_GET
def check_availability_api(request):
    """
    اندپوینت سبک JSON جهت بررسی لحظه‌ای آزاد بودن خودرو در بازه زمانی و محاسبه نرخ اجاره (AJAX/Fetch).
    """
    car_id_raw = (request.GET.get('car_id') or '').strip()
    start_raw = (request.GET.get('start_date') or '').strip()
    end_raw = (request.GET.get('end_date') or '').strip()

    if not car_id_raw:
        return JsonResponse({'available': False, 'message': 'شناسه خودرو ارسال نشده است.'}, status=400)

    if not re.fullmatch(r'[0-9]+', car_id_raw, re.ASCII):
        return JsonResponse({'available': False, 'message': 'شناسه خودرو باید یک عدد صحیح مثبت انگلیسی باشد.'}, status=400)

    try:
        car_id = django_forms.IntegerField(min_value=1, max_value=9223372036854775807).clean(car_id_raw)
    except ValidationError:
        return JsonResponse({'available': False, 'message': 'شناسه خودرو خارج از محدوده مجاز است.'}, status=400)

    car = Car.objects.with_related().filter(pk=car_id).first()
    if car is None:
        return JsonResponse({'available': False, 'message': 'خودرویی با این شناسه یافت نشد.'}, status=404)

    if not start_raw or not end_raw:
        return JsonResponse({
            'available': False,
            'days': 0,
            'daily_price': int(car.daily_price),
            'total_price': 0,
            'message': 'هر دو تاریخ شروع و پایان را انتخاب کنید.',
        }, status=400)

    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', start_raw, re.ASCII) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', end_raw, re.ASCII):
        return JsonResponse({
            'available': False,
            'days': 0,
            'daily_price': int(car.daily_price),
            'total_price': 0,
            'message': 'فرمت تاریخ ارسال‌شده معتبر نیست.',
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

    result = check_car_availability(car, start_date, end_date)
    return JsonResponse({
        'available': result.available,
        'days': result.days,
        'daily_price': int(result.daily_price),
        'total_price': int(result.total_price),
        'error_code': result.error_code,
        'message': result.message,
    })
