from datetime import timedelta
from django.contrib.auth.models import AnonymousUser, Group
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.sessions.middleware import SessionMiddleware
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models.deletion import ProtectedError
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone
from accounts.models import CustomUser
from accounts.permissions import MANAGERS_GROUP_NAME
from rentals.models import RentalContract
from .admin import CarAdmin
from .models import CarBrand, Car, MAX_IMAGE_SIZE_BYTES, validate_image_size
from .forms import BrandForm, CarForm, CarStatusUpdateForm
from .views import (
    brand_create_view,
    car_create_view,
    car_detail_view,
    car_list_view,
    car_update_view,
    manager_car_list_view,
)
from core.jalali import format_jalali_date
from core.views import home_view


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
            self.assertEqual(cust_resp.status_code, 403)
            self.assertIn('عدم دسترسی مجاز', cust_resp.content.decode('utf-8'))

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

        resp = self.client.post(
            url,
            data={'status': 'MAINTENANCE', 'record_version': self.car_available.version},
        )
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
        self.assertIn('۰ خودرو یافت شد', html_overlap)

        # بازه غیرمتداخل باید خودروی AVAILABLE را نشان دهد ولی MAINTENANCE را حذف کند
        free_start = today + timedelta(days=6)
        free_end = today + timedelta(days=8)
        req_free = self._make_request(
            reverse('fleet:car_list'),
            data={'start_date': free_start.isoformat(), 'end_date': free_end.isoformat()},
        )
        resp_free = car_list_view(req_free)
        html_free = resp_free.content.decode('utf-8')
        self.assertIn('۱ خودرو یافت شد', html_free)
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
            data={'status': 'MAINTENANCE', 'record_version': self.car_available.version},
        )
        self.assertEqual(resp.status_code, 302)
        self.car_available.refresh_from_db()
        self.assertEqual(self.car_available.status, 'AVAILABLE')


class FleetPhase3ManagersSessionsCookiesLoggingTests(TestCase):
    def setUp(self):
        self.manager = CustomUser.objects.create_user(
            username='p3_fleet_mgr',
            password='Password123!',
            phone_number='09123000001',
            role='MANAGER',
        )
        self.customer = CustomUser.objects.create_user(
            username='p3_fleet_cust',
            password='Password123!',
            phone_number='09123000002',
            role='CUSTOMER',
        )
        self.brand_toyota = CarBrand.objects.create(name='تویوتا', country='ژاپن')
        self.brand_benz = CarBrand.objects.create(name='مرسدس بنز', country='آلمان')

        self.car1 = Car.objects.create(
            brand=self.brand_toyota,
            model_name='Corolla',
            year=2021,
            daily_price=2000000,
            capacity=5,
            features='کروز کنترل، سنسور دنده عقب',
            status='AVAILABLE',
        )
        self.car2 = Car.objects.create(
            brand=self.brand_benz,
            model_name='E250',
            year=2022,
            daily_price=9000000,
            capacity=5,
            features='سقف پانوراما، رادار نقطه کور',
            status='AVAILABLE',
        )
        self.car3 = Car.objects.create(
            brand=self.brand_toyota,
            model_name='HiAce',
            year=2020,
            daily_price=5000000,
            capacity=12,
            status='RENTED',
        )
        self.car4 = Car.objects.create(
            brand=self.brand_benz,
            model_name='C200',
            year=2019,
            daily_price=7000000,
            capacity=4,
            status='MAINTENANCE',
        )
        self.car5 = Car.objects.create(
            brand=self.brand_toyota,
            model_name='Yaris',
            year=2020,
            daily_price=1500000,
            capacity=4,
            status='AVAILABLE',
        )

    def test_car_and_brand_custom_managers_chaining(self):
        self.assertEqual(Car.objects.available().count(), 3)
        self.assertEqual(Car.objects.in_maintenance().count(), 1)
        self.assertEqual(Car.objects.rented().count(), 1)
        self.assertEqual(Car.objects.by_brand(self.brand_toyota.pk).count(), 3)
        self.assertEqual(Car.objects.min_capacity(10).count(), 1)
        self.assertEqual(Car.objects.price_range(min_price=2000000, max_price=7000000).count(), 3)
        self.assertEqual(Car.objects.search('پانوراما').count(), 1)
        self.assertEqual(Car.objects.search('تویوتا').count(), 3)

        today = timezone.localdate()
        start = today + timedelta(days=2)
        end = today + timedelta(days=5)
        RentalContract.objects.create(
            customer=self.customer,
            car=self.car1,
            start_date=start,
            end_date=end,
            status='PENDING',
        )
        available_for_window = Car.objects.with_related().available_for_dates(start, end)
        self.assertNotIn(self.car1, available_for_window)
        self.assertNotIn(self.car4, available_for_window)
        self.assertIn(self.car2, available_for_window)

        brands = {b.name: b for b in CarBrand.objects.with_available_car_count()}
        self.assertEqual(brands['تویوتا'].available_car_count, 2)
        self.assertEqual(brands['مرسدس بنز'].available_car_count, 1)

    def _make_request(self, path, data=None, user=None, session=None, cookies=None):
        req = RequestFactory().get(path, data=data or {})
        if cookies:
            req.COOKIES.update(cookies)
        if session is not None:
            req.session = session
        else:
            SessionMiddleware(lambda r: None).process_request(req)
            req.session.save()
        MessageMiddleware(lambda r: None).process_request(req)
        req.user = user or AnonymousUser()
        return req

    def test_last_search_session_persistence_and_booking_prefill(self):
        today = timezone.localdate()
        start = (today + timedelta(days=3)).isoformat()
        end = (today + timedelta(days=6)).isoformat()

        search_req = self._make_request(
            reverse('fleet:car_list'),
            data={
                'brand': self.brand_toyota.pk,
                'capacity': 4,
                'start_date': start,
                'end_date': end,
            },
        )
        resp = car_list_view(search_req)
        self.assertEqual(resp.status_code, 200)
        saved = search_req.session.get('last_search')
        self.assertIsNotNone(saved)
        self.assertEqual(saved['start_date'], start)
        self.assertEqual(saved['end_date'], end)
        self.assertEqual(saved['brand'], self.brand_toyota.pk)
        self.assertEqual(saved['capacity'], 4)

        # کاربر واردشده در صفحه جزییات خودرو تاریخ‌های جستجو را در فرم رزرو می‌بیند
        detail_req = self._make_request(
            reverse('fleet:car_detail', args=[self.car2.pk]),
            user=self.customer,
            session=search_req.session,
        )
        detail_resp = car_detail_view(detail_req, pk=self.car2.pk)
        self.assertEqual(detail_resp.status_code, 200)
        html = detail_resp.content.decode('utf-8')
        self.assertIn(format_jalali_date(start), html)
        self.assertIn(format_jalali_date(end), html)

        # پاک کردن جستجوی ذخیره‌شده
        clear_req = self._make_request(
            reverse('fleet:car_list'),
            data={'clear_search': '1'},
            session=search_req.session,
        )
        clear_resp = car_list_view(clear_req)
        self.assertEqual(clear_resp.status_code, 302)
        self.assertNotIn('last_search', search_req.session)

    def test_recently_viewed_cars_session_ordering_dedup_and_limit(self):
        shared_session = self._make_request(reverse('core:home')).session
        for car in [self.car1, self.car2, self.car3, self.car4, self.car5]:
            req = self._make_request(reverse('fleet:car_detail', args=[car.pk]), session=shared_session)
            car_detail_view(req, pk=car.pk)

        # بازدید مجدد car2 باید آن را به ابتدای لیست بیاورد بدون تکرار، با سقف ۴ مورد
        revisit_req = self._make_request(reverse('fleet:car_detail', args=[self.car2.pk]), session=shared_session)
        car_detail_view(revisit_req, pk=self.car2.pk)
        recent = shared_session.get('recently_viewed_cars')
        self.assertEqual(recent, [self.car2.pk, self.car5.pk, self.car4.pk, self.car3.pk])

        home_req = self._make_request(reverse('core:home'), session=shared_session)
        home_resp = home_view(home_req)
        self.assertIn('خودروهای اخیراً مشاهده‌شده', home_resp.content.decode('utf-8'))

    def test_view_mode_and_sort_cookies_persistence_and_allowlist_fallback(self):
        req1 = self._make_request(reverse('fleet:car_list'), data={'view': 'list', 'sort': 'price_asc'})
        resp = car_list_view(req1)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.cookies['car_view_mode'].value, 'list')
        self.assertTrue(resp.cookies['car_view_mode']['httponly'])
        self.assertEqual(resp.cookies['car_sort_by'].value, 'price_asc')

        # در بازدید بعدی بدون پارامتر GET، تنظیمات از کوکی خوانده و اعمال می‌شوند
        req2 = self._make_request(
            reverse('fleet:car_list'),
            cookies={'car_view_mode': 'list', 'car_sort_by': 'price_asc'},
        )
        next_resp = car_list_view(req2)
        self.assertEqual(next_resp.status_code, 200)
        html_list = next_resp.content.decode('utf-8')
        self.assertIn('car-list-media', html_list)
        # ارزان‌ترین خودرو (Yaris: ۱,۵۰۰,۰۰۰) باید پیش از گران‌ترین (E250: ۹,۰۰۰,۰۰۰) ظاهر شود
        self.assertLess(html_list.index('Yaris'), html_list.index('E250'))

        # مقدار نامعتبر در کوکی نباید خطا دهد و باید به پیش‌فرض برگردد
        bad_req = self._make_request(
            reverse('fleet:car_list'),
            cookies={'car_view_mode': 'malicious<script>', 'car_sort_by': ';DROP TABLE fleet_car;'},
        )
        safe_resp = car_list_view(bad_req)
        self.assertEqual(safe_resp.status_code, 200)
        html_safe = safe_resp.content.decode('utf-8')
        self.assertNotIn('car-list-media', html_safe)
        self.assertIn('car-media-wrap', html_safe)

    def test_car_delete_and_fleet_logging(self):
        today = timezone.localdate()
        RentalContract.objects.create(
            customer=self.customer,
            car=self.car1,
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=4),
            status='PENDING',
        )
        self.client.force_login(self.manager)

        # تلاش برای حذف خودروی دارای قرارداد باید ProtectedError را لاگ کند
        with self.assertLogs('fleet', level='WARNING') as cm_prot:
            resp_prot = self.client.post(reverse('fleet:car_delete', args=[self.car1.pk]))
        self.assertEqual(resp_prot.status_code, 302)
        self.assertTrue(Car.objects.filter(pk=self.car1.pk).exists())
        self.assertIn('ProtectedError', '\n'.join(cm_prot.output))

        # حذف خودروی بدون قرارداد باید موفق باشد و لاگ INFO ثبت شود
        with self.assertLogs('fleet', level='INFO') as cm_del:
            resp_del = self.client.post(reverse('fleet:car_delete', args=[self.car5.pk]))
        self.assertEqual(resp_del.status_code, 302)
        self.assertFalse(Car.objects.filter(pk=self.car5.pk).exists())
        self.assertIn('Car deleted', '\n'.join(cm_del.output))


class FleetPhase4PaginationPriceAjaxMapTests(TestCase):
    def setUp(self):
        self.manager = CustomUser.objects.create_user(
            username='p4_fleet_mgr',
            password='Password123!',
            phone_number='09127000001',
            role='MANAGER',
        )
        self.customer = CustomUser.objects.create_user(
            username='p4_fleet_cust',
            password='Password123!',
            phone_number='09127000002',
            role='CUSTOMER',
        )
        self.brand_benz = CarBrand.objects.create(name='مرسدس بنز', country='آلمان')
        self.brand_peugeot = CarBrand.objects.create(name='پژو', country='فرانسه')

        self.cars = []
        for idx in range(1, 9):
            brand = self.brand_benz if idx <= 4 else self.brand_peugeot
            car = Car.objects.create(
                brand=brand,
                model_name=f'Model-{idx:02d}',
                year=2020 + (idx % 3),
                daily_price=idx * 1000000,
                capacity=5,
                status='AVAILABLE',
                pickup_address=f'آدرس تست {idx}',
                latitude=35.70 + idx * 0.01,
                longitude=51.35 + idx * 0.01,
            )
            self.cars.append(car)

    def test_car_list_pagination_and_query_param_preservation(self):
        # ۸ خودرو با ۶ مورد در هر صفحه => ۲ صفحه
        resp_p1 = self.client.get(reverse('fleet:car_list'), data={'sort': 'price_asc'})
        self.assertEqual(resp_p1.status_code, 200)
        html_p1 = resp_p1.content.decode('utf-8')
        self.assertIn('Model-01', html_p1)
        self.assertNotIn('Model-08', html_p1)
        self.assertIn('page=2', html_p1)
        self.assertIn('sort=price_asc', html_p1)

        resp_p2 = self.client.get(
            reverse('fleet:car_list'),
            data={'sort': 'price_asc', 'page': 2},
        )
        self.assertEqual(resp_p2.status_code, 200)
        html_p2 = resp_p2.content.decode('utf-8')
        self.assertIn('Model-08', html_p2)
        self.assertNotIn('Model-01', html_p2)

    def test_price_range_filter_and_ajax_fetch_endpoint(self):
        resp = self.client.get(
            reverse('fleet:car_list'),
            data={'min_price': 3000000, 'max_price': 6000000, 'sort': 'price_asc'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(resp.status_code, 200)
        payload = resp.json()
        self.assertEqual(payload['total_results'], 4)
        self.assertIn('Model-03', payload['html'])
        self.assertIn('Model-06', payload['html'])
        self.assertNotIn('Model-02', payload['html'])
        self.assertNotIn('Model-07', payload['html'])

    def test_car_detail_renders_leaflet_coordinates_and_pickup_popup(self):
        car = self.cars[0]
        resp = self.client.get(reverse('fleet:car_detail', args=[car.pk]))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode('utf-8')
        self.assertIn('id="pickup-map"', html)
        self.assertIn(f'{car.latitude:.4f}'[:5], html)
        self.assertIn(car.pickup_address, html)

    def test_car_admin_disables_status_list_editable_and_validates_maintenance_conflict(self):
        self.assertNotIn('status', CarAdmin.list_editable)
        self.assertEqual(CarAdmin.form, CarForm)

        today = timezone.localdate()
        car = self.cars[0]
        RentalContract.objects.create(
            customer=self.customer,
            car=car,
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=4),
            status='APPROVED',
        )
        form = CarAdmin.form(
            data={
                'brand': car.brand_id,
                'model_name': car.model_name,
                'year': car.year,
                'daily_price': int(car.daily_price),
                'capacity': car.capacity,
                'status': 'MAINTENANCE',
                'pickup_address': car.pickup_address,
                'latitude': car.latitude,
                'longitude': car.longitude,
            },
            instance=car,
        )
        self.assertFalse(form.is_valid())
        self.assertIn('status', form.errors)

    def test_manager_without_add_car_permission_gets_403(self):
        managers_group = Group.objects.get(name=MANAGERS_GROUP_NAME)
        self.manager.groups.remove(managers_group)
        self.client.force_login(self.manager)
        resp = self.client.get(reverse('fleet:car_create'))
        self.assertEqual(resp.status_code, 403)
