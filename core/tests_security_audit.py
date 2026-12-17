from datetime import timedelta
from decimal import Decimal
from io import StringIO
import json
import re
from unittest.mock import patch

from django.contrib.admin.sites import AdminSite
from django.contrib.auth.models import Group, Permission
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.sessions.middleware import SessionMiddleware
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.admin import VerificationTokenAdmin
from accounts.forms import ProfileUpdateForm
from accounts.models import CustomUser, VerificationToken, hash_verification_token
from accounts.permissions import MANAGERS_GROUP_NAME
from core.middleware import RequestLoggingMiddleware
from core.models import NotificationLog
from core.notifications import (
    issue_email_verification,
    issue_sms_otp,
    notify_rental_approved,
    send_email_notification,
    send_sms_notification,
)
from core.templatetags.format_extras import split_features, format_toman
from core.utils import get_client_ip
from fleet.forms import CarForm, CarSearchFilterForm, CarStatusUpdateForm
from fleet.models import Car, CarBrand
from rentals.admin import RentalContractAdmin
from rentals.forms import ManagerDecisionForm, RentalRequestForm
from rentals.models import MAX_ADVANCE_DAYS, MAX_RENTAL_DAYS, RentalContract
from rentals.services import create_rental_request, review_rental_contract


class AuditRemediationRegressionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.manager1 = CustomUser.objects.create_user(
            username='audit_mgr1',
            email='mgr1@example.com',
            password='StrongPassword!123',
            phone_number='09128100001',
            role='MANAGER',
        )
        self.manager2 = CustomUser.objects.create_user(
            username='audit_mgr2',
            email='mgr2@example.com',
            password='StrongPassword!123',
            phone_number='09128100002',
            role='MANAGER',
        )
        self.customer1 = CustomUser.objects.create_user(
            username='audit_cust1',
            email='cust1@example.com',
            password='StrongPassword!123',
            phone_number='09128100011',
            role='CUSTOMER',
        )
        self.customer2 = CustomUser.objects.create_user(
            username='audit_cust2',
            email='cust2@example.com',
            password='StrongPassword!123',
            phone_number='09128100012',
            role='CUSTOMER',
        )
        self.brand = CarBrand.objects.create(name='تویوتا', country='ژاپن')
        self.car = Car.objects.create(
            brand=self.brand,
            model_name='Camry',
            year=2022,
            daily_price=Decimal('3000000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='تهران، میدان ونک',
        )
        self.car_dup = Car.objects.create(
            brand=self.brand,
            model_name='Camry',
            year=2022,
            daily_price=Decimal('3000000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='تهران، سعادت‌آباد',
        )

    # --- #1: Manager cannot self-approve or self-reject ---
    def test_01_manager_cannot_review_own_request_other_manager_can(self):
        today = timezone.localdate()
        own = RentalContract.objects.create(
            customer=self.manager1,
            car=self.car,
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=4),
            status='PENDING',
        )
        self.client.force_login(self.manager1)
        resp = self.client.post(
            reverse('rentals:manager_contract_review', args=[own.pk]),
            data={'status': 'APPROVED', 'manager_note': 'تلاش خودتأییدی'},
        )
        self.assertEqual(resp.status_code, 403)
        own.refresh_from_db()
        self.assertEqual(own.status, 'PENDING')

        self.client.force_login(self.manager2)
        resp2 = self.client.post(
            reverse('rentals:manager_contract_review', args=[own.pk]),
            data={'status': 'APPROVED', 'manager_note': 'تأیید مدیر مستقل'},
        )
        self.assertEqual(resp2.status_code, 302)
        own.refresh_from_db()
        self.assertEqual(own.status, 'APPROVED')
        self.assertEqual(own.reviewed_by, self.manager2)

    # --- #2: Cannot free car with active/overdue APPROVED rental ---
    def test_02_cannot_mark_car_available_while_active_rental_exists(self):
        today = timezone.localdate()
        self.car.status = 'RENTED'
        self.car.save(update_fields=['status'])
        RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today,
            end_date=today + timedelta(days=3),
            status='APPROVED',
        )
        quick_form = CarStatusUpdateForm(data={'status': 'AVAILABLE'}, instance=self.car)
        self.assertFalse(quick_form.is_valid())
        self.assertIn('status', quick_form.errors)

        full_form = CarForm(
            data={
                'brand': self.brand.pk,
                'model_name': self.car.model_name,
                'year': self.car.year,
                'daily_price': 3000000,
                'capacity': 5,
                'status': 'AVAILABLE',
                'pickup_address': 'تهران، میدان ونک',
            },
            instance=self.car,
        )
        self.assertFalse(full_form.is_valid())
        self.assertIn('status', full_form.errors)

    # --- #3: Manual RENTED blocks today and future; contract-backed RENTED allows after end_date ---
    def test_03_manual_rented_policy_consistent_across_search_api_and_booking(self):
        today = timezone.localdate()
        self.car.status = 'RENTED'
        self.car.save(update_fields=['status'])
        future_start = today + timedelta(days=10)
        future_end = today + timedelta(days=12)

        # بدون قرارداد فعال => اجاره دستی بدون تاریخ پایان مشخص
        self.assertTrue(self.car.is_manual_rented)
        self.assertNotIn(self.car, Car.objects.available_for_dates(future_start, future_end))
        api_resp = self.client.get(
            reverse('rentals:check_availability'),
            data={'car_id': self.car.pk, 'start_date': future_start.isoformat(), 'end_date': future_end.isoformat()},
        )
        self.assertFalse(api_resp.json()['available'])
        form = RentalRequestForm(
            data={'start_date': future_start.isoformat(), 'end_date': future_end.isoformat()},
            car=self.car,
            user=self.customer1,
        )
        self.assertFalse(form.is_valid())

        # با قرارداد فعال متناظر => رزرو بعد از پایان معلوم مجاز است
        RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today,
            end_date=today + timedelta(days=3),
            status='APPROVED',
        )
        self.assertFalse(self.car.is_manual_rented)
        after_start = today + timedelta(days=3)
        after_end = today + timedelta(days=5)
        self.assertIn(self.car, Car.objects.available_for_dates(after_start, after_end))
        api_after = self.client.get(
            reverse('rentals:check_availability'),
            data={'car_id': self.car.pk, 'start_date': after_start.isoformat(), 'end_date': after_end.isoformat()},
        )
        self.assertTrue(api_after.json()['available'])

    # --- #4: Cannot complete rental before start_date ---
    def test_04_cannot_complete_before_start_date_and_no_notification_sent(self):
        today = timezone.localdate()
        future_contract = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today + timedelta(days=8),
            end_date=today + timedelta(days=10),
            status='APPROVED',
        )
        self.client.force_login(self.manager1)
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.client.post(
                reverse('rentals:complete_rental', args=[future_contract.pk]),
                data={'car_status': 'AVAILABLE'},
            )
        self.assertEqual(resp.status_code, 302)
        future_contract.refresh_from_db()
        self.assertEqual(future_contract.status, 'APPROVED')
        self.assertEqual(NotificationLog.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    # --- #6: Seed data idempotent on same day AND next day without overlaps ---
    @override_settings(DEBUG=True)
    def test_06_seed_data_no_overlaps_or_duplicates_on_next_day(self):
        call_command('seed_data', stdout=StringIO())
        initial_contracts = RentalContract.objects.count()
        initial_cars = Car.objects.count()
        tomorrow = timezone.localdate() + timedelta(days=1)
        with patch('core.management.commands.seed_data.timezone.localdate', return_value=tomorrow):
            call_command('seed_data', stdout=StringIO())
        self.assertEqual(Car.objects.count(), initial_cars)
        self.assertEqual(RentalContract.objects.count(), initial_contracts)
        active = list(RentalContract.objects.filter(status__in=['PENDING', 'APPROVED']))
        for i in range(len(active)):
            for j in range(i + 1, len(active)):
                a, b = active[i], active[j]
                if a.car_id == b.car_id:
                    self.assertFalse(a.start_date < b.end_date and a.end_date > b.start_date)

    # --- #7: Expired PENDING frees quota and cannot be approved ---
    def test_07_expired_pending_does_not_block_quota_or_new_booking(self):
        today = timezone.localdate()
        # دو درخواست گذشته + یک درخواست معتبر آینده (مشابه customer1 در بکاپ فاز ۴)
        c_old1 = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today - timedelta(days=10),
            end_date=today - timedelta(days=7),
            status='PENDING',
        )
        RentalContract.objects.create(
            customer=self.customer1,
            car=self.car_dup,
            start_date=today - timedelta(days=5),
            end_date=today - timedelta(days=2),
            status='PENDING',
        )
        car3 = Car.objects.create(
            brand=self.brand, model_name='Corolla', year=2021, daily_price=2000000, capacity=5, status='AVAILABLE'
        )
        RentalContract.objects.create(
            customer=self.customer1,
            car=car3,
            start_date=today + timedelta(days=3),
            end_date=today + timedelta(days=6),
            status='PENDING',
        )
        self.assertEqual(RentalContract.objects.pending_count_for_customer(self.customer1), 1)
        form = RentalRequestForm(
            data={'start_date': (today + timedelta(days=1)).isoformat(), 'end_date': (today + timedelta(days=3)).isoformat()},
            car=self.car,
            user=self.customer1,
        )
        self.assertTrue(form.is_valid(), form.errors)

        # درخواست گذشته نباید قابل تأیید باشد
        self.client.force_login(self.manager1)
        resp = self.client.post(
            reverse('rentals:manager_contract_review', args=[c_old1.pk]),
            data={'status': 'APPROVED', 'manager_note': 'تلاش تأیید گذشته'},
        )
        self.assertEqual(resp.status_code, 200)
        c_old1.refresh_from_db()
        self.assertEqual(c_old1.status, 'PENDING')

    # --- #8: Effective car status changes over time without manual save ---
    def test_08_effective_car_status_without_manual_save_and_no_auto_return(self):
        today = timezone.localdate()
        RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=5),
            status='APPROVED',
        )
        self.assertEqual(self.car.get_effective_status(today=today + timedelta(days=1)), 'AVAILABLE')
        self.assertEqual(self.car.get_effective_status(today=today + timedelta(days=2)), 'RENTED')
        # روز پایان برنامه‌ریزی‌شده تا ثبت بازگشت واقعی همچنان RENTED است
        self.assertEqual(self.car.get_effective_status(today=today + timedelta(days=5)), 'RENTED')

    # --- #9: Maintenance return with future APPROVED contract keeps reservation and warns ---
    def test_09_maintenance_return_preserves_future_approved_and_warns(self):
        today = timezone.localdate()
        active = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today,
            end_date=today + timedelta(days=2),
            status='APPROVED',
        )
        future = RentalContract.objects.create(
            customer=self.customer2,
            car=self.car,
            start_date=today + timedelta(days=4),
            end_date=today + timedelta(days=7),
            status='APPROVED',
        )
        self.client.force_login(self.manager1)
        resp = self.client.post(
            reverse('rentals:complete_rental', args=[active.pk]),
            data={'car_status': 'MAINTENANCE', 'manager_note': 'نقص فنی'},
            follow=True,
        )
        self.car.refresh_from_db()
        future.refresh_from_db()
        self.assertEqual(self.car.status, 'MAINTENANCE')
        self.assertEqual(future.status, 'APPROVED')
        self.assertIn('هشدار تعارض تعمیرگاه', resp.content.decode('utf-8'))
        self.assertIn(future.contract_code, resp.content.decode('utf-8'))

    # --- #10 & #11 & #15: Price range, date limits, API invalid car_id ---
    def test_10_inverted_price_range_returns_error_and_zero_results(self):
        resp_html = self.client.get(reverse('fleet:car_list'), data={'min_price': 5000000, 'max_price': 1000000})
        self.assertEqual(resp_html.status_code, 200)
        html = resp_html.content.decode('utf-8')
        self.assertIn('حداکثر قیمت نمی‌تواند کمتر از حداقل قیمت باشد', html)
        self.assertIn('۰ خودرو یافت شد', html)

        resp_ajax = self.client.get(
            reverse('fleet:car_list'),
            data={'min_price': 5000000, 'max_price': 1000000},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(resp_ajax.status_code, 400)
        payload = resp_ajax.json()
        self.assertFalse(payload['ok'])
        self.assertEqual(payload['total_results'], 0)

        # حداقل و حداکثر برابر باید تطابق دقیق برگرداند
        resp_eq = self.client.get(reverse('fleet:car_list'), data={'min_price': 3000000, 'max_price': 3000000})
        self.assertIn('۲ خودرو یافت شد', resp_eq.content.decode('utf-8'))

    def test_11_boundary_30_31_and_180_181_consistent_across_all_paths(self):
        today = timezone.localdate()
        cases = [
            (today + timedelta(days=1), today + timedelta(days=1 + MAX_RENTAL_DAYS), True),
            (today + timedelta(days=1), today + timedelta(days=2 + MAX_RENTAL_DAYS), False),
            (today + timedelta(days=MAX_ADVANCE_DAYS), today + timedelta(days=MAX_ADVANCE_DAYS + 2), True),
            (today + timedelta(days=MAX_ADVANCE_DAYS + 1), today + timedelta(days=MAX_ADVANCE_DAYS + 3), False),
        ]
        for start, end, expected_ok in cases:
            sf = CarSearchFilterForm(data={'start_date': start.isoformat(), 'end_date': end.isoformat()})
            rf = RentalRequestForm(data={'start_date': start.isoformat(), 'end_date': end.isoformat()}, car=self.car, user=self.customer1)
            api = self.client.get(
                reverse('rentals:check_availability'),
                data={'car_id': self.car.pk, 'start_date': start.isoformat(), 'end_date': end.isoformat()},
            ).json()
            self.assertEqual(sf.is_valid(), expected_ok, (start, end, sf.errors))
            self.assertEqual(rf.is_valid(), expected_ok, (start, end, rf.errors))
            self.assertEqual(api['available'], expected_ok, (start, end, api))

    def test_14_register_preserves_safe_next_and_blocks_external_next(self):
        target = f"{reverse('fleet:car_detail', args=[self.car.pk])}?start_date=2026-12-20&end_date=2026-12-22"
        payload = {
            'username': 'next_cust',
            'first_name': 'سارا',
            'last_name': 'نوری',
            'email': 'next@example.com',
            'phone_number': '09128100099',
            'password1': 'StrongPass123!',
            'password2': 'StrongPass123!',
            'next': target,
        }
        resp = self.client.post(reverse('accounts:register'), data=payload)
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.url, target)

        self.client.post(reverse('accounts:logout'))
        ext_payload = {**payload, 'username': 'next_cust2', 'phone_number': '09128100098', 'next': 'https://evil.example.com/'}
        resp_ext = self.client.post(reverse('accounts:register'), data=ext_payload)
        self.assertEqual(resp_ext.status_code, 302)
        self.assertEqual(resp_ext.url, reverse('core:home'))

    def test_15_check_availability_api_handles_invalid_and_missing_car_id(self):
        url = reverse('rentals:check_availability')
        self.assertEqual(self.client.get(url, {'car_id': 'abc'}).status_code, 400)
        self.assertEqual(self.client.get(url, {'car_id': '-5'}).status_code, 400)
        self.assertEqual(self.client.get(url, {'car_id': '999999'}).status_code, 404)
        today = timezone.localdate()
        ok_resp = self.client.get(url, {
            'car_id': str(self.car.pk),
            'start_date': (today + timedelta(days=2)).isoformat(),
            'end_date': (today + timedelta(days=4)).isoformat(),
        })
        self.assertEqual(ok_resp.status_code, 200)

    # --- #17: DB-level CHECK constraints ---
    def test_17_database_check_constraints_reject_invalid_rows(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Car.objects.create(brand=self.brand, model_name='NegPrice', year=2022, daily_price=-100, capacity=4)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Car.objects.create(brand=self.brand, model_name='BadCap', year=2022, daily_price=1000, capacity=99)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Car.objects.create(brand=self.brand, model_name='SolarYear', year=1402, daily_price=1000, capacity=4)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Car.objects.create(brand=self.brand, model_name='BadLat', year=2022, daily_price=1000, capacity=4, latitude=120, longitude=51)
        today = timezone.localdate()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                RentalContract.objects.create(
                    customer=self.customer1,
                    car=self.car,
                    start_date=today + timedelta(days=5),
                    end_date=today + timedelta(days=2),
                    daily_rate_snapshot=1000,
                    total_price=1000,
                )

    # --- #18: Admin locks workflow fields on existing contracts ---
    def test_18_rental_admin_locks_workflow_fields_and_disables_delete(self):
        today = timezone.localdate()
        contract = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=4),
            status='PENDING',
        )
        site = AdminSite()
        ma = RentalContractAdmin(RentalContract, site)
        rf = RequestFactory().get('/admin/')
        rf.user = self.manager1
        ro = ma.get_readonly_fields(rf, obj=contract)
        for field in ('status', 'customer', 'car', 'start_date', 'end_date', 'daily_rate_snapshot', 'total_price', 'reviewed_by'):
            self.assertIn(field, ro)
        self.assertFalse(ma.has_delete_permission(rf, obj=contract))

    # --- #19: Price change detection at creation ---
    def test_19_create_rental_request_uses_locked_car_price_and_reports_diff(self):
        today = timezone.localdate()
        contract, diff = create_rental_request(
            car_id=self.car.pk,
            customer=self.customer1,
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=4),
            expected_daily_rate=Decimal('2500000'),
        )
        self.assertIsNotNone(diff)
        self.assertEqual(diff.expected_rate, Decimal('2500000'))
        self.assertEqual(diff.actual_rate, Decimal('3000000'))
        self.assertEqual(contract.daily_rate_snapshot, Decimal('3000000'))
        self.assertEqual(contract.total_price, Decimal('6000000'))

    # --- #20: Saving user name does NOT reset group permissions ---
    def test_20_editing_user_profile_does_not_overwrite_group_permissions(self):
        mgr_group = Group.objects.get(name=MANAGERS_GROUP_NAME)
        custom_perm = Permission.objects.filter(codename='view_customuser').first()
        self.assertIsNotNone(custom_perm)
        mgr_group.permissions.add(custom_perm)

        self.manager1.first_name = 'نام جدید'
        self.manager1.save()
        self.assertTrue(mgr_group.permissions.filter(pk=custom_perm.pk).exists())

    # --- #24: No raw OTP in dashboard/NotificationLog/Admin when DEBUG=False ---
    @override_settings(DEBUG=False, SECURE_SSL_REDIRECT=False)
    def test_24_otp_not_exposed_in_dashboard_logs_or_db_when_debug_false(self):
        token_obj, raw_otp = issue_sms_otp(self.customer1)
        self.assertEqual(len(token_obj.token), 64)
        self.assertNotEqual(token_obj.token, raw_otp)

        self.client.force_login(self.customer1)
        dash = self.client.get(reverse('accounts:customer_dashboard'))
        self.assertEqual(dash.status_code, 200)
        self.assertNotIn(raw_otp, dash.content.decode('utf-8'))

        sms_page = self.client.get(reverse('accounts:verify_sms'))
        self.assertEqual(sms_page.status_code, 200)
        self.assertNotIn(raw_otp, sms_page.content.decode('utf-8'))

        for log in NotificationLog.objects.for_user(self.customer1):
            self.assertNotIn(raw_otp, log.message)

    # --- #25: Changing email/phone invalidates old token atomically ---
    def test_25_changing_email_or_phone_invalidates_previous_token(self):
        old_tok, old_url = issue_email_verification(self.customer1)
        old_raw = re.search(r'/accounts/verify-email/([^/\s]+)/', old_url).group(1)

        form = ProfileUpdateForm(
            data={
                'first_name': 'علی',
                'last_name': 'رضایی',
                'email': 'new_email@example.com',
                'phone_number': '09128100097',
                'national_code': '',
            },
            instance=self.customer1,
        )
        old_sms, old_otp = issue_sms_otp(self.customer1)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()

        old_tok.refresh_from_db()
        old_sms.refresh_from_db()
        self.assertTrue(old_tok.is_used)
        self.assertTrue(old_sms.is_used)

        # پیوند قدیمی ایمیل باید رد شود
        self.client.get(reverse('accounts:verify_email', args=[old_raw]))
        self.customer1.refresh_from_db()
        self.assertFalse(self.customer1.is_email_verified)

        # پیوند جدید باید فقط یک‌بار پذیرفته شود
        _, new_url = issue_email_verification(self.customer1)
        new_raw = re.search(r'/accounts/verify-email/([^/\s]+)/', new_url).group(1)
        self.client.get(reverse('accounts:verify_email', args=[new_raw]))
        self.customer1.refresh_from_db()
        self.assertTrue(self.customer1.is_email_verified)

    # --- #27: Redacted token in logs and Admin ---
    def test_27_token_redacted_in_middleware_logs_and_admin(self):
        secret_tok = 'SUPER_SECRET_TOKEN_XYZ_12345'
        rf = RequestFactory().get(f'/accounts/verify-email/{secret_tok}/')
        rf.user = self.customer1
        mw = RequestLoggingMiddleware(lambda r: HttpResponse('ok'))
        with self.assertLogs('core', level='INFO') as cm:
            mw(rf)
        joined = '\n'.join(cm.output)
        self.assertNotIn(secret_tok, joined)
        self.assertIn('<redacted>', joined)

        site = AdminSite()
        va = VerificationTokenAdmin(VerificationToken, site)
        self.assertNotIn('token', va.list_display)
        self.assertNotIn('token', va.search_fields)
        self.assertIn('token', va.exclude)

    # --- #28 & #60: Honest simulated SMS, email timeout/failure, rollback safety & idempotency ---
    def test_28_and_60_notification_honesty_failure_rollback_and_idempotency(self):
        sms_log = send_sms_notification(self.customer1, 'تست', 'پیام آزمایشی')
        self.assertEqual(sms_log.status, 'SIMULATED')
        self.assertFalse(sms_log.is_sent)

        with override_settings(EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend'):
            console_log = send_email_notification(self.customer1, 'تست کنسول', 'بدنه')
            self.assertEqual(console_log.status, 'SIMULATED')
            self.assertFalse(console_log.is_sent)

        with patch('core.notifications.send_mail', side_effect=TimeoutError('SMTP slow')):
            with self.assertLogs('core', level='ERROR'):
                fail_log = send_email_notification(self.customer1, 'تست خطا', 'بدنه')
            self.assertEqual(fail_log.status, 'FAILED')
            self.assertFalse(fail_log.is_sent)

        # Idempotency با event_key تکراری
        today = timezone.localdate()
        contract = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=4),
            status='APPROVED',
        )
        mail.outbox.clear()
        notify_rental_approved(contract)
        notify_rental_approved(contract)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(
            NotificationLog.objects.filter(event_key=f'rental:{contract.pk}:approved:EMAIL').count(),
            1,
        )

    # --- #30: Fresh manager creation via create_superuser works cleanly ---
    def test_30_create_superuser_creates_manager_with_group_access(self):
        mgr = CustomUser.objects.create_superuser(
            username='fresh_super',
            email='fresh@example.com',
            password='StrongPassword!123',
            phone_number='09128100088',
        )
        self.assertEqual(mgr.role, 'MANAGER')
        self.assertTrue(mgr.is_manager)
        self.assertTrue(mgr.groups.filter(name=MANAGERS_GROUP_NAME).exists())
        self.client.force_login(mgr)
        self.assertEqual(self.client.get(reverse('accounts:manager_dashboard')).status_code, 200)

    # --- #44: Neutral default decision in ManagerDecisionForm ---
    def test_44_manager_decision_form_requires_explicit_choice(self):
        form = ManagerDecisionForm(data={'status': '', 'manager_note': 'بدون انتخاب'})
        self.assertFalse(form.is_valid())
        self.assertIn('status', form.errors)

    # --- #46: Full long manager note visible only to owning customer ---
    def test_46_long_manager_note_visible_in_full_to_owner_only(self):
        today = timezone.localdate()
        long_note = 'توضیح طولانی مدیر: ' + ('آدرس تحویل و مدارک لازم را همراه داشته باشید. ' * 5)
        RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=4),
            status='APPROVED',
            manager_note=long_note,
        )
        self.client.force_login(self.customer1)
        resp1 = self.client.get(reverse('rentals:my_rentals'))
        self.assertIn(long_note.strip()[:120], resp1.content.decode('utf-8'))

        self.client.force_login(self.customer2)
        resp2 = self.client.get(reverse('rentals:my_rentals'))
        self.assertNotIn('آدرس تحویل و مدارک لازم', resp2.content.decode('utf-8'))

    # --- #58: Login rate limiting throttles repeated failures without blocking other users ---
    def test_58_login_rate_limiting_blocks_target_only_and_recovers(self):
        url = reverse('accounts:login')
        for _ in range(5):
            resp = self.client.post(url, data={'username': self.customer1.username, 'password': 'wrong'})
        self.assertEqual(resp.status_code, 429)

        # کاربر مستقل همچنان بدون مانع وارد می‌شود
        ok_other = self.client.post(url, data={'username': self.customer2.username, 'password': 'StrongPassword!123'})
        self.assertEqual(ok_other.status_code, 302)
        self.client.post(reverse('accounts:logout'))

        # پس از انقضای کش محدودیت، کاربر اول دوباره می‌تواند وارد شود
        cache.clear()
        ok_first = self.client.post(url, data={'username': self.customer1.username, 'password': 'StrongPassword!123'})
        self.assertEqual(ok_first.status_code, 302)

    # --- #59: Distinguish same-model/year cars ---
    def test_59_same_model_cars_distinguished_by_internal_id(self):
        self.assertIn(f'#{self.car.pk}', str(self.car))
        self.assertIn(f'#{self.car_dup.pk}', str(self.car_dup))
        self.assertNotEqual(str(self.car), str(self.car_dup))
        self.client.force_login(self.manager1)
        resp = self.client.get(reverse('fleet:manager_car_list'))
        html = resp.content.decode('utf-8')
        self.assertIn(f'#{self.car.pk}', html)
        self.assertIn(f'#{self.car_dup.pk}', html)

    # --- #61: Trusted proxy X-Forwarded-For ---
    def test_61_get_client_ip_respects_trusted_proxies(self):
        rf = RequestFactory()
        direct = rf.get('/', REMOTE_ADDR='203.0.113.10', HTTP_X_FORWARDED_FOR='1.2.3.4')
        with override_settings(TRUSTED_PROXY_IPS=[]):
            self.assertEqual(get_client_ip(direct), '203.0.113.10')

        proxied = rf.get('/', REMOTE_ADDR='10.0.0.1', HTTP_X_FORWARDED_FOR='198.51.100.7, 10.0.0.1')
        with override_settings(TRUSTED_PROXY_IPS=['10.0.0.1']):
            self.assertEqual(get_client_ip(proxied), '198.51.100.7')

    # --- #62: HTTPS security settings work cleanly ---
    @override_settings(
        DEBUG=False,
        SECURE_SSL_REDIRECT=True,
        SESSION_COOKIE_SECURE=True,
        CSRF_COOKIE_SECURE=True,
    )
    def test_62_https_redirects_http_and_serves_https_with_secure_cookies(self):
        http_resp = self.client.get(reverse('core:home'), secure=False)
        self.assertEqual(http_resp.status_code, 301)
        self.assertTrue(http_resp.url.startswith('https://'))

        https_resp = self.client.get(reverse('core:home'), secure=True)
        self.assertEqual(https_resp.status_code, 200)
        login_resp = self.client.post(
            reverse('accounts:login'),
            data={'username': self.customer1.username, 'password': 'StrongPassword!123'},
            secure=True,
        )
        self.assertEqual(login_resp.status_code, 302)
        self.assertTrue(login_resp.cookies['sessionid']['secure'])
        self.assertTrue(login_resp.cookies['sessionid']['httponly'])

    # --- #64: Safe feature splitting (hyphens preserved, empty neutral) ---
    def test_64_features_split_preserves_hyphens_and_full_detail(self):
        self.assertEqual(split_features(''), [])
        parts = split_features('دو-دیفرانسیل، Wi-Fi داخلی، سانروف، سنسور عقب', limit=3)
        self.assertEqual(parts, ['دو-دیفرانسیل', 'Wi-Fi داخلی', 'سانروف'])
        self.assertEqual(format_toman(Decimal('12500000')), '۱۲٬۵۰۰٬۰۰۰')

    # --- #65: Coordinates zero vs None ---
    def test_65_coordinates_zero_and_none_handled_without_tehran_default(self):
        car_zero = Car.objects.create(
            brand=self.brand, model_name='ZeroCoord', year=2022, daily_price=1000000, capacity=4,
            pickup_address='نقطه صفر', latitude=0.0, longitude=0.0,
        )
        resp_zero = self.client.get(reverse('fleet:car_detail', args=[car_zero.pk]))
        html_zero = resp_zero.content.decode('utf-8')
        m = re.search(r'<script id="car-location-data" type="application/json">(.*?)</script>', html_zero)
        self.assertIsNotNone(m)
        loc = json.loads(m.group(1))
        self.assertEqual(loc['lat'], 0.0)
        self.assertEqual(loc['lng'], 0.0)

        car_none = Car.objects.create(
            brand=self.brand, model_name='NoCoord', year=2022, daily_price=1000000, capacity=4,
            pickup_address='بدون مختصات', latitude=None, longitude=None,
        )
        resp_none = self.client.get(reverse('fleet:car_detail', args=[car_none.pk]))
        html_none = resp_none.content.decode('utf-8')
        self.assertNotIn('id="car-location-data"', html_none)
        self.assertIn('مختصات جغرافیایی برای نمایش روی نقشه ثبت نشده است', html_none)

    # --- #66: Manager car list pagination ---
    def test_66_manager_car_list_paginates_all_rows(self):
        for i in range(11):
            Car.objects.create(
                brand=self.brand, model_name=f'Paged-{i:02d}', year=2021, daily_price=1500000, capacity=4
            )
        self.client.force_login(self.manager1)
        p1 = self.client.get(reverse('fleet:manager_car_list'))
        self.assertEqual(p1.status_code, 200)
        self.assertIn('page=2', p1.content.decode('utf-8'))
        p2 = self.client.get(reverse('fleet:manager_car_list'), {'page': 2})
        self.assertEqual(p2.status_code, 200)

    # --- #67: Single non-field error on overlap with PRG ---
    def test_67_no_duplicate_overlap_error_message(self):
        today = timezone.localdate()
        RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=5),
            status='PENDING',
        )
        self.client.force_login(self.customer2)
        resp = self.client.post(
            reverse('rentals:create_request', args=[self.car.pk]),
            data={
                'start_date': (today + timedelta(days=3)).isoformat(),
                'end_date': (today + timedelta(days=6)).isoformat(),
            },
            follow=True,
        )
        self.assertEqual(len(resp.redirect_chain), 1)
        self.assertTrue(resp.redirect_chain[0][0].startswith(f"{reverse('fleet:car_detail', args=[self.car.pk])}?qflow="))
        self.assertEqual(resp.redirect_chain[0][1], 302)
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode('utf-8')
        self.assertEqual(html.count('در بازه زمانی انتخابی قبلاً رزرو شده است'), 1)

    # --- Appendix B: Zero CDN links in core pages ---
    def test_appendix_b_templates_use_local_vendor_assets_without_cdn(self):
        for url in (reverse('core:home'), reverse('fleet:car_list'), reverse('fleet:car_detail', args=[self.car.pk])):
            resp = self.client.get(url)
            html = resp.content.decode('utf-8')
            self.assertNotIn('cdnjs.cloudflare.com', html)
            self.assertNotIn('cdn.jsdelivr.net', html)
            self.assertNotIn('fonts.googleapis.com', html)
            self.assertIn('/static/vendor/bootstrap/bootstrap.rtl.min.css', html)
