from datetime import timedelta
from decimal import Decimal
from django.contrib.admin.sites import AdminSite
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from fleet.admin import CarAdmin
from fleet.forms import CarForm, CarStatusUpdateForm
from fleet.models import Car, CarBrand
from rentals.admin import RentalContractAdmin
from rentals.forms import RentalRequestForm
from rentals.models import MAX_PENDING_PER_USER, RentalContract
from rentals.services import (
    check_car_availability,
    create_rental_request,
    review_rental_contract,
)


class Phase2RentalIntegrityTests(TestCase):
    def setUp(self):
        self.manager1 = CustomUser.objects.create_user(
            username='v2_mgr1',
            email='v2_mgr1@example.com',
            password='StrongPassword!123',
            phone_number='09129100001',
            role='MANAGER',
        )
        self.manager2 = CustomUser.objects.create_user(
            username='v2_mgr2',
            email='v2_mgr2@example.com',
            password='StrongPassword!123',
            phone_number='09129100002',
            role='MANAGER',
        )
        self.customer1 = CustomUser.objects.create_user(
            username='v2_cust1',
            email='v2_cust1@example.com',
            password='StrongPassword!123',
            phone_number='09129100011',
            role='CUSTOMER',
        )
        self.customer2 = CustomUser.objects.create_user(
            username='v2_cust2',
            email='v2_cust2@example.com',
            password='StrongPassword!123',
            phone_number='09129100012',
            role='CUSTOMER',
        )
        self.brand = CarBrand.objects.create(name='تویوتا', country='ژاپن')
        self.car = Car.objects.create(
            brand=self.brand,
            model_name='Corolla V2',
            year=2023,
            daily_price=Decimal('3500000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='تهران، بلوار کشاورز',
        )
        self.car2 = Car.objects.create(
            brand=self.brand,
            model_name='Camry V2',
            year=2023,
            daily_price=Decimal('4500000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='تهران، ونک',
        )

    # --- ج۱, #8, #16: Overdue return blocks immediate start across all paths ---
    def test_j1_overdue_return_blocks_immediate_rental_across_all_paths_and_preserves_future_and_adjacent(self):
        today = timezone.localdate()
        # قرارداد سررسیدگذشته (پایان دیروز و هنوز APPROVED بدون ثبت بازگشت)
        RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today - timedelta(days=4),
            end_date=today - timedelta(days=1),
            status='APPROVED',
        )

        # ۱. شروع فوری از امروز باید در همه مسیرها مسدود شود
        self.assertNotIn(
            self.car,
            Car.objects.available_for_dates(today, today + timedelta(days=2)),
        )
        avail_today = check_car_availability(self.car, today, today + timedelta(days=2))
        self.assertFalse(avail_today.available)

        api_today = self.client.get(
            reverse('rentals:check_availability'),
            data={
                'car_id': self.car.pk,
                'start_date': today.isoformat(),
                'end_date': (today + timedelta(days=2)).isoformat(),
            },
        )
        self.assertFalse(api_today.json()['available'])

        form_today = RentalRequestForm(
            data={
                'start_date': today.isoformat(),
                'end_date': (today + timedelta(days=2)).isoformat(),
            },
            car=self.car,
            user=self.customer2,
        )
        self.assertFalse(form_today.is_valid())

        with self.assertRaises(ValidationError):
            create_rental_request(
                car_id=self.car.pk,
                customer=self.customer2,
                start_date=today,
                end_date=today + timedelta(days=2),
            )

        with self.assertRaises(ValidationError):
            RentalContract(
                customer=self.customer2,
                car=self.car,
                start_date=today,
                end_date=today + timedelta(days=2),
                status='PENDING',
            ).full_clean()

        # اگر درخواست معلقی قبلاً برای شروع امروز ثبت شده بود، مدیر نباید بتواند با وجود بازگشت معوق تأییدش کند
        pre_pending = RentalContract.objects.create(
            customer=self.customer2,
            car=self.car,
            start_date=today,
            end_date=today + timedelta(days=2),
            status='PENDING',
        )
        with self.assertRaises(ValidationError):
            review_rental_contract(
                contract_id=pre_pending.pk,
                manager=self.manager1,
                decision='APPROVED',
            )
        pre_pending.status = 'CANCELLED'
        pre_pending.save(update_fields=['status'])

        # ۲. تاریخ‌های کاملاً آینده (start_date > today) نباید دائماً مسدود شوند
        future_start = today + timedelta(days=2)
        future_end = today + timedelta(days=4)
        self.assertIn(self.car, Car.objects.available_for_dates(future_start, future_end))
        self.assertTrue(check_car_availability(self.car, future_start, future_end).available)
        api_future = self.client.get(
            reverse('rentals:check_availability'),
            data={
                'car_id': self.car.pk,
                'start_date': future_start.isoformat(),
                'end_date': future_end.isoformat(),
            },
        )
        self.assertTrue(api_future.json()['available'])

        # ۳. بازه مجاور قرارداد فعال (غیرمعوق) روی خودروی دوم باید همچنان مجاز باشد
        RentalContract.objects.create(
            customer=self.customer1,
            car=self.car2,
            start_date=today,
            end_date=today + timedelta(days=3),
            status='APPROVED',
        )
        adj_start = today + timedelta(days=3)
        adj_end = today + timedelta(days=5)
        self.assertIn(self.car2, Car.objects.available_for_dates(adj_start, adj_end))
        self.assertTrue(check_car_availability(self.car2, adj_start, adj_end).available)

    def test_j1_overdue_return_conflicting_with_upcoming_approved_warns_manager_and_preserves_future(self):
        today = timezone.localdate()
        overdue = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today - timedelta(days=4),
            end_date=today - timedelta(days=1),
            status='APPROVED',
        )
        upcoming = RentalContract.objects.create(
            customer=self.customer2,
            car=self.car,
            start_date=today + timedelta(days=1),
            end_date=today + timedelta(days=3),
            status='APPROVED',
        )

        self.client.force_login(self.manager1)
        for url in (
            reverse('accounts:manager_dashboard'),
            reverse('rentals:manager_contracts_list'),
            reverse('rentals:manager_contract_review', args=[overdue.pk]),
            reverse('fleet:manager_car_list'),
        ):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            html = resp.content.decode('utf-8')
            self.assertIn('تعارض بازگشت معوق', html, f'Missing overdue conflict warning at {url}')

        upcoming.refresh_from_db()
        self.assertEqual(upcoming.status, 'APPROVED')

    # --- ج۲, #5, #18: Pending quota enforced everywhere including Admin ---
    def test_j2_pending_quota_enforced_across_admin_service_form_and_model(self):
        today = timezone.localdate()
        extra_cars = [
            Car.objects.create(
                brand=self.brand,
                model_name=f'QuotaCar-{i}',
                year=2022,
                daily_price=Decimal('2000000'),
                capacity=4,
            )
            for i in range(MAX_PENDING_PER_USER + 1)
        ]
        for i in range(MAX_PENDING_PER_USER):
            create_rental_request(
                car_id=extra_cars[i].pk,
                customer=self.customer1,
                start_date=today + timedelta(days=10 + i),
                end_date=today + timedelta(days=12 + i),
            )

        # ۴امین درخواست در مدل (full_clean) باید رد شود
        with self.assertRaises(ValidationError):
            RentalContract(
                customer=self.customer1,
                car=extra_cars[-1],
                start_date=today + timedelta(days=20),
                end_date=today + timedelta(days=22),
                status='PENDING',
            ).full_clean()

        # مسیر Django Admin: ایجاد مستقیم باید غیرفعال باشد و ذخیره برنامه‌ای نیز سهمیه را بشناسد
        ma = RentalContractAdmin(RentalContract, AdminSite())
        rf = RequestFactory().get('/admin/rentals/rentalcontract/add/')
        rf.user = self.manager1
        self.assertFalse(ma.has_add_permission(rf))

        self.manager1.is_superuser = True
        self.manager1.is_staff = True
        self.manager1.save()
        self.client.force_login(self.manager1)
        admin_add_resp = self.client.get('/admin/rentals/rentalcontract/add/')
        self.assertEqual(admin_add_resp.status_code, 403)

        fourth_obj = RentalContract(
            customer=self.customer1,
            car=extra_cars[-1],
            start_date=today + timedelta(days=20),
            end_date=today + timedelta(days=22),
            status='PENDING',
        )
        with self.assertRaises(ValidationError):
            ma.save_model(rf, fourth_obj, form=None, change=False)

    # --- ج۳, #17: DB-level ExclusionConstraint for overlapping APPROVED contracts ---
    def test_j3_postgresql_exclusion_constraint_blocks_overlapping_approved_only(self):
        self.assertEqual(connection.vendor, 'postgresql')
        today = timezone.localdate()
        RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=10),
            status='APPROVED',
        )
        # ایجاد مستقیم ORM برای APPROVED متداخل باید با خطای PostgreSQL (IntegrityError) رد شود
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                RentalContract.objects.create(
                    customer=self.customer2,
                    car=self.car,
                    start_date=today + timedelta(days=8),
                    end_date=today + timedelta(days=12),
                    status='APPROVED',
                )

        # بازه مجاور [today+10, today+13) باید در سطح دیتابیس مجاز باشد
        adj = RentalContract.objects.create(
            customer=self.customer2,
            car=self.car,
            start_date=today + timedelta(days=10),
            end_date=today + timedelta(days=13),
            status='APPROVED',
        )
        self.assertEqual(adj.status, 'APPROVED')

    # --- ج۴, #2, #9: Concurrent/stale CarForm edits & unchanged status on MAINTENANCE ---
    def test_j4_stale_car_form_save_rejected_under_lock_and_maintenance_price_edit_allowed(self):
        today = timezone.localdate()
        self.car.status = 'RENTED'
        self.car.save(update_fields=['status'])

        # فرم قبلاً ساخته شده در حافظه قبل از ثبت قرارداد فعال امروز
        stale_form = CarForm(
            data={
                'brand': self.brand.pk,
                'model_name': self.car.model_name,
                'year': self.car.year,
                'daily_price': 4000000,
                'capacity': 5,
                'status': 'AVAILABLE',
                'pickup_address': 'تهران',
            },
            instance=Car.objects.get(pk=self.car.pk),
        )
        self.assertTrue(stale_form.is_valid(), stale_form.errors)

        # در این میان یک قرارداد فعال امروز تأیید می‌شود
        RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today,
            end_date=today + timedelta(days=3),
            status='APPROVED',
        )

        # ذخیره فرم کهنه باید در لایه قفل متوقف شود و خودرو را AVAILABLE نکند
        with self.assertRaises(ValidationError):
            stale_form.save()
        self.car.refresh_from_db()
        self.assertEqual(self.car.status, 'RENTED')

        # همچنین اگر خودرو از قبل MAINTENANCE است و رزرو آینده دارد، ویرایش قیمت بدون تغییر وضعیت نباید خطا بدهد
        maint_car = Car.objects.create(
            brand=self.brand,
            model_name='MaintPriceEdit',
            year=2022,
            daily_price=Decimal('3000000'),
            capacity=4,
            status='MAINTENANCE',
            pickup_address='تهران',
        )
        RentalContract.objects.create(
            customer=self.customer2,
            car=maint_car,
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=7),
            status='APPROVED',
        )
        edit_price_form = CarForm(
            data={
                'brand': self.brand.pk,
                'model_name': maint_car.model_name,
                'year': maint_car.year,
                'daily_price': 3600000,
                'capacity': 4,
                'status': 'MAINTENANCE',
                'pickup_address': 'تهران',
            },
            instance=maint_car,
        )
        self.assertTrue(edit_price_form.is_valid(), edit_price_form.errors)
        saved_maint = edit_price_form.save()
        self.assertEqual(saved_maint.daily_price, Decimal('3600000'))

    # --- ج۵, #18, #19: RentalContractAdmin stale note edit must not revert status ---
    def test_j5_admin_stale_note_edit_does_not_overwrite_concurrent_approval(self):
        today = timezone.localdate()
        contract = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today + timedelta(days=4),
            end_date=today + timedelta(days=6),
            status='PENDING',
        )
        stale_obj = RentalContract.objects.get(pk=contract.pk)

        # مدیر دیگر قرارداد را تأیید می‌کند
        review_rental_contract(
            contract_id=contract.pk,
            manager=self.manager2,
            decision='APPROVED',
            manager_note='تأیید رسمی',
        )

        # ادمین روی نمونه کهنه فقط یادداشت را تغییر داده و save_model را صدا می‌زند
        stale_obj.manager_note = 'یادداشت جدید ادمین'
        ma = RentalContractAdmin(RentalContract, AdminSite())
        rf = RequestFactory().post(f'/admin/rentals/rentalcontract/{contract.pk}/change/')
        rf.user = self.manager1
        ma.save_model(rf, stale_obj, form=None, change=True)

        contract.refresh_from_db()
        self.assertEqual(contract.status, 'APPROVED')
        self.assertEqual(contract.reviewed_by_id, self.manager2.pk)
        self.assertEqual(contract.manager_note, 'یادداشت جدید ادمین')


class Phase3AccountAndNotificationTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username='p3_user',
            email='p3_old@example.com',
            password='StrongPassword!123',
            phone_number='09129200001',
            role='CUSTOMER',
            is_email_verified=True,
            is_phone_verified=True,
        )

    # --- ج۶, #25: Changing email/phone outside profile form resets flag & invalidates tokens ---
    def test_j6_model_and_admin_contact_change_resets_verification_only_for_changed_channel(self):
        from accounts.admin import CustomUserAdmin
        from accounts.models import VerificationToken
        from core.notifications import issue_email_verification, issue_sms_otp

        email_tok, _ = issue_email_verification(self.user)
        sms_tok, _ = issue_sms_otp(self.user)

        # تغییر فیلد غیرمرتبط نباید پرچم‌ها را پاک کند
        self.user.first_name = 'نام جدید'
        self.user.save()
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_email_verified)
        self.assertTrue(self.user.is_phone_verified)

        # تغییر مستقیم ایمیل روی مدل باید فقط is_email_verified را پاک و توکن ایمیل را باطل کند
        self.user.email = 'p3_new@example.com'
        self.user.save(update_fields=['email'])
        self.user.refresh_from_db()
        email_tok.refresh_from_db()
        sms_tok.refresh_from_db()
        self.assertFalse(self.user.is_email_verified)
        self.assertTrue(self.user.is_phone_verified)
        self.assertTrue(email_tok.is_used)
        self.assertFalse(sms_tok.is_used)

        # تغییر شماره همراه در Django Admin باید is_phone_verified را پاک و توکن پیامک را باطل کند
        ua = CustomUserAdmin(CustomUser, AdminSite())
        rf = RequestFactory().post(f'/admin/accounts/customuser/{self.user.pk}/change/')
        rf.user = self.user
        self.user.phone_number = '09129200002'
        ua.save_model(rf, self.user, form=None, change=True)
        self.user.refresh_from_db()
        sms_tok.refresh_from_db()
        self.assertFalse(self.user.is_phone_verified)
        self.assertTrue(sms_tok.is_used)

    # --- ج۷الف, #60: Notification retry after FAILED and UNKNOWN suppression ---
    def test_j7a_failed_notification_retry_and_unknown_suppression(self):
        from unittest.mock import patch
        from django.core import mail
        from core.models import NotificationLog
        from core.notifications import send_email_notification

        event_key = 'test:retry:event:1'
        mail.outbox.clear()

        with patch('core.notifications.send_mail', side_effect=TimeoutError('SMTP timeout')):
            with self.assertLogs('core', level='ERROR'):
                failed_log = send_email_notification(
                    self.user, 'تست شکست', 'متن تست', event_key=event_key
                )
        self.assertEqual(failed_log.status, 'FAILED')
        self.assertFalse(failed_log.is_sent)

        # بدون allow_retry، تکرار عادی ارسال نمی‌کند
        dup_log = send_email_notification(self.user, 'تست شکست', 'متن تست', event_key=event_key)
        self.assertEqual(dup_log.pk, failed_log.pk)
        self.assertEqual(len(mail.outbox), 0)

        # با allow_retry=True، تلاش مجدد اتمیک انجام و SENT می‌شود
        retried_log = send_email_notification(
            self.user, 'تست شکست', 'متن تست', event_key=event_key, allow_retry=True
        )
        self.assertEqual(retried_log.pk, failed_log.pk)
        self.assertEqual(retried_log.status, 'SENT')
        self.assertTrue(retried_log.is_sent)
        self.assertEqual(len(mail.outbox), 1)

        # وضعیت UNKNOWN نباید حتی با allow_retry دوباره ارسال شود
        unk_key = 'test:unknown:event:1'
        NotificationLog.objects.create(
            recipient=self.user,
            channel='EMAIL',
            status='UNKNOWN',
            event_key=unk_key,
            subject='نامعلوم',
            message='نامعلوم',
            is_sent=False,
        )
        unk_log = send_email_notification(
            self.user, 'نامعلوم', 'نامعلوم', event_key=unk_key, allow_retry=True
        )
        self.assertEqual(unk_log.status, 'UNKNOWN')
        self.assertEqual(len(mail.outbox), 1)

    # --- ج۱۰, #30: Two admins via createsuperuser / create_superuser & privilege escalation guard ---
    def test_j10_two_superusers_created_cleanly_and_public_register_cannot_escalate(self):
        from io import StringIO
        from django.core.management import call_command

        self.assertIn('phone_number', CustomUser.REQUIRED_FIELDS)
        with self.assertRaises(ValueError):
            CustomUser.objects.create_superuser(
                username='no_phone_admin',
                email='npa@example.com',
                password='StrongPassword!123',
            )

        adm1 = CustomUser.objects.create_superuser(
            username='v2_admin1',
            email='v2_admin1@example.com',
            password='StrongPassword!123',
            phone_number='۰۹۱۲۹۲۰۰۱۰۱',
        )
        self.assertEqual(adm1.phone_number, '09129200101')
        self.assertEqual(adm1.role, 'MANAGER')

        call_command(
            'createsuperuser',
            interactive=False,
            username='v2_admin2',
            email='v2_admin2@example.com',
            phone_number='09129200102',
            stdout=StringIO(),
        )
        adm2 = CustomUser.objects.get(username='v2_admin2')
        adm2.set_password('StrongPassword!123')
        adm2.save()
        self.assertEqual(adm2.role, 'MANAGER')
        self.assertTrue(adm2.is_superuser)

        # تلاش ثبت‌نام عمومی با پارامتر role=MANAGER نباید نقش را ارتقا دهد
        resp = self.client.post(
            reverse('accounts:register'),
            data={
                'username': 'public_esc_try',
                'first_name': 'تست',
                'last_name': 'کاربر',
                'email': 'esc@example.com',
                'phone_number': '09129200199',
                'password1': 'StrongPassword!123',
                'password2': 'StrongPassword!123',
                'role': 'MANAGER',
                'is_superuser': '1',
            },
        )
        self.assertEqual(resp.status_code, 302)
        pub_user = CustomUser.objects.get(username='public_esc_try')
        self.assertEqual(pub_user.role, 'CUSTOMER')
        self.assertFalse(pub_user.is_superuser)
        self.assertFalse(pub_user.is_staff)

    # --- ج۱۳, #27: Redact sensitive verification routes in django.server and django.request logs ---
    def test_j13_django_server_and_request_logs_redact_verification_token_marker(self):
        import io
        import logging
        from django.conf import settings as django_settings
        from core.utils import SensitivePathRedactionFilter

        marker = 'SYNTHETIC_MARKER_VERIFY_998877'
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        handler.addFilter(SensitivePathRedactionFilter())

        server_logger = logging.getLogger('django.server')
        server_logger.addHandler(handler)
        try:
            server_logger.info('"%s" %s %s', f'GET /accounts/verify-email/{marker}/ HTTP/1.1', '302', '0')
            server_logger.warning('Not Found: /accounts/verify-email/%s/', marker)
        finally:
            server_logger.removeHandler(handler)

        logged_text = stream.getvalue()
        self.assertNotIn(marker, logged_text)
        self.assertIn('/accounts/verify-email/<redacted>/', logged_text)
        # اطمینان از ثبت واقعی فیلتر در پیکربندی LOGGING پروژه
        self.assertIn('redact_sensitive', django_settings.LOGGING.get('filters', {}))
        self.assertIn('django.server', django_settings.LOGGING.get('loggers', {}))


class Phase4CustomerFlowAndValidationTests(TestCase):
    def setUp(self):
        self.customer = CustomUser.objects.create_user(
            username='p4_v2_cust',
            email='p4_v2_cust@example.com',
            password='StrongPassword!123',
            phone_number='09129400001',
            role='CUSTOMER',
        )
        self.brand = CarBrand.objects.create(name='تویوتا', country='ژاپن')
        self.car = Car.objects.create(
            brand=self.brand,
            model_name='RAV4 V2',
            year=2023,
            daily_price=Decimal('1000000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='تهران، شهرک غرب',
        )

    # --- ج۸, #15: Availability API strict validation ---
    def test_j8_availability_api_handles_unicode_superscript_overflow_and_invalid_dates(self):
        url = reverse('rentals:check_availability')
        for bad_id in ('', 'abc', '0', '-5', '²', '۱۲۳', '9999999999999999999999'):
            resp = self.client.get(url, {'car_id': bad_id})
            self.assertEqual(resp.status_code, 400, f'Expected 400 for car_id={bad_id!r}, got {resp.status_code}')

        not_found = self.client.get(url, {'car_id': '9999999'})
        self.assertEqual(not_found.status_code, 404)

        bad_date = self.client.get(url, {
            'car_id': str(self.car.pk),
            'start_date': '۲۰۲۶-۱۲-۲۰',
            'end_date': '2026-12-22',
        })
        self.assertEqual(bad_date.status_code, 400)

    # --- ج۹, #11, #57: Date boundaries (0, 1, 30, 31, 180, 181) & UI min/max ---
    def test_j9_date_boundaries_0_1_30_31_180_181_and_detail_ui_bounds(self):
        from core.jalali import format_jalali_date
        from fleet.forms import CarSearchFilterForm
        from rentals.models import MAX_ADVANCE_DAYS, MAX_RENTAL_DAYS

        today = timezone.localdate()
        cases = [
            (today + timedelta(days=1), today + timedelta(days=1), False),  # 0 days (same day)
            (today + timedelta(days=1), today + timedelta(days=2), True),   # 1 day
            (today + timedelta(days=1), today + timedelta(days=1 + MAX_RENTAL_DAYS), True),  # 30 days
            (today + timedelta(days=1), today + timedelta(days=2 + MAX_RENTAL_DAYS), False), # 31 days
            (today + timedelta(days=MAX_ADVANCE_DAYS), today + timedelta(days=MAX_ADVANCE_DAYS + 1), True),   # 180
            (today + timedelta(days=MAX_ADVANCE_DAYS + 1), today + timedelta(days=MAX_ADVANCE_DAYS + 2), False), # 181
        ]
        for start, end, expected_ok in cases:
            sf = CarSearchFilterForm(data={'start_date': start.isoformat(), 'end_date': end.isoformat()})
            rf = RentalRequestForm(
                data={'start_date': start.isoformat(), 'end_date': end.isoformat()},
                car=self.car,
                user=self.customer,
            )
            api = self.client.get(
                reverse('rentals:check_availability'),
                data={'car_id': self.car.pk, 'start_date': start.isoformat(), 'end_date': end.isoformat()},
            ).json()
            self.assertEqual(sf.is_valid(), expected_ok, (start, end, sf.errors))
            self.assertEqual(rf.is_valid(), expected_ok, (start, end, rf.errors))
            self.assertEqual(api['available'], expected_ok, (start, end, api))

        self.client.force_login(self.customer)
        detail_html = self.client.get(reverse('fleet:car_detail', args=[self.car.pk])).content.decode('utf-8')
        self.assertIn('addDaysIso(startIso, 1)', detail_html)
        self.assertIn('addDaysIso(startIso, 30)', detail_html)
        self.assertNotIn('endInput.min = startInput.value;', detail_html)
        self.assertIn('مهلت لغو:', detail_html)

    # --- ج۱۱: Price change requires explicit confirmation before creation or quota consumption ---
    def test_j11_price_change_before_submit_requires_confirmation_without_consuming_quota(self):
        import re as std_re
        from core.jalali import format_jalali_date
        from core.models import NotificationLog

        today = timezone.localdate()
        start = today + timedelta(days=5)
        end = today + timedelta(days=7)

        self.client.force_login(self.customer)
        initial_html = self.client.get(reverse('fleet:car_detail', args=[self.car.pk])).content.decode('utf-8')
        qt1_match = std_re.search(r'name="quote_token"\s+value="([^"]+)"', initial_html)
        self.assertIsNotNone(qt1_match)
        qt1 = qt1_match.group(1)

        # نرخ تغییر کرده از ۱,۰۰۰,۰۰۰ (زمان بارگذاری) به ۹,۵۰۰,۰۰۰
        self.car.daily_price = Decimal('9500000')
        self.car.save(update_fields=['daily_price'])

        resp1 = self.client.post(
            reverse('rentals:create_request', args=[self.car.pk]),
            data={
                'start_date': start.isoformat(),
                'end_date': end.isoformat(),
                'expected_daily_rate': '1000000',
                'quote_token': qt1,
            },
            follow=True,
        )
        self.assertEqual(resp1.status_code, 200)
        self.assertEqual(RentalContract.objects.count(), 0)
        self.assertEqual(RentalContract.objects.pending_count_for_customer(self.customer), 0)
        self.assertEqual(NotificationLog.objects.count(), 0)

        html1 = resp1.content.decode('utf-8')
        self.assertIn('تغییر نرخ پیش از ثبت نهایی', html1)
        self.assertIn('۹٬۵۰۰٬۰۰۰', html1)
        self.assertIn('۱۹٬۰۰۰٬۰۰۰', html1)
        self.assertIn(format_jalali_date(start), html1)
        self.assertIn(format_jalali_date(end), html1)

        qt2_match = std_re.search(r'name="quote_token"\s+value="([^"]+)"', html1)
        self.assertIsNotNone(qt2_match)
        qt2 = qt2_match.group(1)

        # ارسال بدون تیک تأیید همچنان نباید قرارداد بسازد
        resp2 = self.client.post(
            reverse('rentals:create_request', args=[self.car.pk]),
            data={
                'start_date': start.isoformat(),
                'end_date': end.isoformat(),
                'expected_daily_rate': '9500000',
                'quote_token': qt2,
                'price_change_pending': '1',
                'previous_expected_rate': '1000000',
            },
            follow=True,
        )
        self.assertEqual(resp2.status_code, 200)
        self.assertEqual(RentalContract.objects.count(), 0)

        # تأیید صریح نرخ جدید -> ایجاد قرارداد با نرخ معتبر سرور
        resp3 = self.client.post(
            reverse('rentals:create_request', args=[self.car.pk]),
            data={
                'start_date': start.isoformat(),
                'end_date': end.isoformat(),
                'expected_daily_rate': '9500000',
                'quote_token': qt2,
                'price_change_pending': '1',
                'previous_expected_rate': '1000000',
                'confirm_price_change': 'on',
            },
        )
        self.assertEqual(resp3.status_code, 302)
        self.assertEqual(resp3.url, reverse('rentals:my_rentals'))
        self.assertEqual(RentalContract.objects.count(), 1)
        created = RentalContract.objects.first()
        self.assertEqual(created.daily_rate_snapshot, Decimal('9500000'))
        self.assertEqual(created.total_price, Decimal('19000000'))

    # --- #67: PRG preserves errors on redirect & duplicate submission_token prevents double creation ---
    def test_67_prg_preserves_dates_and_submission_token_prevents_duplicate_submit(self):
        import re as std_re

        today = timezone.localdate()
        self.client.force_login(self.customer)

        # ۱. ارسال نامعتبر باید ریدایرکت PRG بدهد و پس از GET تاریخ‌های واردشده و پیام خطا حفظ شوند
        bad_start = (today + timedelta(days=5)).isoformat()
        bad_end = (today + timedelta(days=4)).isoformat()
        bad_post = self.client.post(
            reverse('rentals:create_request', args=[self.car.pk]),
            data={'start_date': bad_start, 'end_date': bad_end},
        )
        self.assertEqual(bad_post.status_code, 302)
        self.assertTrue(bad_post.url.startswith(f"{reverse('fleet:car_detail', args=[self.car.pk])}?qflow="))

        from core.jalali import format_jalali_date
        get_after_err = self.client.get(bad_post.url)
        err_html = get_after_err.content.decode('utf-8')
        self.assertIn(format_jalali_date(bad_start), err_html)
        self.assertIn(format_jalali_date(bad_end), err_html)
        self.assertIn('تاریخ پایان اجاره باید حداقل یک روز بعد از تاریخ شروع باشد', err_html)

        # ۲. دریافت submission_token و quote_token و ارسال تکراری با همان توکن نباید قرارداد دوم بسازد
        m = std_re.search(r'name="submission_token"\s+value="([^"]+)"', err_html)
        self.assertIsNotNone(m)
        sub_tok = m.group(1)
        qm = std_re.search(r'name="quote_token"\s+value="([^"]+)"', err_html)
        self.assertIsNotNone(qm)
        quote_tok = qm.group(1)

        ok_start = (today + timedelta(days=6)).isoformat()
        ok_end = (today + timedelta(days=8)).isoformat()
        first_post = self.client.post(
            reverse('rentals:create_request', args=[self.car.pk]),
            data={
                'start_date': ok_start,
                'end_date': ok_end,
                'expected_daily_rate': '1000000',
                'submission_token': sub_tok,
                'quote_token': quote_tok,
            },
        )
        self.assertEqual(first_post.status_code, 302)
        self.assertEqual(first_post.url, reverse('rentals:my_rentals'))
        self.assertEqual(RentalContract.objects.count(), 1)

        # ارسال مجدد همان توکن (حتی برای بازه غیرمتداخل دیگر) نباید قرارداد دوم بسازد
        second_post = self.client.post(
            reverse('rentals:create_request', args=[self.car.pk]),
            data={
                'start_date': (today + timedelta(days=15)).isoformat(),
                'end_date': (today + timedelta(days=17)).isoformat(),
                'expected_daily_rate': '1000000',
                'submission_token': sub_tok,
                'quote_token': quote_tok,
            },
        )
        self.assertEqual(second_post.status_code, 302)
        self.assertEqual(RentalContract.objects.count(), 1)
