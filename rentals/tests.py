from datetime import timedelta
from django.contrib.auth.models import Group
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.sessions.middleware import SessionMiddleware
from django.core import mail
from django.core.exceptions import ValidationError
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone
from accounts.models import CustomUser
from accounts.permissions import MANAGERS_GROUP_NAME
from core.models import NotificationLog
from fleet.models import CarBrand, Car
from .forms import RentalRequestForm
from .models import (
    MAX_ADVANCE_DAYS,
    MAX_PENDING_PER_USER,
    MAX_RENTAL_DAYS,
    RentalContract,
)
from .views import create_rental_request_view, manager_contract_review_view


class RentalWorkflowTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.manager = CustomUser.objects.create_user(
            username='rental_mgr',
            password='Password123!',
            phone_number='09122000001',
            role='MANAGER',
        )
        self.customer1 = CustomUser.objects.create_user(
            username='rental_cust1',
            password='Password123!',
            phone_number='09122000002',
            role='CUSTOMER',
        )
        self.customer2 = CustomUser.objects.create_user(
            username='rental_cust2',
            password='Password123!',
            phone_number='09122000003',
            role='CUSTOMER',
        )
        self.brand = CarBrand.objects.create(name='هیوندای', country='کره جنوبی')
        self.car = Car.objects.create(
            brand=self.brand,
            model_name='Sonata',
            year=2020,
            daily_price=3000000,
            capacity=5,
            status='AVAILABLE',
        )

    def test_contract_price_calculation_and_overlap_validation(self):
        today = timezone.localdate()
        c1 = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=5),
            status='APPROVED',
        )
        self.assertTrue(c1.contract_code.startswith('CR-'))
        self.assertEqual(c1.total_days, 3)
        self.assertEqual(c1.total_price, 9000000)

        # بازه هم‌پوشان باید خطای اعتبارسنجی بدهد
        overlapping = RentalContract(
            customer=self.customer2,
            car=self.car,
            start_date=today + timedelta(days=4),
            end_date=today + timedelta(days=7),
        )
        with self.assertRaises(ValidationError):
            overlapping.full_clean()

        # تحویل و عودت هم‌روز در مرز (شروع جدید == پایان قبلی) باید مجاز باشد
        back_to_back = RentalContract(
            customer=self.customer2,
            car=self.car,
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=7),
        )
        back_to_back.full_clean()

    def test_create_rental_request_renders_overlap_non_field_error(self):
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
        )
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(resp.url.startswith(f"{reverse('fleet:car_detail', args=[self.car.pk])}?qflow="))
        follow_resp = self.client.get(resp.url)
        self.assertEqual(follow_resp.status_code, 200)
        self.assertIn(
            'این خودرو در بازه زمانی انتخابی قبلاً رزرو شده است',
            follow_resp.content.decode('utf-8'),
        )

    def test_future_approval_keeps_car_available_while_active_approval_marks_rented(self):
        today = timezone.localdate()
        future_contract = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today + timedelta(days=10),
            end_date=today + timedelta(days=12),
            status='PENDING',
        )
        self.client.force_login(self.manager)
        self.client.post(
            reverse('rentals:manager_contract_review', args=[future_contract.pk]),
            data={'status': 'APPROVED', 'manager_note': 'تایید برای آینده'},
        )
        future_contract.refresh_from_db()
        self.car.refresh_from_db()
        self.assertEqual(future_contract.status, 'APPROVED')
        self.assertEqual(self.car.status, 'AVAILABLE')

        # قرارداد فعال از امروز تا ۲ روز دیگر باید وضعیت خودرو را RENTED کند
        active_contract = RentalContract.objects.create(
            customer=self.customer2,
            car=self.car,
            start_date=today,
            end_date=today + timedelta(days=2),
            status='PENDING',
        )
        self.client.post(
            reverse('rentals:manager_contract_review', args=[active_contract.pk]),
            data={'status': 'APPROVED', 'manager_note': 'تحویل امروز'},
        )
        self.car.refresh_from_db()
        self.assertEqual(self.car.status, 'RENTED')

    def test_cancel_rental_requires_post_enforces_deadline_and_releases_car(self):
        today = timezone.localdate()
        # قرارداد شروع‌شده قابل لغو نیست
        started = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today,
            end_date=today + timedelta(days=3),
            status='APPROVED',
        )
        self.car.status = 'RENTED'
        self.car.save()

        self.client.force_login(self.customer1)
        self.assertEqual(
            self.client.get(reverse('rentals:cancel_request', args=[started.pk])).status_code,
            405,
        )
        self.client.post(reverse('rentals:cancel_request', args=[started.pk]))
        started.refresh_from_db()
        self.assertEqual(started.status, 'APPROVED')

        # لغو قرارداد آینده‌ای نباید باعث خطا شود و خودرو پس از ثبت بازگشت واقعی آزاد می‌شود
        future = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=7),
            status='APPROVED',
        )
        self.client.force_login(self.manager)
        self.client.post(
            reverse('rentals:complete_rental', args=[started.pk]),
            data={'car_status': 'AVAILABLE', 'manager_note': 'بازگشت واقعی'},
        )
        self.client.force_login(self.customer1)

        self.client.post(reverse('rentals:cancel_request', args=[future.pk]))
        future.refresh_from_db()
        self.car.refresh_from_db()
        self.assertEqual(future.status, 'CANCELLED')
        self.assertEqual(self.car.status, 'AVAILABLE')

    def test_manager_cannot_re_review_finalized_contract(self):
        today = timezone.localdate()
        cancelled = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today + timedelta(days=3),
            end_date=today + timedelta(days=5),
            status='CANCELLED',
        )
        self.client.force_login(self.manager)
        resp = self.client.post(
            reverse('rentals:manager_contract_review', args=[cancelled.pk]),
            data={'status': 'APPROVED', 'manager_note': 'تلاش مجدد'},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.url, reverse('rentals:manager_contract_review', args=[cancelled.pk]))
        cancelled.refresh_from_db()
        self.assertEqual(cancelled.status, 'CANCELLED')

    def test_rental_duration_and_advance_booking_limits_enforced(self):
        today = timezone.localdate()
        # بیش از ۳۰ روز باید هم در مدل و هم در فرم رد شود
        too_long_form = RentalRequestForm(
            data={
                'start_date': (today + timedelta(days=1)).isoformat(),
                'end_date': (today + timedelta(days=MAX_RENTAL_DAYS + 2)).isoformat(),
            },
            car=self.car,
            user=self.customer1,
        )
        self.assertFalse(too_long_form.is_valid())
        self.assertIn('end_date', too_long_form.errors)

        too_long_model = RentalContract(
            customer=self.customer1,
            car=self.car,
            start_date=today + timedelta(days=1),
            end_date=today + timedelta(days=MAX_RENTAL_DAYS + 2),
        )
        with self.assertRaises(ValidationError):
            too_long_model.full_clean()

        # رزرو دورتر از ۱۸۰ روز باید رد شود
        too_far_form = RentalRequestForm(
            data={
                'start_date': (today + timedelta(days=MAX_ADVANCE_DAYS + 1)).isoformat(),
                'end_date': (today + timedelta(days=MAX_ADVANCE_DAYS + 3)).isoformat(),
            },
            car=self.car,
            user=self.customer1,
        )
        self.assertFalse(too_far_form.is_valid())
        self.assertIn('start_date', too_far_form.errors)

        too_far_model = RentalContract(
            customer=self.customer1,
            car=self.car,
            start_date=today + timedelta(days=MAX_ADVANCE_DAYS + 1),
            end_date=today + timedelta(days=MAX_ADVANCE_DAYS + 3),
        )
        with self.assertRaises(ValidationError):
            too_far_model.full_clean()

    def test_max_pending_requests_per_user_enforced(self):
        today = timezone.localdate()
        for i in range(MAX_PENDING_PER_USER):
            other_car = Car.objects.create(
                brand=self.brand,
                model_name=f'Elantra-{i}',
                year=2021,
                daily_price=2500000,
                capacity=5,
                status='AVAILABLE',
            )
            RentalContract.objects.create(
                customer=self.customer1,
                car=other_car,
                start_date=today + timedelta(days=i + 1),
                end_date=today + timedelta(days=i + 3),
                status='PENDING',
            )

        form = RentalRequestForm(
            data={
                'start_date': (today + timedelta(days=10)).isoformat(),
                'end_date': (today + timedelta(days=12)).isoformat(),
            },
            car=self.car,
            user=self.customer1,
        )
        self.assertFalse(form.is_valid())
        self.assertTrue(form.non_field_errors())

    def test_contract_save_has_no_car_status_or_price_side_effects_and_explicit_sync_works(self):
        """
        تغییر رفتار عمدی (#19): save() قرارداد دیگر وضعیت خودرو را به‌صورت خودکار تغییر نمی‌دهد
        و ویرایش یادداشت نرخ تاریخی را بازنویسی نمی‌کند؛ همگام‌سازی صریح همچنان در دسترس است.
        """
        today = timezone.localdate()
        original_price = self.car.daily_price
        contract = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today,
            end_date=today + timedelta(days=2),
            status='APPROVED',
        )
        self.car.refresh_from_db()
        self.assertEqual(self.car.status, 'AVAILABLE')
        self.assertEqual(self.car.effective_status, 'RENTED')

        # تغییر قیمت خودرو و ویرایش یادداشت قرارداد نباید نرخ تاریخی را تغییر دهد
        self.car.daily_price = original_price + 1000000
        self.car.save(update_fields=['daily_price'])
        contract.manager_note = 'یادداشت جدید بدون تغییر نرخ'
        contract.save()
        contract.refresh_from_db()
        self.assertEqual(contract.daily_rate_snapshot, original_price)
        self.assertEqual(contract.total_price, original_price * 2)

        # همگام‌سازی صریح وضعیت خودرو همچنان کار می‌کند
        RentalContract.sync_car_status(self.car)
        self.car.refresh_from_db()
        self.assertEqual(self.car.status, 'RENTED')

    def test_cannot_approve_past_start_pending_contract_and_form_stays_pending(self):
        today = timezone.localdate()
        past_pending = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today - timedelta(days=2),
            end_date=today + timedelta(days=2),
            status='PENDING',
        )

        # اعتبارسنجی مدل باید تایید قرارداد با تاریخ شروع گذشته را رد کند
        past_pending.status = 'APPROVED'
        with self.assertRaises(ValidationError):
            past_pending.clean()
        past_pending.refresh_from_db()

        # در نمای بررسی مدیر هم پس از خطای اعتبارسنجی، وضعیت باید همچنان PENDING نمایش داده شود
        request = self.factory.post(
            reverse('rentals:manager_contract_review', args=[past_pending.pk]),
            data={'status': 'APPROVED', 'manager_note': 'تلاش برای تایید'},
        )
        SessionMiddleware(lambda r: None).process_request(request)
        request.session.save()
        MessageMiddleware(lambda r: None).process_request(request)
        request.user = self.manager

        resp = manager_contract_review_view(request, pk=past_pending.pk)
        self.assertEqual(resp.status_code, 200)
        past_pending.refresh_from_db()
        self.assertEqual(past_pending.status, 'PENDING')
        html = resp.content.decode('utf-8')
        self.assertIn('id="decision-form"', html)

    def test_complete_rental_workflow_sets_completed_and_target_car_status(self):
        today = timezone.localdate()
        active = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today,
            end_date=today + timedelta(days=2),
            status='APPROVED',
        )
        self.car.refresh_from_db()
        self.assertEqual(self.car.effective_status, 'RENTED')

        self.client.force_login(self.manager)
        complete_url = reverse('rentals:complete_rental', args=[active.pk])
        self.assertEqual(self.client.get(complete_url).status_code, 405)

        # بازگشت با ارجاع به تعمیرگاه
        resp_maint = self.client.post(
            complete_url,
            data={'car_status': 'MAINTENANCE', 'manager_note': 'نیاز به تعویض لنت'},
        )
        self.assertEqual(resp_maint.status_code, 302)
        active.refresh_from_db()
        self.car.refresh_from_db()
        self.assertEqual(active.status, 'COMPLETED')
        self.assertEqual(self.car.status, 'MAINTENANCE')
        self.assertIn('نیاز به تعویض لنت', active.manager_note)

        # قرارداد غیرفعال دیگر نمی‌تواند دوباره COMPLETED شود
        pending = RentalContract.objects.create(
            customer=self.customer2,
            car=self.car,
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=7),
            status='PENDING',
        )
        resp_pending = self.client.post(
            reverse('rentals:complete_rental', args=[pending.pk]),
            data={'car_status': 'AVAILABLE'},
        )
        self.assertEqual(resp_pending.status_code, 302)
        pending.refresh_from_db()
        self.assertEqual(pending.status, 'PENDING')

        # بازگشت سالم خودرو به ناوگان
        self.car.status = 'AVAILABLE'
        self.car.save()
        active2 = RentalContract.objects.create(
            customer=self.customer2,
            car=self.car,
            start_date=today,
            end_date=today + timedelta(days=1),
            status='APPROVED',
        )
        resp_avail = self.client.post(
            reverse('rentals:complete_rental', args=[active2.pk]),
            data={'car_status': 'AVAILABLE', 'manager_note': 'خودرو کاملاً سالم تحویل شد'},
        )
        self.assertEqual(resp_avail.status_code, 302)
        active2.refresh_from_db()
        self.car.refresh_from_db()
        self.assertEqual(active2.status, 'COMPLETED')
        self.assertEqual(self.car.status, 'AVAILABLE')


class RentalPhase3ManagerAndLoggingTests(TestCase):
    def setUp(self):
        self.manager = CustomUser.objects.create_user(
            username='p3_rental_mgr',
            password='Password123!',
            phone_number='09124000001',
            role='MANAGER',
        )
        self.customer1 = CustomUser.objects.create_user(
            username='p3_rental_c1',
            password='Password123!',
            phone_number='09124000002',
            role='CUSTOMER',
        )
        self.customer2 = CustomUser.objects.create_user(
            username='p3_rental_c2',
            password='Password123!',
            phone_number='09124000003',
            role='CUSTOMER',
        )
        self.brand = CarBrand.objects.create(name='کیا', country='کره جنوبی')
        self.car = Car.objects.create(
            brand=self.brand,
            model_name='Sportage',
            year=2021,
            daily_price=4500000,
            capacity=5,
            status='AVAILABLE',
        )

    def test_rental_contract_manager_methods(self):
        today = timezone.localdate()
        c_pending = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=4),
            status='PENDING',
        )
        c_approved = RentalContract.objects.create(
            customer=self.customer2,
            car=self.car,
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=7),
            status='APPROVED',
        )
        c_past_approved = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today,
            end_date=today + timedelta(days=1),
            status='APPROVED',
        )
        c_completed = RentalContract.objects.create(
            customer=self.customer2,
            car=self.car,
            start_date=today - timedelta(days=5),
            end_date=today - timedelta(days=3),
            status='COMPLETED',
        )

        self.assertEqual(RentalContract.objects.pending().count(), 1)
        self.assertEqual(RentalContract.objects.approved().count(), 2)
        self.assertEqual(RentalContract.objects.completed().count(), 1)
        self.assertEqual(RentalContract.objects.active_holds().count(), 3)
        self.assertEqual(RentalContract.objects.pending_count_for_customer(self.customer1), 1)
        self.assertCountEqual(
            list(RentalContract.objects.cancellable()),
            [c_pending, c_approved],
        )
        self.assertTrue(
            RentalContract.objects.overlapping(
                self.car, today + timedelta(days=3), today + timedelta(days=5)
            ).exists()
        )
        self.assertNotIn(c_completed, RentalContract.objects.active_holds())
        self.assertNotIn(c_past_approved, RentalContract.objects.cancellable())

    def test_rental_logging_and_unauthorized_cancellation_403(self):
        today = timezone.localdate()
        self.client.force_login(self.customer1)

        import re as std_re
        detail_html = self.client.get(reverse('fleet:car_detail', args=[self.car.pk])).content.decode('utf-8')
        qt_match = std_re.search(r'name="quote_token"\s+value="([^"]+)"', detail_html)
        self.assertIsNotNone(qt_match)

        with self.assertLogs('rentals', level='INFO') as cm_create:
            resp = self.client.post(
                reverse('rentals:create_request', args=[self.car.pk]),
                data={
                    'start_date': (today + timedelta(days=2)).isoformat(),
                    'end_date': (today + timedelta(days=4)).isoformat(),
                    'expected_daily_rate': str(int(self.car.daily_price)),
                    'quote_token': qt_match.group(1),
                },
            )
        self.assertEqual(resp.status_code, 302)
        self.assertIn('Rental request created', '\n'.join(cm_create.output))

        contract = RentalContract.objects.for_customer(self.customer1).first()

        # درخواست متداخل باید در لاگ WARNING ثبت شود (با RequestFactory برای جلوگیری از باگ Python 3.14)
        overlap_req = RequestFactory().post(
            reverse('rentals:create_request', args=[self.car.pk]),
            data={
                'start_date': (today + timedelta(days=3)).isoformat(),
                'end_date': (today + timedelta(days=5)).isoformat(),
            },
        )
        SessionMiddleware(lambda r: None).process_request(overlap_req)
        overlap_req.session.save()
        MessageMiddleware(lambda r: None).process_request(overlap_req)
        overlap_req.user = self.customer2

        with self.assertLogs('rentals', level='WARNING') as cm_overlap:
            overlap_resp = create_rental_request_view(overlap_req, car_id=self.car.pk)
        self.assertEqual(overlap_resp.status_code, 302)
        self.assertIn('Rental request form rejected', '\n'.join(cm_overlap.output))

        # تلاش مشتری دیگر برای لغو قرارداد باید 403 برگرداند و در لاگ امنیتی ثبت شود
        self.client.force_login(self.customer2)
        with self.assertLogs('car_rental.security', level='WARNING') as cm_sec:
            resp_forbid = self.client.post(reverse('rentals:cancel_request', args=[contract.pk]))
        self.assertEqual(resp_forbid.status_code, 403)
        self.assertIn('Unauthorized contract cancellation attempt', '\n'.join(cm_sec.output))

        # بررسی مدیر باید لاگ شود
        self.client.force_login(self.manager)
        with self.assertLogs('rentals', level='INFO') as cm_review:
            self.client.post(
                reverse('rentals:manager_contract_review', args=[contract.pk]),
                data={'status': 'APPROVED', 'manager_note': 'تایید شد'},
            )
        self.assertIn('Manager reviewed contract', '\n'.join(cm_review.output))


class RentalPhase4NotificationsAjaxPaginationPermissionsTests(TestCase):
    def setUp(self):
        self.manager = CustomUser.objects.create_user(
            username='p4_rental_mgr',
            email='rmgr@example.com',
            password='Password123!',
            phone_number='09126000001',
            role='MANAGER',
        )
        self.customer = CustomUser.objects.create_user(
            username='p4_rental_cust',
            email='rcust@example.com',
            password='Password123!',
            phone_number='09126000002',
            role='CUSTOMER',
        )
        self.brand = CarBrand.objects.create(name='تویوتا', country='ژاپن')
        self.car = Car.objects.create(
            brand=self.brand,
            model_name='RAV4',
            year=2022,
            daily_price=5000000,
            capacity=5,
            status='AVAILABLE',
            pickup_address='تهران، شهرک غرب، بلوار دادمان',
        )

    def test_rental_lifecycle_dispatches_email_and_sms_notification_logs(self):
        today = timezone.localdate()
        self.client.force_login(self.customer)

        import re as std_re
        detail_html = self.client.get(reverse('fleet:car_detail', args=[self.car.pk])).content.decode('utf-8')
        qt_match = std_re.search(r'name="quote_token"\s+value="([^"]+)"', detail_html)
        self.assertIsNotNone(qt_match)

        # ۱. ثبت درخواست -> PENDING (اعلان فقط پس از commit؛ SMS شبیه‌سازی‌شده با is_sent=False)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(
                reverse('rentals:create_request', args=[self.car.pk]),
                data={
                    'start_date': (today + timedelta(days=1)).isoformat(),
                    'end_date': (today + timedelta(days=4)).isoformat(),
                    'expected_daily_rate': str(int(self.car.daily_price)),
                    'quote_token': qt_match.group(1),
                },
            )
        contract1 = RentalContract.objects.for_customer(self.customer).first()
        self.assertEqual(NotificationLog.objects.for_user(self.customer).by_channel('EMAIL').sent().count(), 1)
        self.assertEqual(NotificationLog.objects.for_user(self.customer).by_channel('SMS').simulated().count(), 1)
        self.assertEqual(NotificationLog.objects.for_user(self.customer).by_channel('SMS').sent().count(), 0)

        # ۲. تایید مدیر -> APPROVED (شامل آدرس تحویل در متن ایمیل)
        self.client.force_login(self.manager)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(
                reverse('rentals:manager_contract_review', args=[contract1.pk]),
                data={'status': 'APPROVED', 'manager_note': 'مدارک کامل است'},
            )
        self.assertEqual(NotificationLog.objects.for_user(self.customer).by_channel('EMAIL').sent().count(), 2)
        self.assertEqual(NotificationLog.objects.for_user(self.customer).by_channel('SMS').simulated().count(), 2)
        self.assertIn(self.car.pickup_address, mail.outbox[-1].body)

        # ۳. بازگشت خودرو -> COMPLETED (با تاریخ شروع امروز تا قانون بازگشت پیش از شروع رعایت شود)
        RentalContract.objects.filter(pk=contract1.pk).update(start_date=today)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(
                reverse('rentals:complete_rental', args=[contract1.pk]),
                data={'car_status': 'AVAILABLE', 'manager_note': 'تحویل بدون خسارت'},
            )
        self.assertEqual(NotificationLog.objects.for_user(self.customer).by_channel('EMAIL').sent().count(), 3)
        self.assertEqual(NotificationLog.objects.for_user(self.customer).by_channel('SMS').simulated().count(), 3)

        # ۴. رد درخواست -> REJECTED (شامل manager_note)
        contract2 = RentalContract.objects.create(
            customer=self.customer,
            car=self.car,
            start_date=today + timedelta(days=6),
            end_date=today + timedelta(days=8),
            status='PENDING',
        )
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(
                reverse('rentals:manager_contract_review', args=[contract2.pk]),
                data={'status': 'REJECTED', 'manager_note': 'نقص مدرک گواهینامه'},
            )
        self.assertIn('نقص مدرک گواهینامه', mail.outbox[-1].body)

        # ۵. لغو توسط مشتری -> CANCELLED
        contract3 = RentalContract.objects.create(
            customer=self.customer,
            car=self.car,
            start_date=today + timedelta(days=10),
            end_date=today + timedelta(days=12),
            status='PENDING',
        )
        self.client.force_login(self.customer)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse('rentals:cancel_request', args=[contract3.pk]))
        self.assertTrue(
            NotificationLog.objects.for_user(self.customer).filter(subject__icontains='لغو').exists()
        )

    def test_ajax_check_availability_api_quote_and_conflict(self):
        today = timezone.localdate()
        url = reverse('rentals:check_availability')

        # تاریخ‌های آزاد
        resp_ok = self.client.get(
            url,
            data={
                'car_id': self.car.pk,
                'start_date': (today + timedelta(days=2)).isoformat(),
                'end_date': (today + timedelta(days=5)).isoformat(),
            },
        )
        self.assertEqual(resp_ok.status_code, 200)
        data_ok = resp_ok.json()
        self.assertTrue(data_ok['available'])
        self.assertEqual(data_ok['days'], 3)
        self.assertEqual(data_ok['total_price'], 15000000)

        # ایجاد رزرو و تست هم‌پوشانی
        RentalContract.objects.create(
            customer=self.customer,
            car=self.car,
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=5),
            status='APPROVED',
        )
        resp_conflict = self.client.get(
            url,
            data={
                'car_id': self.car.pk,
                'start_date': (today + timedelta(days=3)).isoformat(),
                'end_date': (today + timedelta(days=6)).isoformat(),
            },
        )
        self.assertEqual(resp_conflict.status_code, 200)
        self.assertFalse(resp_conflict.json()['available'])

        # خودرو در تعمیرگاه
        self.car.status = 'MAINTENANCE'
        self.car.save(update_fields=['status'])
        resp_maint = self.client.get(
            url,
            data={
                'car_id': self.car.pk,
                'start_date': (today + timedelta(days=10)).isoformat(),
                'end_date': (today + timedelta(days=12)).isoformat(),
            },
        )
        self.assertFalse(resp_maint.json()['available'])

    def test_rentals_pagination_and_permissions_403_enforcement(self):
        today = timezone.localdate()
        for i in range(12):
            RentalContract.objects.create(
                customer=self.customer,
                car=self.car,
                start_date=today + timedelta(days=i * 2 + 1),
                end_date=today + timedelta(days=i * 2 + 2),
                status='CANCELLED',
            )

        self.client.force_login(self.customer)
        my_p1 = self.client.get(reverse('rentals:my_rentals'))
        self.assertEqual(my_p1.status_code, 200)
        self.assertIn('page=2', my_p1.content.decode('utf-8'))

        # مشتری نباید به لیست قراردادهای مدیر دسترسی داشته باشد (۴۰۳)
        forbid_resp = self.client.get(reverse('rentals:manager_contracts_list'))
        self.assertEqual(forbid_resp.status_code, 403)

        # مدیر بدون مجوز can_review_rental باید ۴۰۳ بگیرد
        managers_group = Group.objects.get(name=MANAGERS_GROUP_NAME)
        self.manager.groups.remove(managers_group)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(reverse('rentals:manager_contracts_list')).status_code, 403)

        # مدیر مجاز با صفحه‌بندی و حفظ فیلتر وضعیت
        self.manager.groups.add(managers_group)
        mgr_p1 = self.client.get(reverse('rentals:manager_contracts_list'), data={'status': 'CANCELLED'})
        self.assertEqual(mgr_p1.status_code, 200)
        mgr_html = mgr_p1.content.decode('utf-8')
        self.assertIn('status=CANCELLED', mgr_html)
        self.assertIn('page=2', mgr_html)
