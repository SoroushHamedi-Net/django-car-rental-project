from datetime import timedelta
from decimal import Decimal
from io import StringIO
import re
import threading
import time

from django.contrib.admin.sites import AdminSite
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import close_old_connections, connection
from django.db.migrations.executor import MigrationExecutor
from django.test import Client, RequestFactory, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from core.models import NotificationLog
from fleet.admin import CarAdmin
from fleet.forms import CarForm
from fleet.models import Car, CarBrand
from rentals.models import MAX_PENDING_PER_USER, RentalContract
from rentals.quotes import _get_quotes_store, _save_quotes_store, unsign_quote_id


def _extract_hidden_value(html: str, name: str) -> str:
    m = re.search(rf'name="{re.escape(name)}"[^>]*value="([^"]*)"', html)
    if not m:
        m = re.search(rf'value="([^"]*)"[^>]*name="{re.escape(name)}"', html)
    return m.group(1) if m else ''


class V3Phase1StaleEditAndPriceIntegrityTests(TestCase):
    def setUp(self):
        self.manager1 = CustomUser.objects.create_user(
            username='v3_mgr1',
            email='v3_mgr1@example.com',
            password='StrongPassword!123',
            phone_number='09128100001',
            role='MANAGER',
            is_staff=True,
            is_superuser=True,
        )
        self.manager2 = CustomUser.objects.create_user(
            username='v3_mgr2',
            email='v3_mgr2@example.com',
            password='StrongPassword!123',
            phone_number='09128100002',
            role='MANAGER',
            is_staff=True,
            is_superuser=True,
        )
        self.customer1 = CustomUser.objects.create_user(
            username='v3_cust1',
            email='v3_cust1@example.com',
            password='StrongPassword!123',
            phone_number='09128100011',
            role='CUSTOMER',
        )
        self.customer2 = CustomUser.objects.create_user(
            username='v3_cust2',
            email='v3_cust2@example.com',
            password='StrongPassword!123',
            phone_number='09128100012',
            role='CUSTOMER',
        )
        self.brand = CarBrand.objects.create(name='مرسدس بنز', country='آلمان')
        self.car = Car.objects.create(
            brand=self.brand,
            model_name='C200',
            year=2022,
            daily_price=Decimal('9500000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='تهران، سعادت‌آباد',
        )
        self.car2 = Car.objects.create(
            brand=self.brand,
            model_name='E250',
            year=2023,
            daily_price=Decimal('12000000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='تبریز، ولیعصر',
        )

    # --- 5.1 / V2-1: Stale vehicle edit across two independent sessions ---
    def test_v2_1_stale_car_edit_two_independent_forms_does_not_revert_price(self):
        client_a = self.client_class()
        client_b = self.client_class()
        client_a.force_login(self.manager1)
        client_b.force_login(self.manager2)

        edit_url = reverse('fleet:car_update', args=[self.car.pk])
        html_a = client_a.get(edit_url).content.decode('utf-8')
        html_b = client_b.get(edit_url).content.decode('utf-8')

        ver_a = _extract_hidden_value(html_a, 'record_version')
        ver_b = _extract_hidden_value(html_b, 'record_version')
        self.assertEqual(ver_a, '1')
        self.assertEqual(ver_b, '1')

        # مدیر A نرخ روزانه را از ۹٬۵۰۰٬۰۰۰ به ۸٬۰۰۰٬۰۰۰ تغییر می‌دهد
        resp_a = client_a.post(
            edit_url,
            data={
                'record_version': ver_a,
                'brand': self.brand.pk,
                'model_name': 'C200',
                'year': 2022,
                'daily_price': '8000000',
                'capacity': 5,
                'status': 'AVAILABLE',
                'pickup_address': 'تهران، سعادت‌آباد',
                'features': '',
            },
        )
        self.assertEqual(resp_a.status_code, 302)
        self.car.refresh_from_db()
        self.assertEqual(self.car.daily_price, Decimal('8000000'))
        self.assertEqual(self.car.version, 2)

        # مدیر B با فرم قدیمی قصد تغییر ظرفیت به ۷ نفر را دارد اما نرخ فرم قدیمی هنوز ۹٬۵۰۰٬۰۰۰ است
        resp_b = client_b.post(
            edit_url,
            data={
                'record_version': ver_b,
                'brand': self.brand.pk,
                'model_name': 'C200',
                'year': 2022,
                'daily_price': '9500000',
                'capacity': 7,
                'status': 'AVAILABLE',
                'pickup_address': 'تهران، سعادت‌آباد',
                'features': '',
            },
        )
        self.assertEqual(resp_b.status_code, 200)
        self.car.refresh_from_db()
        self.assertEqual(self.car.daily_price, Decimal('8000000'))
        self.assertEqual(self.car.capacity, 5)
        self.assertEqual(self.car.version, 2)

        conflict_html = resp_b.content.decode('utf-8')
        self.assertIn('تعارض ویرایش هم‌زمان', conflict_html)
        self.assertIn('۸٬۰۰۰٬۰۰۰', conflict_html)
        self.assertIn('value="7"', conflict_html)  # مقدار واردشده مدیر B حفظ شده است
        new_ver_b = _extract_hidden_value(conflict_html, 'record_version')
        self.assertEqual(new_ver_b, '2')

        # ارسال مجدد بدون تیک تأیید تعارض نباید ثبت شود
        resp_b_no_confirm = client_b.post(
            edit_url,
            data={
                'record_version': new_ver_b,
                'conflict_pending': '1',
                'brand': self.brand.pk,
                'model_name': 'C200',
                'year': 2022,
                'daily_price': '8000000',
                'capacity': 7,
                'status': 'AVAILABLE',
                'pickup_address': 'تهران، سعادت‌آباد',
                'features': '',
            },
        )
        self.assertEqual(resp_b_no_confirm.status_code, 200)
        self.car.refresh_from_db()
        self.assertEqual(self.car.capacity, 5)

        # پس از بررسی نرخ جدید (۸٬۰۰۰٬۰۰۰) و تیک تأیید، تغییر ظرفیت با موفقیت ثبت می‌شود
        resp_b_ok = client_b.post(
            edit_url,
            data={
                'record_version': new_ver_b,
                'conflict_pending': '1',
                'confirm_conflict_overwrite': 'on',
                'brand': self.brand.pk,
                'model_name': 'C200',
                'year': 2022,
                'daily_price': '8000000',
                'capacity': 7,
                'status': 'AVAILABLE',
                'pickup_address': 'تهران، سعادت‌آباد',
                'features': '',
            },
        )
        self.assertEqual(resp_b_ok.status_code, 302)
        self.car.refresh_from_db()
        self.assertEqual(self.car.daily_price, Decimal('8000000'))
        self.assertEqual(self.car.capacity, 7)
        self.assertEqual(self.car.version, 3)

    def test_v2_1_stale_quick_status_change_and_admin_edit_rejected(self):
        client_a = self.client_class()
        client_b = self.client_class()
        client_a.force_login(self.manager1)
        client_b.force_login(self.manager2)

        list_html_b = client_b.get(reverse('fleet:manager_car_list')).content.decode('utf-8')
        stale_ver = _extract_hidden_value(list_html_b, 'record_version')
        self.assertEqual(stale_ver, '1')

        # مدیر A خودرو را ویرایش می‌کند (نسخه ۲ می‌شود)
        self.car.daily_price = Decimal('8500000')
        self.car.save(update_fields=['daily_price'])

        # تغییر سریع وضعیت با نسخه کهنه باید رد شود
        resp_quick = client_b.post(
            reverse('fleet:car_status_change', args=[self.car.pk]),
            data={'status': 'MAINTENANCE', 'record_version': stale_ver},
            follow=True,
        )
        self.assertEqual(resp_quick.status_code, 200)
        self.car.refresh_from_db()
        self.assertEqual(self.car.status, 'AVAILABLE')
        self.assertIn('تغییر کرده است', resp_quick.content.decode('utf-8'))

        # ویرایش از مسیر Django Admin با نسخه قدیمی نیز باید رد شود
        admin_url = reverse('admin:fleet_car_change', args=[self.car.pk])
        admin_html = client_a.get(admin_url).content.decode('utf-8')
        admin_ver = _extract_hidden_value(admin_html, 'record_version')
        self.assertEqual(admin_ver, '2')

        # تغییر هم‌زمان قبل از ارسال فرم ادمین
        self.car.daily_price = Decimal('7900000')
        self.car.save(update_fields=['daily_price'])

        admin_resp = client_a.post(
            admin_url,
            data={
                'record_version': admin_ver,
                'brand': self.brand.pk,
                'model_name': 'C200',
                'year': 2022,
                'daily_price': '9500000',
                'capacity': 5,
                'status': 'AVAILABLE',
                'pickup_address': 'تهران، سعادت‌آباد',
                'features': '',
            },
        )
        self.assertEqual(admin_resp.status_code, 200)
        self.car.refresh_from_db()
        self.assertEqual(self.car.daily_price, Decimal('7900000'))
        self.assertIn('تغییر کرده است', admin_resp.content.decode('utf-8'))

    # --- 5.2 / V2-2: Server-side quote integrity ---
    def test_v2_2_one_day_confirmation_rejected_when_dates_changed_to_three_days(self):
        today = timezone.localdate()
        start = today + timedelta(days=5)
        end_1day = start + timedelta(days=1)
        end_3days = start + timedelta(days=3)

        self.client.force_login(self.customer1)
        detail_url = reverse('fleet:car_detail', args=[self.car.pk])
        initial_html = self.client.get(detail_url).content.decode('utf-8')
        qt_initial = _extract_hidden_value(initial_html, 'quote_token')
        self.assertTrue(qt_initial)

        # نرخ خودرو تغییر می‌کند
        self.car.daily_price = Decimal('10000000')
        self.car.save(update_fields=['daily_price'])

        # مشتری درخواست ۱ روزه با نرخ قدیمی ۹٬۵۰۰٬۰۰۰ می‌فرستد -> وارد مرحله تأیید پیش‌فاکتور ۱ روزه می‌شود
        resp1 = self.client.post(
            reverse('rentals:create_request', args=[self.car.pk]),
            data={
                'start_date': start.isoformat(),
                'end_date': end_1day.isoformat(),
                'expected_daily_rate': '9500000',
                'quote_token': qt_initial,
            },
            follow=True,
        )
        self.assertEqual(resp1.status_code, 200)
        self.assertEqual(RentalContract.objects.count(), 0)
        html1 = resp1.content.decode('utf-8')
        qt_1day = _extract_hidden_value(html1, 'quote_token')
        self.assertIn('۱۰٬۰۰۰٬۰۰۰', html1)

        # سناریوی دقیق ممیزی: همراه کردن توکن تأیید ۱ روزه با بازه ۳ روزه!
        resp_tampered = self.client.post(
            reverse('rentals:create_request', args=[self.car.pk]),
            data={
                'start_date': start.isoformat(),
                'end_date': end_3days.isoformat(),
                'expected_daily_rate': '10000000',
                'quote_token': qt_1day,
                'price_change_pending': '1',
                'confirm_price_change': 'on',
            },
            follow=True,
        )
        self.assertEqual(resp_tampered.status_code, 200)
        self.assertEqual(RentalContract.objects.count(), 0)
        tampered_html = resp_tampered.content.decode('utf-8')
        self.assertIn('بازه زمانی انتخابی نسبت به پیش‌فاکتور قبلی تغییر کرده', tampered_html)
        self.assertIn('۳۰٬۰۰۰٬۰۰۰', tampered_html)
        qt_3days = _extract_hidden_value(tampered_html, 'quote_token')
        flow_3days_url = resp_tampered.redirect_chain[-1][0]
        self.assertNotEqual(qt_3days, qt_1day)

        # ارسال دوباره با توکن باطل‌شده ۱ روزه نیز نباید ثبت شود
        resp_replay = self.client.post(
            reverse('rentals:create_request', args=[self.car.pk]),
            data={
                'start_date': start.isoformat(),
                'end_date': end_1day.isoformat(),
                'expected_daily_rate': '10000000',
                'quote_token': qt_1day,
                'price_change_pending': '1',
                'confirm_price_change': 'on',
            },
        )
        self.assertEqual(resp_replay.status_code, 302)
        self.assertTrue(resp_replay.url.startswith(detail_url))
        self.assertEqual(RentalContract.objects.count(), 0)

        # تأیید پیش‌فاکتور معتبر ۳ روزه -> ایجاد قرارداد با مبلغ دقیق ۳۰٬۰۰۰٬۰۰۰ تومان
        fresh_3day_html = self.client.get(flow_3days_url).content.decode('utf-8')
        qt_3days_current = _extract_hidden_value(fresh_3day_html, 'quote_token')
        resp_ok = self.client.post(
            reverse('rentals:create_request', args=[self.car.pk]),
            data={
                'start_date': start.isoformat(),
                'end_date': end_3days.isoformat(),
                'expected_daily_rate': '10000000',
                'quote_token': qt_3days_current,
                'price_change_pending': '1',
                'confirm_price_change': 'on',
            },
        )
        self.assertEqual(resp_ok.status_code, 302)
        self.assertEqual(resp_ok.url, reverse('rentals:my_rentals'))
        self.assertEqual(RentalContract.objects.count(), 1)
        self.assertEqual(RentalContract.objects.first().total_price, Decimal('30000000'))

    def test_v2_2_refresh_preserves_confirmation_and_missing_quote_cannot_book_directly(self):
        today = timezone.localdate()
        start = today + timedelta(days=4)
        end = start + timedelta(days=2)

        self.client.force_login(self.customer1)
        detail_url = reverse('fleet:car_detail', args=[self.car.pk])

        # ارسال بدون quote_token و بدون expected_daily_rate نباید مستقیم ثبت کند
        direct_resp = self.client.post(
            reverse('rentals:create_request', args=[self.car.pk]),
            data={'start_date': start.isoformat(), 'end_date': end.isoformat()},
        )
        self.assertEqual(direct_resp.status_code, 302)
        self.assertTrue(direct_resp.url.startswith(f'{detail_url}?qflow='))
        self.assertEqual(RentalContract.objects.count(), 0)

        # Refresh (بازآوری پیاپی صفحه) باید باکس تأیید پیش‌فاکتور و مبلغ کل را حفظ کند
        # و در عین حال ناوبری عادی به آدرس بدون qflow نباید پیش‌فاکتور تب دیگر را بازیابی کند
        plain_html = self.client.get(detail_url).content.decode('utf-8')
        self.assertNotIn('id="price-change-confirm-box"', plain_html)
        html_r1 = self.client.get(direct_resp.url).content.decode('utf-8')
        html_r2 = self.client.get(direct_resp.url).content.decode('utf-8')
        self.assertIn('id="price-change-confirm-box"', html_r1)
        self.assertIn('id="price-change-confirm-box"', html_r2)
        self.assertIn('۱۹٬۰۰۰٬۰۰۰', html_r2)

        # اگر نرخ برای بار دوم تغییر کند، پیش‌فاکتور قبلی نیز نباید قابل ثبت باشد
        qt_before = _extract_hidden_value(html_r2, 'quote_token')
        self.car.daily_price = Decimal('11000000')
        self.car.save(update_fields=['daily_price'])

        resp_second_change = self.client.post(
            reverse('rentals:create_request', args=[self.car.pk]),
            data={
                'start_date': start.isoformat(),
                'end_date': end.isoformat(),
                'expected_daily_rate': '9500000',
                'quote_token': qt_before,
                'price_change_pending': '1',
                'confirm_price_change': 'on',
            },
            follow=True,
        )
        self.assertEqual(RentalContract.objects.count(), 0)
        self.assertIn('۲۲٬۰۰۰٬۰۰۰', resp_second_change.content.decode('utf-8'))

    def test_v2_2_multiple_tabs_expired_and_cross_user_quotes_isolated(self):
        today = timezone.localdate()
        start = today + timedelta(days=7)
        end = start + timedelta(days=2)

        self.client.force_login(self.customer1)
        # باز کردن هم‌زمان دو تب روی دو خودروی مختلف در یک نشست
        tab1_html = self.client.get(reverse('fleet:car_detail', args=[self.car.pk])).content.decode('utf-8')
        tab2_html = self.client.get(reverse('fleet:car_detail', args=[self.car2.pk])).content.decode('utf-8')
        qt_car1 = _extract_hidden_value(tab1_html, 'quote_token')
        qt_car2 = _extract_hidden_value(tab2_html, 'quote_token')

        # ارسال توکن خودرو ۱ برای خودرو ۲ باید رد شود
        cross_car_resp = self.client.post(
            reverse('rentals:create_request', args=[self.car2.pk]),
            data={
                'start_date': start.isoformat(),
                'end_date': end.isoformat(),
                'expected_daily_rate': '12000000',
                'quote_token': qt_car1,
            },
        )
        self.assertEqual(cross_car_resp.status_code, 302)
        self.assertTrue(cross_car_resp.url.startswith(f"{reverse('fleet:car_detail', args=[self.car2.pk])}?qflow="))
        self.assertEqual(RentalContract.objects.count(), 0)

        # اما توکن اصلی خودرو ۱ همچنان معتبر و سالم است
        ok_tab1 = self.client.post(
            reverse('rentals:create_request', args=[self.car.pk]),
            data={
                'start_date': start.isoformat(),
                'end_date': end.isoformat(),
                'expected_daily_rate': '9500000',
                'quote_token': qt_car1,
            },
        )
        self.assertEqual(ok_tab1.status_code, 302)
        self.assertEqual(ok_tab1.url, reverse('rentals:my_rentals'))
        self.assertEqual(RentalContract.objects.count(), 1)

        # انقضای پیش‌فاکتور تب ۲ در سشن -> عدم ثبت قرارداد
        session = self.client.session
        qid2 = unsign_quote_id(qt_car2)
        store = _get_quotes_store(session)
        store[qid2]['expires_at'] = time.time() - 10
        _save_quotes_store(session, store)
        session.save()

        expired_resp = self.client.post(
            reverse('rentals:create_request', args=[self.car2.pk]),
            data={
                'start_date': start.isoformat(),
                'end_date': end.isoformat(),
                'expected_daily_rate': '12000000',
                'quote_token': qt_car2,
            },
        )
        self.assertEqual(expired_resp.status_code, 302)
        self.assertTrue(expired_resp.url.startswith(f"{reverse('fleet:car_detail', args=[self.car2.pk])}?qflow="))
        self.assertEqual(RentalContract.objects.count(), 1)

        # استفاده از توکن کاربر ۱ در نشست کاربر ۲ نیز رد می‌شود
        client2 = self.client_class()
        client2.force_login(self.customer2)
        cross_user_resp = client2.post(
            reverse('rentals:create_request', args=[self.car2.pk]),
            data={
                'start_date': start.isoformat(),
                'end_date': end.isoformat(),
                'expected_daily_rate': '12000000',
                'quote_token': qt_car2,
            },
        )
        self.assertEqual(cross_user_resp.status_code, 302)
        self.assertEqual(RentalContract.objects.count(), 1)

    # --- 5.5 / V2-5: Direct ORM creation enforces pending quota ---
    def test_v2_5_direct_orm_create_and_save_enforces_pending_quota_and_allows_expired_pending(self):
        today = timezone.localdate()
        extra_cars = [
            Car.objects.create(
                brand=self.brand,
                model_name=f'ORMQuota-{i}',
                year=2022,
                daily_price=Decimal('2000000'),
                capacity=4,
            )
            for i in range(MAX_PENDING_PER_USER + 2)
        ]

        # ۳ درخواست معلق معتبر از مسیر مستقیم ORM
        for i in range(MAX_PENDING_PER_USER):
            RentalContract.objects.create(
                customer=self.customer1,
                car=extra_cars[i],
                start_date=today + timedelta(days=5 + i),
                end_date=today + timedelta(days=7 + i),
                status='PENDING',
            )

        # ۴امین درخواست مستقیم ORM با create یا save باید با ValidationError متوقف شود
        with self.assertRaises(ValidationError):
            RentalContract.objects.create(
                customer=self.customer1,
                car=extra_cars[3],
                start_date=today + timedelta(days=15),
                end_date=today + timedelta(days=17),
                status='PENDING',
            )
        with self.assertRaises(ValidationError):
            c4 = RentalContract(
                customer=self.customer1,
                car=extra_cars[3],
                start_date=today + timedelta(days=15),
                end_date=today + timedelta(days=17),
                status='PENDING',
            )
            c4.save()

        # درخواست معلق منقضی‌شده (تاریخی) نباید سهمیه مصرف کند یا مسدود شود
        expired = RentalContract.objects.create(
            customer=self.customer1,
            car=extra_cars[4],
            start_date=today - timedelta(days=3),
            end_date=today - timedelta(days=1),
            status='PENDING',
        )
        self.assertEqual(expired.status, 'PENDING')
        self.assertEqual(RentalContract.objects.pending_count_for_customer(self.customer1), MAX_PENDING_PER_USER)

        # بازگرداندن یک قرارداد لغوشده به PENDING فعال با سهمیه پر نیز باید رد شود
        cancelled = RentalContract.objects.create(
            customer=self.customer1,
            car=extra_cars[4],
            start_date=today + timedelta(days=20),
            end_date=today + timedelta(days=22),
            status='CANCELLED',
        )
        cancelled.status = 'PENDING'
        with self.assertRaises(ValidationError):
            cancelled.save(update_fields=['status'])

    # --- 5.6 / V2-6: Historical overlap reporting in precheck_legacy_data ---
    def test_v2_6_precheck_legacy_data_distinguishes_expired_pending_from_active_conflicts(self):
        today = timezone.localdate()
        # سناریوی ممیزی: یک PENDING منقضی (شروع ۲ روز پیش، پایان ۲ روز بعد) + یک درخواست معتبر جدید از امروز
        RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today - timedelta(days=2),
            end_date=today + timedelta(days=2),
            status='PENDING',
        )
        RentalContract.objects.create(
            customer=self.customer2,
            car=self.car,
            start_date=today,
            end_date=today + timedelta(days=3),
            status='PENDING',
        )

        out = StringIO()
        call_command('precheck_legacy_data', stdout=out)
        report = out.getvalue()
        self.assertIn('[OK] هیچ هم‌پوشانی فعالی در قراردادهای active_holds یافت نشد', report)
        self.assertIn('هم‌پوشانی تاریخی شامل درخواست‌های PENDING منقضی‌شده', report)
        self.assertIn('هیچ رکوردی تغییر یا حذف نشد.', report)

        # اگر دو قرارداد active_holds روی یک خودرو تداخل واقعی داشته باشند، گزارش می‌شود
        RentalContract.objects.create(
            customer=self.customer1,
            car=self.car2,
            start_date=today + timedelta(days=4),
            end_date=today + timedelta(days=8),
            status='PENDING',
        )
        RentalContract.objects.create(
            customer=self.customer2,
            car=self.car2,
            start_date=today + timedelta(days=6),
            end_date=today + timedelta(days=10),
            status='PENDING',
        )
        out2 = StringIO()
        call_command('precheck_legacy_data', stdout=out2)
        report2 = out2.getvalue()
        self.assertIn('تداخل بازه فعال بین قراردادهای معتبر active_holds (1 جفت)', report2)


class V3Phase1NotificationMigrationTests(TransactionTestCase):
    """
    5.3 / V2-3: آزمایش مهاجرت اصلاحی اعلان‌های تاریخی روی حالات واقعی پیش از V2 و پس از V2.
    """

    def test_v2_3_corrective_migration_from_v2_and_pre_v2_states(self):
        self.assertEqual(connection.vendor, 'postgresql')
        user = CustomUser.objects.create_user(
            username='mig_notif_user',
            email='mig_notif@example.com',
            phone_number='09128800001',
            password='StrongPassword!123',
        )
        # 1) شبیه‌سازی وضعیت پس از مهاجرت V2 (core/0003) که پیامک تاریخی به اشتباه SENT شده بود
        sms_wrong_sent = NotificationLog.objects.create(
            recipient=user,
            channel='SMS',
            status='SENT',
            event_key='',
            subject='OTP',
            message='کد تأیید شماره همراه: 654321',
            is_sent=True,
        )
        # 2) ایمیل قدیمی بدون event_key و بدون متن پوشانده‌شده V2 (مبهم، ممکن است console بوده باشد)
        email_ambiguous = NotificationLog.objects.create(
            recipient=user,
            channel='EMAIL',
            status='SENT',
            event_key='',
            subject='تأیید ایمیل',
            message='لینک: /accounts/verify-email/<redacted>/ برای تایید',
            is_sent=True,
        )
        # 3) ایمیل دارای event_key معتبر V2 که واقعاً ارسال شده بود
        email_confirmed_v2 = NotificationLog.objects.create(
            recipient=user,
            channel='EMAIL',
            status='SENT',
            event_key='rental:999:approved:EMAIL',
            subject='تایید قرارداد',
            message='قرارداد شما تایید شد.',
            is_sent=True,
        )
        # 4) ایمیل نمونه نمایشی
        email_demo = NotificationLog.objects.create(
            recipient=user,
            channel='EMAIL',
            status='SENT',
            event_key='',
            subject='نمونه',
            message='نمونه اعلان ایمیل (محیط نمایشی).',
            is_sent=True,
        )

        # اجرای تابع مهاجرت core/0004 (و آزمون مهاجرت واقعی با MigrationExecutor) و بازگشت به آخرین مهاجرت
        executor = MigrationExecutor(connection)
        leaf_targets = executor.loader.graph.leaf_nodes()
        try:
            executor.migrate([('core', '0003_alter_notificationlog_status')])
            executor = MigrationExecutor(connection)
            executor.migrate([('core', '0004_fix_historical_notification_status')])
        finally:
            executor = MigrationExecutor(connection)
            executor.migrate(leaf_targets)

        sms_wrong_sent.refresh_from_db()
        email_ambiguous.refresh_from_db()
        email_confirmed_v2.refresh_from_db()
        email_demo.refresh_from_db()

        self.assertEqual(sms_wrong_sent.status, 'SIMULATED')
        self.assertFalse(sms_wrong_sent.is_sent)
        self.assertNotIn('654321', sms_wrong_sent.message)
        self.assertIn('******', sms_wrong_sent.message)

        self.assertEqual(email_ambiguous.status, 'UNKNOWN')
        self.assertFalse(email_ambiguous.is_sent)
        self.assertIn('/accounts/verify-email/<redacted>/', email_ambiguous.message)

        self.assertEqual(email_confirmed_v2.status, 'SENT')
        self.assertTrue(email_confirmed_v2.is_sent)

        self.assertEqual(email_demo.status, 'SIMULATED')
        self.assertFalse(email_demo.is_sent)

        # کوئری‌ست sent() و simulated() و unknown() باید دقیق و سازگار باشند
        self.assertEqual(NotificationLog.objects.sent().count(), 1)
        self.assertEqual(NotificationLog.objects.sent().first().pk, email_confirmed_v2.pk)
        self.assertEqual(NotificationLog.objects.simulated().count(), 2)
        self.assertEqual(NotificationLog.objects.unknown().count(), 1)


class V3Phase1ConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.assertEqual(connection.vendor, 'postgresql')
        self.brand = CarBrand.objects.create(name='تویوتا', country='ژاپن')
        self.customer = CustomUser.objects.create_user(
            username='v3_conc_cust',
            email='v3_conc@example.com',
            phone_number='09128900001',
            password='StrongPassword!123',
            role='CUSTOMER',
        )
        self.cars = [
            Car.objects.create(
                brand=self.brand,
                model_name=f'V3Conc-{i}',
                year=2023,
                daily_price=Decimal('9500000'),
                capacity=5,
                status='AVAILABLE',
                pickup_address='تهران',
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

    def test_v2_1_concurrent_car_form_edits_single_winner_no_server_error(self):
        car = self.cars[0]
        snap1 = Car.objects.get(pk=car.pk)
        snap2 = Car.objects.get(pk=car.pk)

        def edit_price():
            form = CarForm(
                data={
                    'record_version': snap1.version,
                    'brand': self.brand.pk,
                    'model_name': snap1.model_name,
                    'year': snap1.year,
                    'daily_price': '8000000',
                    'capacity': 5,
                    'status': 'AVAILABLE',
                    'pickup_address': 'تهران',
                },
                instance=snap1,
                require_version=True,
            )
            if not form.is_valid():
                raise ValidationError(form.errors)
            return form.save()

        def edit_capacity():
            form = CarForm(
                data={
                    'record_version': snap2.version,
                    'brand': self.brand.pk,
                    'model_name': snap2.model_name,
                    'year': snap2.year,
                    'daily_price': '9500000',
                    'capacity': 7,
                    'status': 'AVAILABLE',
                    'pickup_address': 'تهران',
                },
                instance=snap2,
                require_version=True,
            )
            if not form.is_valid():
                raise ValidationError(form.errors)
            return form.save()

        results, errors = self._run_two_threads(edit_price, edit_capacity)
        ok_count = sum(1 for r in results if r is not None)
        err_count = sum(1 for e in errors if isinstance(e, ValidationError))
        self.assertEqual(ok_count, 1, f'results={results}, errors={errors}')
        self.assertEqual(err_count, 1, f'results={results}, errors={errors}')
        car.refresh_from_db()
        self.assertEqual(car.version, 2)
        if results[0] is not None:
            self.assertEqual(car.daily_price, Decimal('8000000'))
            self.assertEqual(car.capacity, 5)
        else:
            self.assertEqual(car.capacity, 7)

    def test_v2_5_concurrent_direct_orm_create_respects_quota_of_three(self):
        today = timezone.localdate()
        for i in range(MAX_PENDING_PER_USER - 1):
            RentalContract.objects.create(
                customer=self.customer,
                car=self.cars[i],
                start_date=today + timedelta(days=3 + i),
                end_date=today + timedelta(days=5 + i),
                status='PENDING',
            )

        def create_direct(car_idx):
            return RentalContract.objects.create(
                customer=self.customer,
                car=self.cars[car_idx],
                start_date=today + timedelta(days=15 + car_idx),
                end_date=today + timedelta(days=17 + car_idx),
                status='PENDING',
            )

        results, errors = self._run_two_threads(
            lambda: create_direct(2),
            lambda: create_direct(3),
        )
        ok_count = sum(1 for r in results if r is not None)
        err_count = sum(1 for e in errors if isinstance(e, ValidationError))
        self.assertEqual(ok_count, 1, f'results={results}, errors={errors}')
        self.assertEqual(err_count, 1, f'results={results}, errors={errors}')
        self.assertEqual(RentalContract.objects.pending_count_for_customer(self.customer), MAX_PENDING_PER_USER)
