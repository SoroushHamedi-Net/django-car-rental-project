from datetime import timedelta
import threading
from django.contrib.admin.sites import AdminSite
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection
from django.test import RequestFactory, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from accounts.models import CustomUser
from fleet.models import Car, CarBrand
from .admin import RentalContractAdmin
from .models import MAX_PENDING_PER_USER, RentalContract
from .services import (
    cancel_rental_request,
    create_rental_request,
    review_rental_contract,
)


class PostgreSQLConcurrencyTests(TransactionTestCase):
    """
    آزمون‌های واقعی هم‌زمانی با اتصال‌های مستقل PostgreSQL و Barrier
    برای اثبات نبود race condition در سقف ۳ درخواست، هم‌پوشانی بازه و تصمیم‌های هم‌زمان.
    """

    def setUp(self):
        self.assertEqual(connection.vendor, 'postgresql', 'Concurrency tests must run on PostgreSQL.')
        self.brand = CarBrand.objects.create(name='تویوتا', country='ژاپن')
        self.manager1 = CustomUser.objects.create_user(
            username='conc_mgr1',
            password='Password123!',
            phone_number='09129000001',
            email='conc_mgr1@example.com',
            role='MANAGER',
        )
        self.manager2 = CustomUser.objects.create_user(
            username='conc_mgr2',
            password='Password123!',
            phone_number='09129000002',
            email='conc_mgr2@example.com',
            role='MANAGER',
        )
        self.customer1 = CustomUser.objects.create_user(
            username='conc_cust1',
            password='Password123!',
            phone_number='09129000011',
            email='conc_cust1@example.com',
            role='CUSTOMER',
        )
        self.customer2 = CustomUser.objects.create_user(
            username='conc_cust2',
            password='Password123!',
            phone_number='09129000012',
            email='conc_cust2@example.com',
            role='CUSTOMER',
        )
        self.cars = [
            Car.objects.create(
                brand=self.brand,
                model_name=f'ConcModel-{i}',
                year=2022,
                daily_price=2000000,
                capacity=5,
                status='AVAILABLE',
                pickup_address=f'آدرس تست هم‌زمانی {i}',
            )
            for i in range(4)
        ]

    def _run_two_threads(self, fn1, fn2):
        barrier = threading.Barrier(2, timeout=10)
        results = [None, None]
        errors = [None, None]

        def wrap(idx, fn):
            close_old_connections()
            try:
                barrier.wait()
                results[idx] = fn()
            except Exception as exc:
                errors[idx] = exc
            finally:
                connection.close()

        t1 = threading.Thread(target=wrap, args=(0, fn1))
        t2 = threading.Thread(target=wrap, args=(1, fn2))
        t1.start()
        t2.start()
        t1.join(timeout=20)
        t2.join(timeout=20)
        return results, errors

    def test_concurrent_same_car_same_dates_only_one_succeeds(self):
        today = timezone.localdate()
        start = today + timedelta(days=5)
        end = today + timedelta(days=8)
        car_id = self.cars[0].pk

        def req(customer):
            return create_rental_request(
                car_id=car_id,
                customer=customer,
                start_date=start,
                end_date=end,
            )

        results, errors = self._run_two_threads(
            lambda: req(self.customer1),
            lambda: req(self.customer2),
        )
        ok_count = sum(1 for r in results if r is not None)
        err_count = sum(1 for e in errors if isinstance(e, ValidationError))
        self.assertEqual(ok_count, 1, f'Expected exactly 1 success, got results={results}, errors={errors}')
        self.assertEqual(err_count, 1, f'Expected exactly 1 ValidationError, got errors={errors}')
        self.assertEqual(RentalContract.objects.filter(car_id=car_id, status='PENDING').count(), 1)

    def test_concurrent_pending_quota_cap_of_three_not_exceeded(self):
        today = timezone.localdate()
        for i in range(MAX_PENDING_PER_USER - 1):
            RentalContract.objects.create(
                customer=self.customer1,
                car=self.cars[i],
                start_date=today + timedelta(days=10 + i),
                end_date=today + timedelta(days=12 + i),
                status='PENDING',
            )
        self.assertEqual(RentalContract.objects.pending_count_for_customer(self.customer1), 2)

        def create_on(car_idx):
            return create_rental_request(
                car_id=self.cars[car_idx].pk,
                customer=self.customer1,
                start_date=today + timedelta(days=20 + car_idx),
                end_date=today + timedelta(days=22 + car_idx),
            )

        results, errors = self._run_two_threads(
            lambda: create_on(2),
            lambda: create_on(3),
        )
        ok_count = sum(1 for r in results if r is not None)
        err_count = sum(1 for e in errors if isinstance(e, ValidationError))
        self.assertEqual(ok_count, 1, f'Expected exactly 1 success, got results={results}, errors={errors}')
        self.assertEqual(err_count, 1, f'Expected exactly 1 ValidationError, got errors={errors}')
        self.assertEqual(
            RentalContract.objects.pending_count_for_customer(self.customer1),
            MAX_PENDING_PER_USER,
        )

    def test_concurrent_cancel_vs_approve_single_valid_outcome(self):
        today = timezone.localdate()
        contract = RentalContract.objects.create(
            customer=self.customer1,
            car=self.cars[0],
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=8),
            status='PENDING',
        )

        results, errors = self._run_two_threads(
            lambda: cancel_rental_request(contract_id=contract.pk, actor=self.customer1),
            lambda: review_rental_contract(
                contract_id=contract.pk,
                manager=self.manager1,
                decision='APPROVED',
                manager_note='تأیید هم‌زمان',
            ),
        )
        contract.refresh_from_db()
        self.assertIn(contract.status, ('CANCELLED', 'APPROVED'))
        # ترتیب‌های مجاز در PostgreSQL:
        # 1) لغو اول -> PENDING->CANCELLED، سپس بررسی مدیر ValidationError می‌گیرد (reviewed_by=None).
        # 2) تأیید اول -> PENDING->APPROVED، سپس لغو آینده مجاز است -> APPROVED->CANCELLED (reviewed_by=manager1).
        if contract.status == 'APPROVED':
            self.assertIsNotNone(results[1])
            self.assertIsNone(errors[1])
            self.assertEqual(contract.reviewed_by_id, self.manager1.pk)
        else:
            self.assertIsNotNone(results[0])
            if errors[1] is not None:
                self.assertIsInstance(errors[1], ValidationError)
                self.assertIsNone(contract.reviewed_by_id)
            else:
                self.assertIsNotNone(results[1])
                self.assertEqual(contract.reviewed_by_id, self.manager1.pk)

    def test_concurrent_two_managers_review_single_valid_outcome(self):
        today = timezone.localdate()
        contract = RentalContract.objects.create(
            customer=self.customer1,
            car=self.cars[0],
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=8),
            status='PENDING',
        )

        results, errors = self._run_two_threads(
            lambda: review_rental_contract(
                contract_id=contract.pk,
                manager=self.manager1,
                decision='APPROVED',
                manager_note='تأیید مدیر ۱',
            ),
            lambda: review_rental_contract(
                contract_id=contract.pk,
                manager=self.manager2,
                decision='REJECTED',
                manager_note='رد مدیر ۲',
            ),
        )
        ok_count = sum(1 for r in results if r is not None)
        err_count = sum(1 for e in errors if isinstance(e, ValidationError))
        self.assertEqual(ok_count, 1, f'Expected 1 winner, got results={results}, errors={errors}')
        self.assertEqual(err_count, 1, f'Expected 1 rejected loser, got errors={errors}')

        contract.refresh_from_db()
        self.assertIn(contract.status, ('APPROVED', 'REJECTED'))
        self.assertIn(contract.reviewed_by_id, (self.manager1.pk, self.manager2.pk))

    def test_concurrent_full_car_form_maintenance_vs_contract_approval(self):
        from fleet.forms import CarForm

        today = timezone.localdate()
        car = self.cars[0]
        pending = RentalContract.objects.create(
            customer=self.customer1,
            car=car,
            start_date=today + timedelta(days=3),
            end_date=today + timedelta(days=6),
            status='PENDING',
        )

        # فرم کامل پیش از تأیید ساخته و حتی ممکن است هم‌زمان با تأیید ذخیره شود
        def save_maintenance():
            form = CarForm(
                data={
                    'brand': self.brand.pk,
                    'model_name': car.model_name,
                    'year': car.year,
                    'daily_price': int(car.daily_price),
                    'capacity': car.capacity,
                    'status': 'MAINTENANCE',
                    'pickup_address': car.pickup_address,
                },
                instance=Car.objects.get(pk=car.pk),
            )
            if not form.is_valid():
                raise ValidationError(form.errors)
            return form.save()

        def approve_future():
            return review_rental_contract(
                contract_id=pending.pk,
                manager=self.manager1,
                decision='APPROVED',
                manager_note='تأیید هم‌زمان',
            )

        results, errors = self._run_two_threads(save_maintenance, approve_future)
        car.refresh_from_db()
        pending.refresh_from_db()
        # هرگز نباید خودرو هم‌زمان MAINTENANCE و قرارداد APPROVED با هم برقرار شوند
        self.assertFalse(
            car.status == 'MAINTENANCE' and pending.status == 'APPROVED',
            f'Broken invariant: car.status={car.status}, contract.status={pending.status}, results={results}, errors={errors}',
        )

    def test_concurrent_admin_stale_note_save_vs_manager_approval(self):
        today = timezone.localdate()
        contract = RentalContract.objects.create(
            customer=self.customer1,
            car=self.cars[0],
            start_date=today + timedelta(days=4),
            end_date=today + timedelta(days=7),
            status='PENDING',
        )
        stale_obj = RentalContract.objects.get(pk=contract.pk)

        def save_note():
            stale_obj.manager_note = 'یادداشت هم‌زمان ادمین'
            ma = RentalContractAdmin(RentalContract, AdminSite())
            rf = RequestFactory().post(f'/admin/rentals/rentalcontract/{contract.pk}/change/')
            rf.user = self.manager2
            ma.save_model(rf, stale_obj, form=None, change=True)
            return True

        def approve_contract():
            return review_rental_contract(
                contract_id=contract.pk,
                manager=self.manager1,
                decision='APPROVED',
                manager_note='تأیید رسمی',
            )

        self._run_two_threads(save_note, approve_contract)
        contract.refresh_from_db()
        self.assertEqual(contract.status, 'APPROVED')
        self.assertEqual(contract.reviewed_by_id, self.manager1.pk)


class Phase3PostgreSQLConcurrencyTests(TransactionTestCase):
    """
    آزمون‌های واقعی هم‌زمانی Phase 3 روی PostgreSQL:
    - شمارش اتمیک تلاش‌های ناموفق OTP (ج۷)
    - رزرو اتمیک مالکیت اعلان پیش از فراخوانی send_mail (ج۷الف)
    """

    def setUp(self):
        self.assertEqual(connection.vendor, 'postgresql')
        self.user = CustomUser.objects.create_user(
            username='p3_conc_user',
            password='Password123!',
            phone_number='09129300001',
            email='p3_conc@example.com',
            role='CUSTOMER',
        )

    def _run_two_threads(self, fn1, fn2):
        barrier = threading.Barrier(2, timeout=10)
        results = [None, None]
        errors = [None, None]

        def wrap(idx, fn):
            close_old_connections()
            try:
                barrier.wait()
                results[idx] = fn()
            except Exception as exc:
                errors[idx] = exc
            finally:
                connection.close()

        t1 = threading.Thread(target=wrap, args=(0, fn1))
        t2 = threading.Thread(target=wrap, args=(1, fn2))
        t1.start()
        t2.start()
        t1.join(timeout=20)
        t2.join(timeout=20)
        return results, errors

    def test_j7_concurrent_otp_failed_attempts_atomic_accounting(self):
        from accounts.models import VerificationToken, hash_verification_token

        tok = VerificationToken.objects.create(
            user=self.user,
            token=hash_verification_token('SMS', '123456'),
            token_type='SMS',
            target_value=self.user.phone_number,
        )
        inst1 = VerificationToken.objects.get(pk=tok.pk)
        inst2 = VerificationToken.objects.get(pk=tok.pk)

        results, errors = self._run_two_threads(
            inst1.register_failed_attempt,
            inst2.register_failed_attempt,
        )
        self.assertEqual(errors, [None, None], f'Unexpected errors: {errors}')
        tok.refresh_from_db()
        self.assertEqual(tok.failed_attempts, 2)
        self.assertFalse(tok.is_used)

    def test_j7a_concurrent_email_notifications_call_send_mail_once_with_single_log(self):
        from unittest.mock import patch
        from core.models import NotificationLog
        from core.notifications import send_email_notification

        send_calls = 0
        calls_lock = threading.Lock()
        event_key = 'conc:notif:key:1'

        def fake_send_mail(*args, **kwargs):
            nonlocal send_calls
            with calls_lock:
                send_calls += 1
            return 1

        with patch('core.notifications.send_mail', side_effect=fake_send_mail):
            results, errors = self._run_two_threads(
                lambda: send_email_notification(self.user, 'موضوع', 'متن', event_key=event_key),
                lambda: send_email_notification(self.user, 'موضوع', 'متن', event_key=event_key),
            )

        self.assertEqual(errors, [None, None], f'Unexpected errors: {errors}')
        self.assertEqual(send_calls, 1, f'Expected send_mail once, got {send_calls}')
        logs = NotificationLog.objects.filter(event_key=event_key)
        self.assertEqual(logs.count(), 1)
        self.assertEqual(logs.first().status, 'SENT')
        self.assertTrue(logs.first().is_sent)
