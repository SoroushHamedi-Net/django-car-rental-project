from collections import defaultdict
from django.core.management.base import BaseCommand
from django.db.models import F, Q
from django.utils import timezone
from fleet.models import Car, MIN_CAR_YEAR
from rentals.models import RentalContract


def _find_overlaps_by_car(contracts):
    """یافتن جفت‌های متداخل بازه [start_date, end_date) به تفکیک هر خودرو بدون مقایسه O(n^2) سراسری."""
    by_car = defaultdict(list)
    for c in contracts:
        by_car[c.car_id].append(c)

    overlaps = []
    for car_contracts in by_car.values():
        car_contracts.sort(key=lambda item: (item.start_date, item.end_date, item.pk))
        for i, a in enumerate(car_contracts):
            for j in range(i + 1, len(car_contracts)):
                b = car_contracts[j]
                if b.start_date >= a.end_date:
                    break
                if a.start_date < b.end_date and a.end_date > b.start_date:
                    overlaps.append((a, b))
    return overlaps


class Command(BaseCommand):
    help = 'پیش‌بررسی غیرمخرب داده‌های قدیمی (سال‌های شمسی، هم‌پوشانی فعال و تاریخی، تاریخ و مبالغ نامعتبر)'

    def handle(self, *args, **options):
        today = timezone.localdate()
        max_year = today.year + 1
        issues = 0

        self.stdout.write(self.style.NOTICE(f'=== گزارش پیش‌بررسی داده‌ها (تاریخ محلی: {today}) ==='))

        bad_years = list(
            Car.objects.filter(Q(year__lt=MIN_CAR_YEAR) | Q(year__gt=max_year)).order_by('pk')
        )
        if bad_years:
            issues += len(bad_years)
            self.stdout.write(self.style.WARNING(f'[!] خودروهای با سال غیرمیلادی/خارج از بازه ({len(bad_years)} مورد):'))
            for car in bad_years:
                self.stdout.write(f'    - #{car.pk} {car.brand.name} {car.model_name}: year={car.year}')
        else:
            self.stdout.write(self.style.SUCCESS('[OK] سال ساخت همه خودروها معتبر است.'))

        bad_cars = list(
            Car.objects.filter(
                Q(daily_price__lte=0)
                | Q(capacity__lt=1)
                | Q(capacity__gt=30)
                | (Q(latitude__isnull=False) & (Q(latitude__lt=-90) | Q(latitude__gt=90)))
                | (Q(longitude__isnull=False) & (Q(longitude__lt=-180) | Q(longitude__gt=180)))
            ).order_by('pk')
        )
        if bad_cars:
            issues += len(bad_cars)
            self.stdout.write(self.style.WARNING(f'[!] خودروهای با قیمت/ظرفیت/مختصات نامعتبر ({len(bad_cars)} مورد):'))
            for car in bad_cars:
                self.stdout.write(
                    f'    - #{car.pk} {car.brand.name} {car.model_name}: '
                    f'price={car.daily_price}, cap={car.capacity}, lat={car.latitude}, lng={car.longitude}'
                )
        else:
            self.stdout.write(self.style.SUCCESS('[OK] قیمت، ظرفیت و مختصات همه خودروها معتبر است.'))

        bad_dates = RentalContract.objects.filter(end_date__lte=F('start_date')).count()
        bad_prices = RentalContract.objects.filter(Q(daily_rate_snapshot__lte=0) | Q(total_price__lte=0)).count()
        if bad_dates or bad_prices:
            issues += bad_dates + bad_prices
            self.stdout.write(self.style.WARNING(f'[!] قراردادهای نامعتبر: تاریخ={bad_dates}، مبلغ={bad_prices}'))
        else:
            self.stdout.write(self.style.SUCCESS('[OK] تاریخ و مبالغ همه قراردادها معتبر است.'))

        # تداخل عملیاتی فعال دقیقاً مطابق منطق active_holds سامانه (PENDING منقضی‌شده لحاظ نمی‌شود)
        active_holds = list(
            RentalContract.objects.active_holds(today=today).order_by('car_id', 'start_date', 'pk')
        )
        active_overlaps = _find_overlaps_by_car(active_holds)
        if active_overlaps:
            issues += len(active_overlaps)
            self.stdout.write(
                self.style.WARNING(f'[!] تداخل بازه فعال بین قراردادهای معتبر active_holds ({len(active_overlaps)} جفت):')
            )
            for a, b in active_overlaps:
                self.stdout.write(
                    f'    - خودرو #{a.car_id}: {a.contract_code} ({a.status} {a.start_date}..{a.end_date}) '
                    f'<-> {b.contract_code} ({b.status} {b.start_date}..{b.end_date})'
                )
        else:
            self.stdout.write(self.style.SUCCESS('[OK] هیچ هم‌پوشانی فعالی در قراردادهای active_holds یافت نشد.'))

        # تشخیص جداگانه هم‌پوشانی‌های تاریخی (شامل PENDINGهای منقضی‌شده) بدون ایجاد خطای عملیاتی کاذب
        all_pending_or_approved = list(
            RentalContract.objects.filter(status__in=['PENDING', 'APPROVED']).order_by('car_id', 'start_date', 'pk')
        )
        active_pair_ids = {tuple(sorted((a.pk, b.pk))) for a, b in active_overlaps}
        historical_overlaps = [
            (a, b)
            for a, b in _find_overlaps_by_car(all_pending_or_approved)
            if tuple(sorted((a.pk, b.pk))) not in active_pair_ids
        ]
        if historical_overlaps:
            self.stdout.write(
                f'[i] هم‌پوشانی تاریخی شامل درخواست‌های PENDING منقضی‌شده (غیرمسدودکننده): {len(historical_overlaps)} جفت'
            )
            for a, b in historical_overlaps:
                self.stdout.write(
                    f'    - تاریخی خودرو #{a.car_id}: {a.contract_code} ({a.status} {a.start_date}..{a.end_date}) '
                    f'<-> {b.contract_code} ({b.status} {b.start_date}..{b.end_date})'
                )

        expired_pending = RentalContract.objects.expired_pending(today=today).count()
        overdue_approved = RentalContract.objects.approved().filter(end_date__lte=today).count()
        self.stdout.write(f'[i] درخواست‌های PENDING با تاریخ شروع گذشته (خارج از سهمیه): {expired_pending}')
        self.stdout.write(f'[i] قراردادهای APPROVED با پایان تقویمی گذشته و منتظر ثبت بازگشت: {overdue_approved}')

        self.stdout.write(
            self.style.SUCCESS('هیچ رکوردی تغییر یا حذف نشد.')
            if issues == 0
            else self.style.WARNING(f'مجموع موارد نیازمند بررسی مالک داده: {issues} (هیچ رکوردی خودکار تغییر/حذف نشد).')
        )
