from django.contrib import admin
from django.core.exceptions import ValidationError
from django.db import router, transaction
from rentals.services import validate_car_status_transition
from .forms import CarForm
from .models import CarBrand, Car


@admin.register(CarBrand)
class CarBrandAdmin(admin.ModelAdmin):
    list_display = ('name', 'country', 'created_at')
    search_fields = ('name', 'country')
    ordering = ('name',)


@admin.register(Car)
class CarAdmin(admin.ModelAdmin):
    form = CarForm
    list_display = (
        'id', 'model_name', 'brand', 'year', 'daily_price',
        'capacity', 'status', 'pickup_address', 'created_at'
    )
    list_filter = ('status', 'brand', 'year', 'capacity')
    search_fields = ('id', 'model_name', 'brand__name', 'pickup_address', 'features')
    readonly_fields = ('version', 'created_at', 'updated_at')
    ordering = ('-created_at',)

    def get_form(self, request, obj=None, change=False, **kwargs):
        form_cls = super().get_form(request, obj=obj, change=change, **kwargs)
        if obj is not None:
            class VersionedCarAdminForm(form_cls):
                def __init__(self, *f_args, **f_kwargs):
                    f_kwargs.setdefault('require_version', True)
                    super().__init__(*f_args, **f_kwargs)
            return VersionedCarAdminForm
        return form_cls

    def get_object(self, request, object_id, from_field=None):
        queryset = self.get_queryset(request)
        model = queryset.model
        field = (
            model._meta.pk if from_field is None else model._meta.get_field(from_field)
        )
        try:
            object_id = field.to_python(object_id)
            qs = queryset
            if request.method == 'POST' and transaction.get_connection(using=router.db_for_write(model)).in_atomic_block:
                qs = qs.select_for_update(of=('self',))
            return qs.get(**{field.name: object_id})
        except (model.DoesNotExist, ValidationError, ValueError):
            return None

    def save_model(self, request, obj, form, change):
        if change and obj.pk:
            with transaction.atomic():
                locked_car = Car.objects.select_for_update(of=('self',)).get(pk=obj.pk)
                submitted_ver = form.cleaned_data.get('record_version') if form is not None and hasattr(form, 'cleaned_data') else None
                if submitted_ver is None:
                    raise ValidationError('شناسه نسخه ویرایش خودرو ارسال نشده است؛ لطفاً صفحه را بازآوری و دوباره بررسی کنید.')
                if submitted_ver != locked_car.version:
                    raise ValidationError('اطلاعات این خودرو هم‌زمان تغییر کرده است؛ لطفاً صفحه را بازآوری و دوباره بررسی کنید.')
                if obj.status != locked_car.status:
                    validate_car_status_transition(locked_car, obj.status)
                obj.version = locked_car.version
                super().save_model(request, obj, form, change)
            return
        super().save_model(request, obj, form, change)
