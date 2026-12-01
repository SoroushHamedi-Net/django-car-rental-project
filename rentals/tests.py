from datetime import timedelta
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.sessions.middleware import SessionMiddleware
from django.core.exceptions import ValidationError
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone
from accounts.models import CustomUser
from fleet.models import CarBrand, Car
from .models import RentalContract
from .views import create_rental_request_view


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
        request = self.factory.post(
            reverse('rentals:create_request', args=[self.car.pk]),
            data={
                'start_date': (today + timedelta(days=3)).isoformat(),
                'end_date': (today + timedelta(days=6)).isoformat(),
            },
        )
        SessionMiddleware(lambda r: None).process_request(request)
        request.session.save()
        MessageMiddleware(lambda r: None).process_request(request)
        request.user = self.customer2

        resp = create_rental_request_view(request, car_id=self.car.pk)
        self.assertEqual(resp.status_code, 200)
        self.assertIn(
            'این خودرو در بازه زمانی انتخابی قبلاً رزرو شده است',
            resp.content.decode('utf-8'),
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

        # لغو قرارداد آینده‌ای که خودرو در وضعیت RENTED مانده باید خودرو را آزاد کند
        future = RentalContract.objects.create(
            customer=self.customer1,
            car=self.car,
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=7),
            status='APPROVED',
        )
        started.status = 'COMPLETED'
        started.save()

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
