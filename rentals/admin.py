from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from core.notifications import (
    notify_rental_approved,
    notify_rental_completed,
    notify_rental_created,
    notify_rental_rejected,
)
from .models import RentalContract
from .services import (
    complete_rental_contract,
    create_rental_request,
    get_overdue_return_conflicts,
    review_rental_contract,
)


def _notify(func, contract_id):
    contract = RentalContract.objects.with_related().filter(pk=contract_id).first()
    if contract is not None:
        func(contract)


@admin.register(RentalContract)
class RentalContractAdmin(admin.ModelAdmin):
    list_display = (
        'contract_code', 'customer', 'car', 'start_date',
        'end_date', 'daily_rate_snapshot', 'total_price', 'status',
        'overdue_warning', 'reviewed_by', 'created_at'
    )
    list_filter = ('status', 'start_date', 'end_date', 'created_at')
    search_fields = (
        'contract_code', 'customer__username', 'customer__first_name',
        'customer__last_name', 'customer__phone_number', 'car__model_name',
        'car__brand__name'
    )
    readonly_fields = (
        'contract_code', 'customer', 'car', 'start_date', 'end_date',
        'daily_rate_snapshot', 'total_price', 'status', 'overdue_warning',
        'reviewed_by', 'created_at', 'updated_at',
    )
    ordering = ('-created_at',)
    actions = [
        'action_approve_contracts',
        'action_reject_contracts',
        'action_complete_available',
        'action_complete_maintenance',
    ]

    @admin.display(description='هشدار بازگشت / تعارض')
    def overdue_warning(self, obj):
        if not obj or not obj.pk:
            return '—'
        conflicts = get_overdue_return_conflicts(obj.car)
        if obj.is_overdue_return and conflicts:
            codes = '، '.join(c.contract_code for c in conflicts)
            return f'تعارض بازگشت معوق با رزرو آینده ({codes})'
        if obj.is_overdue_return:
            return 'منتظر ثبت بازگشت واقعی'
        if obj.status == 'APPROVED' and conflicts and any(c.pk == obj.pk for c in conflicts):
            return 'متأثر از بازگشت معوق قبلی روی این خودرو'
        return '—'

    def get_readonly_fields(self, request, obj=None):
        if obj is None:
            return ('contract_code', 'daily_rate_snapshot', 'total_price', 'status', 'overdue_warning', 'reviewed_by', 'created_at', 'updated_at')
        return self.readonly_fields

    def has_add_permission(self, request):
        # ایجاد مستقیم قرارداد از پنل استاندارد ادمین غیرفعال است تا سهمیه و قفل‌گذاری فقط از گردش‌کار رسمی اجرا شود.
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if not change:
            created, _ = create_rental_request(
                car_id=obj.car_id,
                customer=obj.customer,
                start_date=obj.start_date,
                end_date=obj.end_date,
                notify_callback=lambda cid: _notify(notify_rental_created, cid),
            )
            obj.pk = created.pk
            obj.contract_code = created.contract_code
            obj.daily_rate_snapshot = created.daily_rate_snapshot
            obj.total_price = created.total_price
            obj.status = created.status
            obj.reviewed_by = created.reviewed_by
            obj.created_at = created.created_at
            obj.updated_at = created.updated_at
            return

        # برای قراردادهای موجود فقط یادداشت مدیر روی ردیف قفل‌شده ذخیره می‌شود
        # تا هیچ نمونه کهنه‌ای وضعیت، بررسی‌کننده یا نرخ تاریخی تأییدشده را برنگرداند.
        with transaction.atomic():
            locked = RentalContract.objects.select_for_update(of=('self',)).get(pk=obj.pk)
            locked.manager_note = obj.manager_note
            locked.save(update_fields=['manager_note', 'updated_at'])
            obj.contract_code = locked.contract_code
            obj.customer_id = locked.customer_id
            obj.car_id = locked.car_id
            obj.start_date = locked.start_date
            obj.end_date = locked.end_date
            obj.daily_rate_snapshot = locked.daily_rate_snapshot
            obj.total_price = locked.total_price
            obj.status = locked.status
            obj.reviewed_by = locked.reviewed_by
            obj.created_at = locked.created_at
            obj.updated_at = locked.updated_at

    @admin.action(description='تأیید درخواست‌های معلق انتخاب‌شده (از مسیر گردش‌کار)')
    def action_approve_contracts(self, request, queryset):
        ok, err = 0, 0
        for contract in queryset:
            try:
                review_rental_contract(
                    contract_id=contract.pk,
                    manager=request.user,
                    decision='APPROVED',
                    manager_note=contract.manager_note,
                    notify_approved_callback=lambda cid: _notify(notify_rental_approved, cid),
                )
                ok += 1
            except (PermissionDenied, ValidationError) as exc:
                err += 1
                self.message_user(request, f'{contract.contract_code}: {exc}', level=messages.ERROR)
        if ok:
            self.message_user(request, f'{ok} قرارداد با موفقیت تأیید شد.', level=messages.SUCCESS)
        elif err == 0:
            self.message_user(request, 'قراردادی انتخاب نشده است.', level=messages.INFO)

    @admin.action(description='رد درخواست‌های معلق انتخاب‌شده (از مسیر گردش‌کار)')
    def action_reject_contracts(self, request, queryset):
        ok = 0
        for contract in queryset:
            try:
                review_rental_contract(
                    contract_id=contract.pk,
                    manager=request.user,
                    decision='REJECTED',
                    manager_note=contract.manager_note,
                    notify_rejected_callback=lambda cid: _notify(notify_rental_rejected, cid),
                )
                ok += 1
            except (PermissionDenied, ValidationError) as exc:
                self.message_user(request, f'{contract.contract_code}: {exc}', level=messages.ERROR)
        if ok:
            self.message_user(request, f'{ok} درخواست با موفقیت رد شد.', level=messages.SUCCESS)

    @admin.action(description='ثبت بازگشت سالم خودرو برای قراردادهای فعال')
    def action_complete_available(self, request, queryset):
        ok = 0
        for contract in queryset:
            try:
                complete_rental_contract(
                    contract_id=contract.pk,
                    manager=request.user,
                    inspection_status='AVAILABLE',
                    notify_callback=lambda cid: _notify(notify_rental_completed, cid),
                )
                ok += 1
            except ValidationError as exc:
                self.message_user(request, f'{contract.contract_code}: {exc.messages[0]}', level=messages.ERROR)
        if ok:
            self.message_user(request, f'{ok} قرارداد با وضعیت سالم بسته شد.', level=messages.SUCCESS)

    @admin.action(description='ثبت بازگشت و انتقال خودرو به تعمیرگاه')
    def action_complete_maintenance(self, request, queryset):
        ok = 0
        for contract in queryset:
            try:
                _, conflicts = complete_rental_contract(
                    contract_id=contract.pk,
                    manager=request.user,
                    inspection_status='MAINTENANCE',
                    notify_callback=lambda cid: _notify(notify_rental_completed, cid),
                )
                ok += 1
                if conflicts:
                    codes = '، '.join(c.contract_code for c in conflicts)
                    self.message_user(
                        request,
                        f'هشدار تعارض تعمیرگاه برای {contract.contract_code}: رزروهای آینده ({codes}) دست‌نخورده باقی ماندند.',
                        level=messages.WARNING,
                    )
            except ValidationError as exc:
                self.message_user(request, f'{contract.contract_code}: {exc.messages[0]}', level=messages.ERROR)
        if ok:
            self.message_user(request, f'{ok} قرارداد بسته و خودرو به تعمیرگاه منتقل شد.', level=messages.SUCCESS)
