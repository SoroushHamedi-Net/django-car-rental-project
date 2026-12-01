from datetime import timedelta
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.sessions.middleware import SessionMiddleware
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models.deletion import ProtectedError
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone
from accounts.models import CustomUser
from rentals.models import RentalContract
from .models import CarBrand, Car, MAX_IMAGE_SIZE_BYTES, validate_image_size
from .forms import BrandForm, CarForm, CarStatusUpdateForm
from .views import (
    brand_create_view,
    car_create_view,
    car_list_view,
    car_update_view,
    manager_car_list_view,
)


class FleetViewsAndFormsTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.manager = CustomUser.objects.create_user(
            username='fleet_mgr',
            password='Password123!',
            phone_number='09121000001',
            role='MANAGER',
        )
        self.customer = CustomUser.objects.create_user(
            username='fleet_cust',
            password='Password123!',
            phone_number='09121000002',
            role='CUSTOMER',
        )
        self.brand = CarBrand.objects.create(name='تویوتا', country='ژاپن')
        self.car_available = Car.objects.create(
            brand=self.brand,
            model_name='Camry',
            year=2021,
            daily_price=4000000,
            capacity=5,
            status='AVAILABLE',
        )
        self.car_maintenance = Car.objects.create(
            brand=self.brand,
            model_name='RAV4',
            year=2020,
            daily_price=6000000,
            capacity=5,
            status='MAINTENANCE',
        )

    def _make_request(self, path, data=None, user=None):
        request = self.factory.get(path, data=data or {})
        SessionMiddleware(lambda r: None).process_request(request)
        request.session.save()
        MessageMiddleware(lambda r: None).process_request(request)
        request.user = user or AnonymousUser()
        return request

    def test_manager_routes_require_manager_role(self):
        manager_urls = [
            reverse('fleet:manager_car_list'),
            reverse('fleet:car_create'),
            reverse('fleet:car_update', args=[self.car_available.pk]),
            reverse('fleet:brand_create'),
        ]
        for url in manager_urls:
            anon_resp = self.client.get(url)
            self.assertEqual(anon_resp.status_code, 302)
            self.assertIn(reverse('accounts:login'), anon_resp.url)

        self.client.force_login(self.customer)
        for url in manager_urls:
            cust_resp = self.client.get(url)
            self.assertEqual(cust_resp.status_code, 302)
            self.assertEqual(cust_resp.url, reverse('fleet:car_list'))

        # بررسی دسترسی مدیر با رندر کامل تمپلیت
        manager_calls = [
            (reverse('fleet:manager_car_list'), manager_car_list_view, {}),
            (reverse('fleet:car_create'), car_create_view, {}),
            (reverse('fleet:car_update', args=[self.car_available.pk]), car_update_view, {'pk': self.car_available.pk}),
            (reverse('fleet:brand_create'), brand_create_view, {}),
        ]
        for url, view_func, kwargs in manager_calls:
            req = self._make_request(url, user=self.manager)
            mgr_resp = view_func(req, **kwargs)
            self.assertEqual(mgr_resp.status_code, 200)

    def test_car_status_change_requires_post_and_updates_status(self):
        url = reverse('fleet:car_status_change', args=[self.car_available.pk])
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(url).status_code, 405)

        resp = self.client.post(url, data={'status': 'MAINTENANCE'})
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.url, reverse('fleet:manager_car_list'))
        self.car_available.refresh_from_db()
        self.assertEqual(self.car_available.status, 'MAINTENANCE')

    def test_car_list_date_filter_excludes_maintenance_and_overlapping_cars(self):
        today = timezone.localdate()
        start = today + timedelta(days=2)
        end = today + timedelta(days=5)

        RentalContract.objects.create(
            customer=self.customer,
            car=self.car_available,
            start_date=start,
            end_date=end,
            status='APPROVED',
        )

        req_overlap = self._make_request(
            reverse('fleet:car_list'),
            data={'start_date': start.isoformat(), 'end_date': end.isoformat()},
        )
        resp = car_list_view(req_overlap)
        self.assertEqual(resp.status_code, 200)
        html_overlap = resp.content.decode('utf-8')
        self.assertIn('0 خودرو یافت شد', html_overlap)

        # بازه غیرمتداخل باید خودروی AVAILABLE را نشان دهد ولی MAINTENANCE را حذف کند
        free_start = today + timedelta(days=6)
        free_end = today + timedelta(days=8)
        req_free = self._make_request(
            reverse('fleet:car_list'),
            data={'start_date': free_start.isoformat(), 'end_date': free_end.isoformat()},
        )
        resp_free = car_list_view(req_free)
        html_free = resp_free.content.decode('utf-8')
        self.assertIn('1 خودرو یافت شد', html_free)
        self.assertIn('Camry', html_free)
        self.assertNotIn('RAV4', html_free)

    def test_car_list_shows_error_for_single_date_filter(self):
        today = timezone.localdate()
        req = self._make_request(
            reverse('fleet:car_list'),
            data={'start_date': (today + timedelta(days=1)).isoformat()},
        )
        resp = car_list_view(req)
        self.assertEqual(resp.status_code, 200)
        self.assertIn('هر دو تاریخ تحویل و عودت را وارد کنید', resp.content.decode('utf-8'))

    def test_car_form_validates_price_and_coordinates(self):
        form = CarForm(data={
            'brand': self.brand.pk,
            'model_name': 'Corolla',
            'year': 2022,
            'daily_price': 0,
            'capacity': 5,
            'status': 'AVAILABLE',
            'pickup_address': 'تهران',
            'latitude': 120.0,
            'longitude': 51.4,
        })
        self.assertFalse(form.is_valid())
        self.assertIn('daily_price', form.errors)
        self.assertIn('latitude', form.errors)

    def test_car_form_enforces_consistent_gregorian_year(self):
        form = CarForm(data={
            'brand': self.brand.pk,
            'model_name': 'Corolla',
            'year': 1402,  # سال شمسی باید رد شود
            'daily_price': 2000000,
            'capacity': 5,
            'status': 'AVAILABLE',
            'pickup_address': 'تهران',
            'latitude': 35.7,
            'longitude': 51.4,
        })
        self.assertFalse(form.is_valid())
        self.assertIn('year', form.errors)

    def test_protect_prevents_deleting_linked_brand_car_or_customer(self):
        today = timezone.localdate()
        RentalContract.objects.create(
            customer=self.customer,
            car=self.car_available,
            start_date=today + timedelta(days=1),
            end_date=today + timedelta(days=3),
            status='PENDING',
        )
        with self.assertRaises(ProtectedError):
            self.brand.delete()
        with self.assertRaises(ProtectedError):
            self.car_available.delete()
        with self.assertRaises(ProtectedError):
            self.customer.delete()

    def test_image_size_validator_rejects_oversized_uploads(self):
        oversized = SimpleUploadedFile(
            'big.jpg',
            b'x' * (MAX_IMAGE_SIZE_BYTES + 1),
            content_type='image/jpeg',
        )
        with self.assertRaises(ValidationError):
            validate_image_size(oversized)

        brand_form = BrandForm(
            data={'name': 'ب‌ام‌و', 'country': 'آلمان'},
            files={'logo': oversized},
        )
        self.assertFalse(brand_form.is_valid())
        self.assertIn('logo', brand_form.errors)

    def test_cannot_move_car_to_maintenance_with_active_or_upcoming_approved_contract(self):
        today = timezone.localdate()
        RentalContract.objects.create(
            customer=self.customer,
            car=self.car_available,
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=5),
            status='APPROVED',
        )

        status_form = CarStatusUpdateForm(
            data={'status': 'MAINTENANCE'},
            instance=self.car_available,
        )
        self.assertFalse(status_form.is_valid())
        self.assertIn('status', status_form.errors)

        self.client.force_login(self.manager)
        resp = self.client.post(
            reverse('fleet:car_status_change', args=[self.car_available.pk]),
            data={'status': 'MAINTENANCE'},
        )
        self.assertEqual(resp.status_code, 302)
        self.car_available.refresh_from_db()
        self.assertEqual(self.car_available.status, 'AVAILABLE')
