"""
آزمون‌های جامع رگرسیون نسخه ۴ (V4) برای یافته‌های V3-A، V3-B، V3-C، V3-D و V3-E.
"""
from datetime import timedelta
from decimal import Decimal
from io import StringIO
import re
import threading
from unittest.mock import patch

from django.core.management import call_command
from django.db import close_old_connections, connection
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from accounts.permissions import ensure_groups_and_permissions, sync_user_groups
from core.jalali import format_jalali_date
from core.models import NotificationLog
from fleet.admin import CarAdmin
from fleet.models import Car, CarBrand
from rentals.models import MAX_PENDING_PER_USER, RentalContract, RentalQuote
from rentals.quotes import _get_quotes_store, _save_quotes_store, unsign_quote_id
from rentals.services import create_rental_request, review_rental_contract


def _extract_hidden(html: str, name: str) -> str:
    m = re.search(rf'name="{re.escape(name)}"[^>]*value="([^"]*)"', html)
    if not m:
        m = re.search(rf'value="([^"]*)"[^>]*name="{re.escape(name)}"', html)
    return m.group(1) if m else ''


class V4AdminLostUpdateRegressionTests(TestCase):
    """V3-A: جلوگیری از بازگشت ناخواسته قیمت در Django Admin و مسیرهای ویرایش خودرو."""

    def setUp(self):
        self.mgr1 = CustomUser.objects.create_user(
            username='v4_mgr1',
            email='v4_mgr1@example.com',
            password='StrongPassword!123',
            phone_number='09127100001',
            role='MANAGER',
            is_staff=True,
            is_superuser=True,
        )
        self.mgr2 = CustomUser.objects.create_user(
            username='v4_mgr2',
            email='v4_mgr2@example.com',
            password='StrongPassword!123',
            phone_number='09127100002',
            role='MANAGER',
            is_staff=True,
            is_superuser=True,
        )
        self.brand = CarBrand.objects.create(name='تویوتا', country='ژاپن')
        self.car_a = Car.objects.create(
            brand=self.brand,
            model_name='GT86',
            year=2019,
            daily_price=Decimal('8500000'),
            capacity=4,
            status='AVAILABLE',
            pickup_address='شیراز، دروازه قرآن',
        )
        self.car_b = Car.objects.create(
            brand=self.brand,
            model_name='RAV4',
            year=2022,
            daily_price=Decimal('7900000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='تبریز، میدان راهنمایی',
        )

    def test_v3_a_admin_changelist_disables_inline_price_editing_but_displays_price_column(self):
        self.assertNotIn('daily_price', CarAdmin.list_editable)
        self.assertIn('daily_price', CarAdmin.list_display)

        c1 = self.client_class()
        c1.force_login(self.mgr1)
        resp = c1.get('/admin/fleet/car/')
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode('utf-8')

        # ستون قیمت در جدول نمایش داده می‌شود
        self.assertIn('8500000', html)
        self.assertIn('7900000', html)
        # هیچ ورودی ویرایش خطی changelist برای daily_price رندر نمی‌شود
        self.assertIsNone(re.search(r'name="form-\d+-daily_price"', html))
        self.assertNotIn('name="form-TOTAL_FORMS"', html)

    def test_v3_a_two_managers_editing_different_cars_in_admin_preserve_both_updates(self):
        c1, c2 = self.client_class(), self.client_class()
        c1.force_login(self.mgr1)
        c2.force_login(self.mgr2)

        url_a = reverse('admin:fleet_car_change', args=[self.car_a.pk])
        url_b = reverse('admin:fleet_car_change', args=[self.car_b.pk])

        html_a = c1.get(url_a).content.decode('utf-8')
        html_b = c2.get(url_b).content.decode('utf-8')
        ver_a = _extract_hidden(html_a, 'record_version')
        ver_b = _extract_hidden(html_b, 'record_version')

        r1 = c1.post(url_a, data={
            'record_version': ver_a,
            'brand': self.brand.pk,
            'model_name': 'GT86',
            'year': 2019,
            'daily_price': '6123000',
            'capacity': 4,
            'status': 'AVAILABLE',
            'pickup_address': 'شیراز، دروازه قرآن',
            'features': '',
        })
        r2 = c2.post(url_b, data={
            'record_version': ver_b,
            'brand': self.brand.pk,
            'model_name': 'RAV4',
            'year': 2022,
            'daily_price': '5234000',
            'capacity': 5,
            'status': 'AVAILABLE',
            'pickup_address': 'تبریز، میدان راهنمایی',
            'features': '',
        })
        self.assertEqual(r1.status_code, 302)
        self.assertEqual(r2.status_code, 302)

        self.car_a.refresh_from_db()
        self.car_b.refresh_from_db()
        self.assertEqual(self.car_a.daily_price, Decimal('6123000'))
        self.assertEqual(self.car_b.daily_price, Decimal('5234000'))

    def test_v3_a_two_managers_same_car_in_admin_and_missing_invalid_version_rejected(self):
        c1, c2 = self.client_class(), self.client_class()
        c1.force_login(self.mgr1)
        c2.force_login(self.mgr2)

        url_a = reverse('admin:fleet_car_change', args=[self.car_a.pk])
        ver_1 = _extract_hidden(c1.get(url_a).content.decode('utf-8'), 'record_version')
        ver_2 = _extract_hidden(c2.get(url_a).content.decode('utf-8'), 'record_version')
        self.assertEqual(ver_1, '1')
        self.assertEqual(ver_2, '1')

        # مدیر ۱ قیمت را به ۶٬۱۲۳٬۰۰۰ تغییر می‌دهد
        r1 = c1.post(url_a, data={
            'record_version': ver_1,
            'brand': self.brand.pk,
            'model_name': 'GT86',
            'year': 2019,
            'daily_price': '6123000',
            'capacity': 4,
            'status': 'AVAILABLE',
            'pickup_address': 'شیراز، دروازه قرآن',
            'features': '',
        })
        self.assertEqual(r1.status_code, 302)

        # مدیر ۲ با نسخه قدیمی ۱ نباید بتواند قیمت را برگرداند
        r2_stale = c2.post(url_a, data={
            'record_version': ver_2,
            'brand': self.brand.pk,
            'model_name': 'GT86',
            'year': 2019,
            'daily_price': '8500000',
            'capacity': 4,
            'status': 'AVAILABLE',
            'pickup_address': 'شیراز، دروازه قرآن',
            'features': '',
        })
        self.assertEqual(r2_stale.status_code, 200)
        self.assertIn('تغییر کرده است', r2_stale.content.decode('utf-8'))
        self.car_a.refresh_from_db()
        self.assertEqual(self.car_a.daily_price, Decimal('6123000'))
        self.assertEqual(self.car_a.version, 2)

        # ارسال بدون record_version یا مقدار نامعتبر در ادمین، فرم ویرایش مدیر و تغییر سریع وضعیت رد می‌شود
        for bad_ver in (None, '', 'not-an-int'):
            admin_payload = {
                'brand': self.brand.pk,
                'model_name': 'GT86',
                'year': 2019,
                'daily_price': '9999000',
                'capacity': 4,
                'status': 'AVAILABLE',
                'pickup_address': 'شیراز، دروازه قرآن',
                'features': '',
            }
            if bad_ver is not None:
                admin_payload['record_version'] = bad_ver
            r_bad_admin = c2.post(url_a, data=admin_payload)
            self.assertEqual(r_bad_admin.status_code, 200)
            self.car_a.refresh_from_db()
            self.assertEqual(self.car_a.daily_price, Decimal('6123000'))

            r_bad_mgr = c2.post(reverse('fleet:car_update', args=[self.car_a.pk]), data=admin_payload)
            self.assertEqual(r_bad_mgr.status_code, 200)
            self.car_a.refresh_from_db()
            self.assertEqual(self.car_a.daily_price, Decimal('6123000'))

            status_payload = {'status': 'MAINTENANCE'}
            if bad_ver is not None:
                status_payload['record_version'] = bad_ver
            r_bad_status = c2.post(
                reverse('fleet:car_status_change', args=[self.car_a.pk]),
                data=status_payload,
                follow=True,
            )
            self.assertEqual(r_bad_status.status_code, 200)
            self.car_a.refresh_from_db()
            self.assertEqual(self.car_a.status, 'AVAILABLE')


class V4AdminAndRentalConcurrencyTests(TransactionTestCase):
    """V3-A #6: هم‌زمانی تغییر وضعیت خودرو با تأیید اجاره روی PostgreSQL."""

    def setUp(self):
        self.assertEqual(connection.vendor, 'postgresql')
        ensure_groups_and_permissions()
        self.mgr = CustomUser.objects.create_user(
            username='v4_conc_mgr',
            email='v4_conc_mgr@example.com',
            password='StrongPassword!123',
            phone_number='09127200001',
            role='MANAGER',
            is_staff=True,
            is_superuser=True,
        )
        sync_user_groups(self.mgr)
        self.cust = CustomUser.objects.create_user(
            username='v4_conc_cust',
            email='v4_conc_cust@example.com',
            password='StrongPassword!123',
            phone_number='09127200002',
            role='CUSTOMER',
        )
        sync_user_groups(self.cust)
        self.brand = CarBrand.objects.create(name='تویوتا', country='ژاپن')
        self.car = Car.objects.create(
            brand=self.brand,
            model_name='Corolla',
            year=2023,
            daily_price=Decimal('4700000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='اصفهان، میدان آزادی',
        )
        today = timezone.localdate()
        self.contract, _ = create_rental_request(
            car_id=self.car.pk,
            customer=self.cust,
            start_date=today,
            end_date=today + timedelta(days=2),
            expected_daily_rate=self.car.daily_price,
        )

    def test_v3_a_concurrent_status_change_and_rental_approval_never_corrupt_state(self):
        client = Client()
        client.force_login(self.mgr)
        initial_ver = self.car.version
        status_url = reverse('fleet:car_status_change', args=[self.car.pk])

        barrier = threading.Barrier(2, timeout=10)
        errors = [None, None]

        def do_approve():
            close_old_connections()
            try:
                barrier.wait()
                review_rental_contract(
                    contract_id=self.contract.pk,
                    manager=self.mgr,
                    decision='APPROVED',
                    manager_note='تأیید هم‌زمان',
                )
            except Exception as exc:
                errors[0] = exc
            finally:
                connection.close()

        def do_status_maintenance():
            close_old_connections()
            try:
                barrier.wait()
                c = Client()
                c.force_login(self.mgr)
                c.post(status_url, data={'status': 'MAINTENANCE', 'record_version': initial_ver})
            except Exception as exc:
                errors[1] = exc
            finally:
                connection.close()

        t1 = threading.Thread(target=do_approve)
        t2 = threading.Thread(target=do_status_maintenance)
        t1.start()
        t2.start()
        t1.join(timeout=20)
        t2.join(timeout=20)

        self.car.refresh_from_db()
        self.contract.refresh_from_db()
        # حالت سازگار: یا قرارداد تأیید شده و خودرو RENTED است، یا خودرو به تعمیرگاه رفته و تأیید رد شده است
        if self.contract.status == 'APPROVED':
            self.assertEqual(self.car.status, 'RENTED')
        else:
            self.assertEqual(self.contract.status, 'PENDING')
            self.assertEqual(self.car.status, 'MAINTENANCE')


class V4SeedDataSafetyTests(TestCase):
    """V3-B & V3-E: آزمون‌های ایمنی تولید داده نمایشی با شناسه پایدار، حفظ داده‌های واقعی و ایمیل‌های امن."""

    def setUp(self):
        self.brand_bmw = CarBrand.objects.create(name='بی‌ام‌و', country='آلمان')
        self.brand_peugeot = CarBrand.objects.create(name='پژو', country='فرانسه')

    @override_settings(DEBUG=True)
    def test_v3_b_unrelated_duplicate_models_and_missing_fields_never_hijacked(self):
        # دو خودروی مستقل هم‌برند، هم‌مدل و هم‌سال مشابه پژو ۲۰۶ نمونه
        u1 = Car.objects.create(
            brand=self.brand_peugeot,
            model_name='206',
            year=2021,
            daily_price=Decimal('1350000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='آدرس واقعی ۱ بدون مختصات',
            latitude=None,
            longitude=None,
            demo_image='',
        )
        u2 = Car.objects.create(
            brand=self.brand_peugeot,
            model_name='206',
            year=2021,
            daily_price=Decimal('1420000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='آدرس واقعی ۲ بدون تصویر',
            latitude=35.7000,
            longitude=51.4000,
            demo_image='',
        )
        # خودروی مستقل مطابق BMW 530i نمونه با وضعیت AVAILABLE
        u_bmw = Car.objects.create(
            brand=self.brand_bmw,
            model_name='530i',
            year=2022,
            daily_price=Decimal('19000000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='آدرس مستقل شرکت مشتری',
            latitude=None,
            longitude=None,
            demo_image='',
        )

        out = StringIO()
        call_command('seed_data', stdout=out)
        output = out.getvalue()

        # نباید خطای MultipleObjectsReturned رخ دهد و داده‌های واقعی دست‌نخورده می‌مانند
        for u, expected_addr, expected_price, expected_lat in [
            (u1, 'آدرس واقعی ۱ بدون مختصات', Decimal('1350000'), None),
            (u2, 'آدرس واقعی ۲ بدون تصویر', Decimal('1420000'), 35.7000),
            (u_bmw, 'آدرس مستقل شرکت مشتری', Decimal('19000000'), None),
        ]:
            u.refresh_from_db()
            self.assertIsNone(u.demo_seed_key)
            self.assertEqual(u.status, 'AVAILABLE')
            self.assertEqual(u.pickup_address, expected_addr)
            self.assertEqual(u.daily_price, expected_price)
            self.assertEqual(u.latitude, expected_lat)
            self.assertEqual(u.demo_image, '')
            self.assertEqual(u.rental_contracts.count(), 0)

        # ۲۰ خودروی نمایشی + ۳ خودروی مستقل = ۲۳ خودرو
        self.assertEqual(Car.objects.filter(demo_seed_key__isnull=False).count(), 20)
        self.assertEqual(Car.objects.filter(demo_seed_key__isnull=True).count(), 3)
        self.assertEqual(Car.objects.count(), 23)
        self.assertIn('خودروهای نمایشی جدید: 20', output)
        self.assertIn('خودروهای مستقل حفظ‌شده: 3', output)
        self.assertIn('مجموع کل ناوگان در پایگاه‌داده: 23', output)

        # اجرای مجدد (روی روز دیگر) باید کاملاً idempotent باشد
        tomorrow = timezone.localdate() + timedelta(days=1)
        out2 = StringIO()
        with patch('core.management.commands.seed_data.timezone.localdate', return_value=tomorrow):
            call_command('seed_data', stdout=out2)
        output2 = out2.getvalue()
        self.assertEqual(Car.objects.count(), 23)
        self.assertIn('خودروهای نمایشی جدید: 0', output2)
        self.assertIn('خودروهای نمایشی موجود: 20', output2)

    @override_settings(DEBUG=True)
    def test_v3_b_unrelated_user_sharing_demo_username_is_never_overwritten(self):
        real_cust = CustomUser.objects.create_user(
            username='customer1',
            email='real_owner@org.example',
            password='RealOwnerPassword!123',
            phone_number='09199998877',
            role='MANAGER',
            is_staff=True,
        )
        out = StringIO()
        call_command('seed_data', stdout=out)
        output = out.getvalue()

        real_cust.refresh_from_db()
        self.assertIsNone(real_cust.demo_seed_key)
        self.assertEqual(real_cust.email, 'real_owner@org.example')
        self.assertEqual(real_cust.role, 'MANAGER')
        self.assertTrue(real_cust.check_password('RealOwnerPassword!123'))
        # قراردادهای وابسته به customer1 نباید به کاربر غیرمرتبط متصل شوند
        self.assertEqual(RentalContract.objects.filter(customer=real_cust).count(), 0)
        self.assertIn('تداخل دارد', output)

    @override_settings(DEBUG=True)
    def test_v3_b_safe_demo_emails_and_rollback_on_partial_failure_and_real_history_preserved(self):
        # شکست در میانه اجرا باید کل تراکنش را rollback کند
        with patch.object(RentalContract, 'save', side_effect=RuntimeError('Simulated DB error')):
            with self.assertRaises(RuntimeError):
                call_command('seed_data', stdout=StringIO())
        self.assertEqual(Car.objects.count(), 0)
        self.assertEqual(RentalContract.objects.count(), 0)

        # اجرای موفق و بررسی ایمیل‌های دامنه مثال
        call_command('seed_data', stdout=StringIO())
        mgr1 = CustomUser.objects.get(demo_seed_key='demo:user:manager1')
        mgr2 = CustomUser.objects.get(demo_seed_key='demo:user:manager2')
        self.assertEqual(mgr1.email, 'manager1@example.com')
        self.assertEqual(mgr2.email, 'manager2@example.com')
        self.assertFalse(CustomUser.objects.filter(email__endswith='@rentino.ir').exists())

        # قرارداد واقعی روی خودروی واقعی در --refresh-demo-dates هرگز تغییر نمی‌کند
        real_cust = CustomUser.objects.create_user(
            username='real_biz_cust',
            email='biz@example.com',
            password='StrongPassword!123',
            phone_number='09127776655',
            role='CUSTOMER',
        )
        real_car = Car.objects.create(
            brand=self.brand_toyota if hasattr(self, 'brand_toyota') else CarBrand.objects.get(name='تویوتا'),
            model_name='Camry',
            year=2023,
            daily_price=Decimal('6000000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='تهران، دفتر مستقل',
        )
        today = timezone.localdate()
        real_contract = RentalContract.objects.create(
            customer=real_cust,
            car=real_car,
            start_date=today + timedelta(days=1),
            end_date=today + timedelta(days=3),
            status='APPROVED',
        )
        future_day = today + timedelta(days=15)
        with patch('core.management.commands.seed_data.timezone.localdate', return_value=future_day):
            call_command('seed_data', refresh_demo_dates=True, stdout=StringIO())
        real_contract.refresh_from_db()
        self.assertEqual(real_contract.start_date, today + timedelta(days=1))
        self.assertEqual(real_contract.end_date, today + timedelta(days=3))

    @override_settings(DEBUG=True)
    def test_v3_b_migration_backfill_links_verified_v3_only_and_preserves_ambiguous(self):
        import importlib
        from django.apps import apps as django_apps

        backfill_mod = importlib.import_module('core.migrations.0006_backfill_verified_demo_seed_keys')
        v3_mgr = CustomUser.objects.create_user(
            username='manager1',
            email='soroush@rentino.ir',
            password='StrongPassword!123',
            phone_number='09121111111',
            national_code='0011223344',
            first_name='سروش',
            last_name='حامدی',
            role='MANAGER',
            is_staff=True,
            is_superuser=True,
        )
        v3_cust = CustomUser.objects.create_user(
            username='customer1',
            email='ali@example.com',
            password='StrongPassword!123',
            phone_number='09123333333',
            national_code='0033445566',
            role='CUSTOMER',
        )
        # خودروی احرازشده V3 (دارای demo_image و آدرس دقیق V3)
        v3_bmw = Car.objects.create(
            brand=self.brand_bmw,
            model_name='530i',
            year=2022,
            daily_price=Decimal('14500000'),
            capacity=5,
            status='RENTED',
            pickup_address='تبریز، میدان جهاد / نصف‌راه (محدوده تحویل عمومی)',
            latitude=38.0685,
            longitude=46.2562,
            demo_image='demo_cars/bmw_530i.webp',
        )
        # خودروی هم‌مدل مستقل بدون امضای V3
        ambiguous_bmw = Car.objects.create(
            brand=self.brand_bmw,
            model_name='530i',
            year=2022,
            daily_price=Decimal('16000000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='تهران، آدرس مستقل',
            demo_image='',
        )
        v3_contract = RentalContract.objects.create(
            contract_code='CR-SEED-ACT-BMW',
            customer=v3_cust,
            car=v3_bmw,
            start_date=timezone.localdate(),
            end_date=timezone.localdate() + timedelta(days=3),
            status='APPROVED',
        )

        backfill_mod.backfill_verified_demo_seed_keys(django_apps, None)

        v3_mgr.refresh_from_db()
        v3_cust.refresh_from_db()
        v3_bmw.refresh_from_db()
        ambiguous_bmw.refresh_from_db()
        v3_contract.refresh_from_db()

        self.assertEqual(v3_mgr.demo_seed_key, 'demo:user:manager1')
        self.assertEqual(v3_cust.demo_seed_key, 'demo:user:customer1')
        self.assertEqual(v3_bmw.demo_seed_key, 'demo:car:tabriz-bmw-530i')
        self.assertIsNone(ambiguous_bmw.demo_seed_key)
        self.assertEqual(v3_contract.demo_seed_key, 'demo:contract:SEED-ACT-BMW')

        # اجرای seed_data پس از مهاجرت باید مدیر قدیمی @rentino.ir را به @example.com ارتقا دهد و خودروی مبهم را دست نزند
        call_command('seed_data', stdout=StringIO())
        v3_mgr.refresh_from_db()
        ambiguous_bmw.refresh_from_db()
        self.assertEqual(v3_mgr.email, 'manager1@example.com')
        self.assertIsNone(ambiguous_bmw.demo_seed_key)
        self.assertEqual(ambiguous_bmw.status, 'AVAILABLE')
        self.assertEqual(Car.objects.filter(demo_seed_key__isnull=False).count(), 20)
        self.assertEqual(Car.objects.count(), 21)


class V4SameVehicleMultiTabQuoteTests(TestCase):
    """V3-C: ایزوله‌سازی کامل چند تب هم‌زمان مشتری روی یک خودروی یکسان."""

    def setUp(self):
        self.cust1 = CustomUser.objects.create_user(
            username='v4_tab_cust1',
            email='v4_tab_cust1@example.com',
            password='StrongPassword!123',
            phone_number='09127300001',
            role='CUSTOMER',
        )
        self.cust2 = CustomUser.objects.create_user(
            username='v4_tab_cust2',
            email='v4_tab_cust2@example.com',
            password='StrongPassword!123',
            phone_number='09127300002',
            role='CUSTOMER',
        )
        self.brand = CarBrand.objects.create(name='تویوتا', country='ژاپن')
        self.car = Car.objects.create(
            brand=self.brand,
            model_name='GT86',
            year=2019,
            daily_price=Decimal('8500000'),
            capacity=4,
            status='AVAILABLE',
            pickup_address='شیراز، دروازه قرآن',
        )
        self.car2 = Car.objects.create(
            brand=self.brand,
            model_name='RAV4',
            year=2022,
            daily_price=Decimal('7800000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='تبریز، میدان راهنمایی',
        )

    def test_v3_c_same_vehicle_two_tabs_independent_on_refresh_abandon_and_consume(self):
        today = timezone.localdate()
        d1_s, d1_e = (today + timedelta(days=3)).isoformat(), (today + timedelta(days=5)).isoformat()
        d2_s, d2_e = (today + timedelta(days=10)).isoformat(), (today + timedelta(days=13)).isoformat()

        self.client.force_login(self.cust1)
        detail_url = reverse('fleet:car_detail', args=[self.car.pk])
        req_url = reverse('rentals:create_request', args=[self.car.pk])

        # باز کردن دو تب مستقل روی یک خودرو در یک نشست
        qt1 = _extract_hidden(self.client.get(detail_url).content.decode('utf-8'), 'quote_token')
        qt2 = _extract_hidden(self.client.get(detail_url).content.decode('utf-8'), 'quote_token')
        self.assertNotEqual(qt1, qt2)

        # تغییر نرخ خودرو
        self.car.daily_price = Decimal('9000000')
        self.car.save(update_fields=['daily_price'])

        # هر دو تب وارد مرحله تأییدیه پیش‌فاکتور می‌شوند
        r1 = self.client.post(req_url, data={'start_date': d1_s, 'end_date': d1_e, 'expected_daily_rate': '8500000', 'quote_token': qt1}, follow=True)
        r2 = self.client.post(req_url, data={'start_date': d2_s, 'end_date': d2_e, 'expected_daily_rate': '8500000', 'quote_token': qt2}, follow=True)

        flow1_url = r1.redirect_chain[-1][0]
        flow2_url = r2.redirect_chain[-1][0]
        self.assertNotEqual(flow1_url, flow2_url)
        self.assertIn('qflow=', flow1_url)
        self.assertIn('qflow=', flow2_url)

        # بازآوری تب ۱ پس از تاییدیه تب ۲ باید دقیقاً تاریخ‌ها و مبلغ تب ۱ (۱۸٬۰۰۰٬۰۰۰) را نمایش دهد
        h1_refreshed = self.client.get(flow1_url).content.decode('utf-8')
        h2_refreshed = self.client.get(flow2_url).content.decode('utf-8')
        self.assertIn(f'data-quote-start="{d1_s}"', h1_refreshed)
        self.assertIn(f'data-quote-end="{d1_e}"', h1_refreshed)
        self.assertIn('۱۸٬۰۰۰٬۰۰۰', h1_refreshed)

        self.assertIn(f'data-quote-start="{d2_s}"', h2_refreshed)
        self.assertIn(f'data-quote-end="{d2_e}"', h2_refreshed)
        self.assertIn('۲۷٬۰۰۰٬۰۰۰', h2_refreshed)

        # ناوبری عادی به آدرس خودرو بدون qflow نباید پیش‌فاکتور هیچ تبی را بازیابی کند
        plain_html = self.client.get(detail_url).content.decode('utf-8')
        self.assertNotIn('id="price-change-confirm-box"', plain_html)

        # لغو/انصراف تب ۲ نباید روی اعتبار تب ۱ اثر بگذارد
        qflow2 = _extract_hidden(h2_refreshed, 'qflow')
        abandon_resp = self.client.post(reverse('rentals:abandon_quote', args=[self.car.pk]), data={'qflow': qflow2})
        self.assertEqual(abandon_resp.status_code, 302)
        self.assertNotIn('id="price-change-confirm-box"', self.client.get(flow2_url).content.decode('utf-8'))

        # انقضای پیش‌فاکتور تب ۲ در حالی که تب ۱ همچنان معتبر است
        # (در اینجا برای آزمایش انقضا از ابتدا یک تب ۳ هم باز می‌کنیم)
        qt3 = _extract_hidden(self.client.get(detail_url).content.decode('utf-8'), 'quote_token')
        r3 = self.client.post(req_url, data={'start_date': d2_s, 'end_date': d2_e, 'expected_daily_rate': '8500000', 'quote_token': qt3}, follow=True)
        flow3_url = r3.redirect_chain[-1][0]
        qt3_confirm = _extract_hidden(r3.content.decode('utf-8'), 'quote_token')
        qid3 = unsign_quote_id(qt3_confirm)
        import time as _time
        RentalQuote.objects.filter(quote_id=qid3).update(expires_at_ts=_time.time() - 5)
        self.assertNotIn('id="price-change-confirm-box"', self.client.get(flow3_url).content.decode('utf-8'))

        # تایید نهایی تب ۱ با مبلغ دقیق ۱۸٬۰۰۰٬۰۰۰ تومان (با وجود انقضای تب ۳)
        qt1_confirm = _extract_hidden(h1_refreshed, 'quote_token')
        ok_resp = self.client.post(req_url, data={
            'start_date': d1_s,
            'end_date': d1_e,
            'expected_daily_rate': '9000000',
            'quote_token': qt1_confirm,
            'price_change_pending': '1',
            'confirm_price_change': 'on',
        })
        self.assertEqual(ok_resp.status_code, 302)
        self.assertEqual(ok_resp.url, reverse('rentals:my_rentals'))
        self.assertEqual(RentalContract.objects.count(), 1)
        self.assertEqual(RentalContract.objects.first().total_price, Decimal('18000000'))

        # بازآوری یا بازگشت مرورگر به flow1_url دیگر نباید پیش‌فاکتور مصرف‌شده را زنده کند
        after_back = self.client.get(flow1_url).content.decode('utf-8')
        self.assertNotIn('id="price-change-confirm-box"', after_back)

        # دسترسی مشتری ۲ به flow_url یا quote_token مشتری ۱ مسدود است
        c2 = self.client_class()
        c2.force_login(self.cust2)
        h_c2 = c2.get(flow1_url).content.decode('utf-8')
        self.assertNotIn('id="price-change-confirm-box"', h_c2)

    def test_v3_c_same_dates_two_tabs_second_booking_enforces_overlap(self):
        today = timezone.localdate()
        ds, de = (today + timedelta(days=4)).isoformat(), (today + timedelta(days=6)).isoformat()

        self.client.force_login(self.cust1)
        detail_url = reverse('fleet:car_detail', args=[self.car.pk])
        req_url = reverse('rentals:create_request', args=[self.car.pk])

        qt1 = _extract_hidden(self.client.get(detail_url).content.decode('utf-8'), 'quote_token')
        qt2 = _extract_hidden(self.client.get(detail_url).content.decode('utf-8'), 'quote_token')

        r1 = self.client.post(req_url, data={'start_date': ds, 'end_date': de, 'expected_daily_rate': '8500000', 'quote_token': qt1})
        self.assertEqual(r1.url, reverse('rentals:my_rentals'))

        r2 = self.client.post(req_url, data={'start_date': ds, 'end_date': de, 'expected_daily_rate': '8500000', 'quote_token': qt2}, follow=True)
        self.assertEqual(RentalContract.objects.count(), 1)
        self.assertIn('قبلاً رزرو شده است', r2.content.decode('utf-8'))


class V4ConcurrentSameSessionQuoteTests(TransactionTestCase):
    """V3-C #14: درخواست‌های هم‌زمان روی یک نشست واحد نباید پیش‌فاکتور دیگری را حذف کنند."""

    def setUp(self):
        self.assertEqual(connection.vendor, 'postgresql')
        ensure_groups_and_permissions()
        self.cust = CustomUser.objects.create_user(
            username='v4_qconc_cust',
            email='v4_qconc@example.com',
            password='StrongPassword!123',
            phone_number='09127400001',
            role='CUSTOMER',
        )
        sync_user_groups(self.cust)
        self.brand = CarBrand.objects.create(name='تویوتا', country='ژاپن')
        self.car = Car.objects.create(
            brand=self.brand,
            model_name='Camry',
            year=2023,
            daily_price=Decimal('6200000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='تهران، تجریش',
        )

    def test_v3_c_simultaneous_quote_requests_same_session_preserve_all_quotes(self):
        c_init = self.client_class()
        c_init.force_login(self.cust)
        session_cookie = c_init.cookies['sessionid'].value
        detail_url = reverse('fleet:car_detail', args=[self.car.pk])
        req_url = reverse('rentals:create_request', args=[self.car.pk])

        tokens = [None, None]
        errors = [None, None]
        barrier = threading.Barrier(2, timeout=10)

        def fetch_detail(idx):
            close_old_connections()
            try:
                cli = self.client_class()
                cli.cookies['sessionid'] = session_cookie
                barrier.wait()
                resp = cli.get(detail_url)
                tokens[idx] = _extract_hidden(resp.content.decode('utf-8'), 'quote_token')
            except Exception as exc:
                errors[idx] = exc
            finally:
                connection.close()

        t1 = threading.Thread(target=fetch_detail, args=(0,))
        t2 = threading.Thread(target=fetch_detail, args=(1,))
        t1.start()
        t2.start()
        t1.join(timeout=20)
        t2.join(timeout=20)

        self.assertEqual(errors, [None, None])
        self.assertTrue(tokens[0])
        self.assertTrue(tokens[1])
        self.assertNotEqual(tokens[0], tokens[1])
        # هر دو پیش‌فاکتور هم‌زمان در پایگاه‌داده حفظ شده‌اند
        qids = {unsign_quote_id(tokens[0]), unsign_quote_id(tokens[1])}
        self.assertEqual(RentalQuote.objects.filter(quote_id__in=qids, consumed=False).count(), 2)

        # تغییر قیمت و ارسال هم‌زمان دو POST برای ایجاد دو پیش‌فاکتور قطعی هم‌زمان در یک نشست
        self.car.daily_price = Decimal('6900000')
        self.car.save(update_fields=['daily_price'])
        today = timezone.localdate()
        flow_urls = [None, None]
        post_errors = [None, None]
        barrier2 = threading.Barrier(2, timeout=10)

        def post_confirm(idx, start_off, end_off, qt):
            close_old_connections()
            try:
                cli = self.client_class()
                cli.cookies['sessionid'] = session_cookie
                barrier2.wait()
                resp = cli.post(
                    req_url,
                    data={
                        'start_date': (today + timedelta(days=start_off)).isoformat(),
                        'end_date': (today + timedelta(days=end_off)).isoformat(),
                        'expected_daily_rate': '6200000',
                        'quote_token': qt,
                    },
                )
                flow_urls[idx] = resp.url
            except Exception as exc:
                post_errors[idx] = exc
            finally:
                connection.close()

        p1 = threading.Thread(target=post_confirm, args=(0, 2, 4, tokens[0]))
        p2 = threading.Thread(target=post_confirm, args=(1, 8, 11, tokens[1]))
        p1.start()
        p2.start()
        p1.join(timeout=20)
        p2.join(timeout=20)

        self.assertEqual(post_errors, [None, None])
        self.assertIn('qflow=', flow_urls[0])
        self.assertIn('qflow=', flow_urls[1])
        self.assertNotEqual(flow_urls[0], flow_urls[1])
        self.assertEqual(RentalQuote.objects.filter(kind='price_confirmation', consumed=False).count(), 2)


class V4HomepageAvailabilityConsistencyTests(TestCase):
    """V3-D: سازگاری کامل صفحه اصلی («خودروهای آماده تحویل امروز») با بازه [today, tomorrow)."""

    def setUp(self):
        self.cust = CustomUser.objects.create_user(
            username='v4_home_cust',
            email='v4_home@example.com',
            password='StrongPassword!123',
            phone_number='09127500001',
            role='CUSTOMER',
        )
        self.brand = CarBrand.objects.create(name='تویوتا', country='ژاپن')
        self.car = Car.objects.create(
            brand=self.brand,
            model_name='Corolla',
            year=2023,
            daily_price=Decimal('4700000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='اصفهان، میدان آزادی',
        )

    def _assert_car_ready_today(self, expected_ready: bool):
        today = timezone.localdate()
        tomorrow = today + timedelta(days=1)

        home_resp = self.client.get(reverse('core:home'))
        self.assertEqual(home_resp.status_code, 200)
        home_html = home_resp.content.decode('utf-8')
        car_link = reverse('fleet:car_detail', args=[self.car.pk])

        api_resp = self.client.get(
            reverse('rentals:check_availability'),
            {'car_id': self.car.pk, 'start_date': today.isoformat(), 'end_date': tomorrow.isoformat()},
        ).json()
        search_resp = self.client.get(
            reverse('fleet:car_list'),
            {'start_date': format_jalali_date(today), 'end_date': format_jalali_date(tomorrow)},
        ).content.decode('utf-8')

        if expected_ready:
            self.assertIn(car_link, home_html)
            self.assertEqual(home_resp.context['available_cars_count'], 1)
            self.assertEqual(home_resp.context['brands'][0].available_car_count, 1)
            self.assertTrue(api_resp['available'])
            self.assertIn(car_link, search_resp)
        else:
            self.assertNotIn(car_link, home_html)
            self.assertEqual(home_resp.context['available_cars_count'], 0)
            self.assertEqual(home_resp.context['brands'][0].available_car_count, 0)
            self.assertFalse(api_resp['available'])
            self.assertNotIn(car_link, search_resp)

    def test_v3_d_homepage_consistency_across_all_reservation_and_status_states(self):
        today = timezone.localdate()
        tomorrow = today + timedelta(days=1)

        # ۱. خودروی آزاد بدون قرارداد
        self._assert_car_ready_today(True)

        # ۲. درخواست PENDING معتبر با شروع امروز -> حذف از فهرست آماده تحویل امروز (بدون تغییر status فیزیکی)
        c_pending_today = RentalContract.objects.create(
            customer=self.cust,
            car=self.car,
            start_date=today,
            end_date=today + timedelta(days=2),
            status='PENDING',
        )
        self.car.refresh_from_db()
        self.assertEqual(self.car.status, 'AVAILABLE')
        self._assert_car_ready_today(False)

        # ۳. رد درخواست -> بازگشت به فهرست آماده تحویل امروز
        c_pending_today.status = 'REJECTED'
        c_pending_today.save(update_fields=['status', 'updated_at'])
        self._assert_car_ready_today(True)

        # ۴. درخواست PENDING آینده از فردا (هم‌مرز غیرمتداخل) -> همچنان آماده تحویل امروز
        c_pending_tomorrow = RentalContract.objects.create(
            customer=self.cust,
            car=self.car,
            start_date=tomorrow,
            end_date=tomorrow + timedelta(days=2),
            status='PENDING',
        )
        self._assert_car_ready_today(True)

        # ۵. لغو درخواست
        c_pending_tomorrow.status = 'CANCELLED'
        c_pending_tomorrow.save(update_fields=['status', 'updated_at'])
        self._assert_car_ready_today(True)

        # ۶. درخواست PENDING منقضی (شروع در گذشته) -> مسدودکننده نیست
        RentalContract.objects.create(
            customer=self.cust,
            car=self.car,
            start_date=today - timedelta(days=3),
            end_date=today - timedelta(days=1),
            status='PENDING',
        )
        self._assert_car_ready_today(True)

        # ۷. رزرو APPROVED آینده -> آماده تحویل امروز هست
        c_future_app = RentalContract.objects.create(
            customer=self.cust,
            car=self.car,
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=7),
            status='APPROVED',
        )
        self._assert_car_ready_today(True)
        c_future_app.status = 'CANCELLED'
        c_future_app.save(update_fields=['status', 'updated_at'])

        # ۸. قرارداد APPROVED جاری -> غیرآزاد
        c_cur_app = RentalContract.objects.create(
            customer=self.cust,
            car=self.car,
            start_date=today,
            end_date=today + timedelta(days=2),
            status='APPROVED',
        )
        self._assert_car_ready_today(False)

        # ۹. بازگشت واقعی (COMPLETED) -> بازگشت به آماده تحویل امروز
        c_cur_app.status = 'COMPLETED'
        c_cur_app.save(update_fields=['status', 'updated_at'])
        self._assert_car_ready_today(True)

        # ۱۰. قرارداد سررسیدگذشته بدون ثبت بازگشت -> غیرآزاد برای امروز
        c_overdue = RentalContract.objects.create(
            customer=self.cust,
            car=self.car,
            start_date=today - timedelta(days=3),
            end_date=today,
            status='APPROVED',
        )
        self._assert_car_ready_today(False)
        c_overdue.status = 'COMPLETED'
        c_overdue.save(update_fields=['status', 'updated_at'])
        self._assert_car_ready_today(True)

        # ۱۱. تعمیرگاه -> غیرآزاد
        self.car.status = 'MAINTENANCE'
        self.car.save(update_fields=['status', 'updated_at'])
        self._assert_car_ready_today(False)

        # ۱۲. اجاره دستی بدون تاریخ پایان مشخص -> غیرآزاد
        self.car.status = 'RENTED'
        self.car.save(update_fields=['status', 'updated_at'])
        self._assert_car_ready_today(False)

    def test_v3_d_homepage_no_n_plus_one_queries(self):
        for i in range(5):
            Car.objects.create(
                brand=self.brand,
                model_name=f'Model-{i}',
                year=2023,
                daily_price=Decimal('3000000'),
                capacity=5,
                status='AVAILABLE',
            )
        with self.assertNumQueries(6):
            # session + featured_cars + brands + total_cars + available_cars + total_rentals
            resp = self.client.get(reverse('core:home'))
        self.assertEqual(resp.status_code, 200)
