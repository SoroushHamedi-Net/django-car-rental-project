import os
import secrets
from datetime import timedelta
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone
from accounts.models import CustomUser
from accounts.permissions import ensure_groups_and_permissions, sync_user_groups
from core.demo_catalog import DEMO_BRANDS, DEMO_CARS, DEMO_CONTRACTS, DEMO_NOTIFICATIONS, DEMO_USERS
from core.models import NotificationLog
from fleet.models import CarBrand, Car
from rentals.models import MAX_PENDING_PER_USER, RentalContract


class Command(BaseCommand):
    help = 'تزریق ایمن و تراکنشی داده‌های نمایشی ناوگان ۲۰ خودرویی با شناسه پایدار، حفظ داده‌های واقعی و گزارش دقیق'

    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='اجرای دستور حتی زمانی که DEBUG=False است',
        )
        parser.add_argument(
            '--refresh-demo-dates',
            action='store_true',
            help='به‌روزرسانی اختیاری تاریخ قراردادهای احرازشده نمایشی (فقط با demo_seed_key معتبر و بدون دستکاری قراردادهای واقعی)',
        )

    def handle(self, *args, **options):
        if not settings.DEBUG and not options.get('force'):
            raise CommandError(
                'اجرای دستور seed_data زمانی که DEBUG=False است مجاز نیست؛ در صورت اطمینان از فلگ --force استفاده کنید.'
            )

        env_admin_password = os.environ.get('SEED_ADMIN_PASSWORD')
        admin_password = env_admin_password or secrets.token_urlsafe(12)
        env_customer_password = os.environ.get('SEED_CUSTOMER_PASSWORD')
        customer_password = env_customer_password or secrets.token_urlsafe(12)
        refresh_demo_dates = bool(options.get('refresh_demo_dates'))

        self.stdout.write(self.style.NOTICE('شروع بارگذاری ایمن داده‌های نمایشی سامانه رنتینو...'))

        report = {
            'new_demo_cars': 0,
            'existing_demo_cars': 0,
            'preserved_unrelated_cars': 0,
            'total_cars': 0,
            'created_contracts': 0,
            'existing_demo_contracts': 0,
            'refreshed_demo_contracts': 0,
            'skipped_conflicting': 0,
            'ambiguous_historical': 0,
            'warnings': [],
        }
        admin_created = False
        customer_created = False

        def add_warning(msg):
            report['warnings'].append(msg)
            self.stdout.write(self.style.WARNING(f'[هشدار] {msg}'))

        with transaction.atomic():
            if connection.vendor == 'postgresql':
                with connection.cursor() as cur:
                    cur.execute('SELECT pg_advisory_xact_lock(%s)', [948172635])

            ensure_groups_and_permissions()

            # ۱. آماده‌سازی کاربران نمایشی با شناسه پایدار و بدون تصرف حساب‌های غیرمرتبط
            demo_users_by_key = {}
            for spec in DEMO_USERS:
                dkey = spec['demo_seed_key']
                user = CustomUser.objects.filter(demo_seed_key=dkey).first()
                if user is not None:
                    update_fields = []
                    if spec['username'] == 'manager2' and user.last_name == 'نوراسفرد':
                        user.last_name = 'نورس فرد'
                        update_fields.append('last_name')
                    if spec['password_group'] == 'admin' and user.email in (
                        'soroush@rentino.ir',
                        'soroush@carrental.ir',
                        'noora@rentino.ir',
                        'noora@carrental.ir',
                    ):
                        user.email = spec['email']
                        update_fields.append('email')
                    if update_fields:
                        user.save(update_fields=update_fields)
                    sync_user_groups(user)
                    demo_users_by_key[dkey] = user
                    continue

                conflict_user = CustomUser.objects.filter(
                    Q(username=spec['username']) | Q(phone_number=spec['phone_number'])
                ).first()
                if conflict_user is not None:
                    report['skipped_conflicting'] += 1
                    report['ambiguous_historical'] += 1
                    add_warning(
                        f'کاربر موجود «{conflict_user.username}» بدون شناسه نمایشی با مشخصات '
                        f'«{spec["username"]}» تداخل دارد و بدون تغییر حفظ شد.'
                    )
                    continue

                raw_pwd = admin_password if spec['password_group'] == 'admin' else customer_password
                user = CustomUser(
                    demo_seed_key=dkey,
                    username=spec['username'],
                    email=spec['email'],
                    first_name=spec['first_name'],
                    last_name=spec['last_name'],
                    role=spec['role'],
                    phone_number=spec['phone_number'],
                    national_code=spec['national_code'],
                    is_staff=spec['is_staff'],
                    is_superuser=spec['is_superuser'],
                    is_email_verified=spec['is_email_verified'],
                    is_phone_verified=spec['is_phone_verified'],
                )
                user.set_password(raw_pwd)
                user.save()
                sync_user_groups(user)
                demo_users_by_key[dkey] = user
                if spec['password_group'] == 'admin':
                    admin_created = True
                    self.stdout.write(self.style.SUCCESS(f'کاربر مدیر ({spec["username"]}) با موفقیت ساخته شد.'))
                else:
                    customer_created = True

            if admin_created and not env_admin_password:
                self.stdout.write(self.style.WARNING(f'رمز عبور موقت مدیران (SEED_ADMIN_PASSWORD): {admin_password}'))
            if customer_created and not env_customer_password:
                self.stdout.write(self.style.WARNING(f'رمز عبور موقت مشتریان (SEED_CUSTOMER_PASSWORD): {customer_password}'))

            # ۲. برندهای خودرو (ایجاد در صورت نبود، بدون دستکاری برندهای موجود)
            brands = {}
            for name, country in DEMO_BRANDS:
                brand, _ = CarBrand.objects.get_or_create(name=name, defaults={'country': country})
                brands[name] = brand

            # ۳. آماده‌سازی ۲۰ خودروی نمایشی با demo_seed_key پایدار (بدون تکیه بر برند+مدل+سال)
            manager1 = demo_users_by_key.get('demo:user:manager1')
            demo_cars_by_key = {}
            for spec in DEMO_CARS:
                dkey = spec['demo_seed_key']
                brand = brands[spec['brand_name']]

                unkeyed_lookalikes = Car.objects.filter(
                    demo_seed_key__isnull=True,
                    brand=brand,
                    model_name=spec['model_name'],
                    year=spec['year'],
                ).count()
                if unkeyed_lookalikes:
                    report['ambiguous_historical'] += unkeyed_lookalikes
                    add_warning(
                        f'{unkeyed_lookalikes} خودروی مستقل/تاریخی با مشخصات مشابه '
                        f'{brand.name} {spec["model_name"]} ({spec["year"]}) شناسایی شد و بدون تغییر حفظ گردید.'
                    )

                car = Car.objects.filter(demo_seed_key=dkey).first()
                if car is not None:
                    report['existing_demo_cars'] += 1
                    demo_cars_by_key[dkey] = car
                    continue

                car = Car.objects.create(
                    demo_seed_key=dkey,
                    brand=brand,
                    model_name=spec['model_name'],
                    year=spec['year'],
                    daily_price=spec['daily_price'],
                    capacity=spec['capacity'],
                    status=spec['status'],
                    pickup_address=spec['pickup_address'],
                    latitude=spec['latitude'],
                    longitude=spec['longitude'],
                    demo_image=spec['demo_image'],
                    features=spec['features'],
                    created_by=manager1,
                )
                report['new_demo_cars'] += 1
                demo_cars_by_key[dkey] = car

            # ۴. آماده‌سازی ۱۱ قرارداد نمایشی (فقط روی خودروها و مشتریان احرازشده نمایشی)
            today = timezone.localdate()
            for seed_key, user_key, car_key, start_off, end_off, status, note in DEMO_CONTRACTS:
                demo_key = f'demo:contract:{seed_key}'
                stable_code = f'CR-{seed_key}'[:24]
                start_date = today + timedelta(days=start_off)
                end_date = today + timedelta(days=end_off)

                existing_contract = RentalContract.objects.filter(demo_seed_key=demo_key).first()
                if existing_contract is not None:
                    report['existing_demo_contracts'] += 1
                    if refresh_demo_dates:
                        if self._try_refresh_demo_contract(existing_contract, start_date, end_date, status, today, add_warning):
                            report['refreshed_demo_contracts'] += 1
                        else:
                            report['skipped_conflicting'] += 1
                    continue

                unkeyed_code = RentalContract.objects.filter(contract_code=stable_code).first()
                if unkeyed_code is not None:
                    report['skipped_conflicting'] += 1
                    add_warning(f'کد قرارداد {stable_code} متعلق به رکورد غیرنمایشی است و رد شد.')
                    continue

                customer = demo_users_by_key.get(user_key)
                car = demo_cars_by_key.get(car_key)
                if customer is None or car is None:
                    report['skipped_conflicting'] += 1
                    add_warning(f'قرارداد {stable_code} به‌دلیل در دسترس نبودن حساب/خودروی نمایشی مرتبط رد شد.')
                    continue

                if status in ('PENDING', 'APPROVED') and RentalContract.objects.active_holds(today=today).filter(
                    car=car,
                    start_date__lt=end_date,
                    end_date__gt=start_date,
                ).exists():
                    report['skipped_conflicting'] += 1
                    add_warning(f'رد شدن نمونه {stable_code} به‌دلیل تداخل زمانی با داده موجود روی {car.short_label}.')
                    continue

                if status == 'APPROVED' and start_date <= today and car.status == 'MAINTENANCE':
                    report['skipped_conflicting'] += 1
                    add_warning(f'رد شدن نمونه {stable_code} زیرا {car.short_label} در وضعیت تعمیرگاه است.')
                    continue

                if status == 'PENDING' and start_date >= today:
                    if RentalContract.objects.for_customer(customer).active_pending(today=today).count() >= MAX_PENDING_PER_USER:
                        report['skipped_conflicting'] += 1
                        add_warning(f'رد شدن نمونه {stable_code} به‌دلیل تکمیل سقف درخواست معلق {customer.username}.')
                        continue

                contract = RentalContract(
                    demo_seed_key=demo_key,
                    contract_code=stable_code,
                    customer=customer,
                    car=car,
                    start_date=start_date,
                    end_date=end_date,
                    daily_rate_snapshot=car.daily_price,
                    status=status,
                    manager_note=note,
                    reviewed_by=manager1 if status in ['APPROVED', 'REJECTED', 'COMPLETED'] else None,
                )
                contract.save()
                if status == 'APPROVED' and start_date <= today:
                    RentalContract.sync_car_status(car)
                report['created_contracts'] += 1

            # ۵. اعلان‌های نمونه نمایشی
            for notif in DEMO_NOTIFICATIONS:
                if NotificationLog.objects.filter(demo_seed_key=notif['demo_seed_key']).exists():
                    continue
                if NotificationLog.objects.filter(event_key=notif['event_key']).exists():
                    report['skipped_conflicting'] += 1
                    add_warning(f'رویداد اعلان {notif["event_key"]} بدون کلید نمایشی موجود است و دست نخورد.')
                    continue
                recipient = demo_users_by_key.get(notif['user_seed_key'])
                if recipient is None:
                    report['skipped_conflicting'] += 1
                    continue
                NotificationLog.objects.create(
                    demo_seed_key=notif['demo_seed_key'],
                    event_key=notif['event_key'],
                    recipient=recipient,
                    channel=notif['channel'],
                    status=notif['status'],
                    subject=notif['subject'],
                    message=notif['message'],
                    is_sent=notif['is_sent'],
                )

            report['preserved_unrelated_cars'] = Car.objects.filter(demo_seed_key__isnull=True).count()
            report['total_cars'] = Car.objects.count()

        # ۶. گزارش دقیق و غیرگمراه‌کننده
        self.stdout.write(
            self.style.SUCCESS(
                f'خودروهای نمایشی جدید: {report["new_demo_cars"]} | '
                f'خودروهای نمایشی موجود: {report["existing_demo_cars"]} | '
                f'خودروهای مستقل حفظ‌شده: {report["preserved_unrelated_cars"]} | '
                f'مجموع کل ناوگان در پایگاه‌داده: {report["total_cars"]}'
            )
        )
        self.stdout.write(
            self.style.SUCCESS(
                f'قراردادهای نمایشی جدید: {report["created_contracts"]} | '
                f'قراردادهای نمایشی موجود: {report["existing_demo_contracts"]} | '
                f'رکوردهای تداخلی ردشده: {report["skipped_conflicting"]} | '
                f'موارد مبهم/هم‌نام حفظ‌شده: {report["ambiguous_historical"]} | '
                f'هشدارها: {len(report["warnings"])}'
            )
        )
        if refresh_demo_dates:
            self.stdout.write(
                self.style.NOTICE(f'قراردادهای نمایشی به‌روزرسانی‌شده با --refresh-demo-dates: {report["refreshed_demo_contracts"]}')
            )
        self.stdout.write(self.style.SUCCESS('بارگذاری داده‌های نمایشی با موفقیت کامل انجام شد!'))

    @staticmethod
    def _try_refresh_demo_contract(contract, start_date, end_date, target_status, today, add_warning):
        """به‌روزرسانی امن تاریخ فقط برای قراردادهای احرازشده دارای demo_seed_key در نبود تداخل."""
        if not contract.demo_seed_key or not contract.car.demo_seed_key or not contract.customer.demo_seed_key:
            return False
        if contract.start_date == start_date and contract.end_date == end_date and contract.status == target_status:
            return False
        if target_status in ('PENDING', 'APPROVED') and RentalContract.objects.active_holds(today=today).filter(
            car=contract.car,
            start_date__lt=end_date,
            end_date__gt=start_date,
        ).exclude(pk=contract.pk).exists():
            add_warning(f'به‌روزرسانی تاریخ {contract.contract_code} به‌دلیل تداخل با قرارداد دیگر رد شد.')
            return False
        if target_status == 'APPROVED' and start_date <= today and contract.car.status == 'MAINTENANCE':
            add_warning(f'به‌روزرسانی تاریخ {contract.contract_code} زیرا خودرو در تعمیرگاه است رد شد.')
            return False
        if target_status == 'PENDING' and start_date >= today:
            active_pending = RentalContract.objects.for_customer(contract.customer).active_pending(today=today).exclude(pk=contract.pk).count()
            if active_pending >= MAX_PENDING_PER_USER:
                add_warning(f'به‌روزرسانی تاریخ {contract.contract_code} به‌دلیل سقف درخواست معلق مشتری رد شد.')
                return False
        contract.start_date = start_date
        contract.end_date = end_date
        contract.status = target_status
        contract.daily_rate_snapshot = contract.car.daily_price
        contract.total_price = contract.car.daily_price * max(1, (end_date - start_date).days)
        contract.save(update_fields=['start_date', 'end_date', 'status', 'daily_rate_snapshot', 'total_price', 'updated_at'])
        if contract.car.status != 'MAINTENANCE':
            has_active = RentalContract.objects.active_unreturned_on_or_before(contract.car, today).exists()
            desired_status = 'RENTED' if has_active else 'AVAILABLE'
            if contract.car.status != desired_status:
                contract.car.status = desired_status
                contract.car.save(update_fields=['status', 'updated_at'])
        return True
