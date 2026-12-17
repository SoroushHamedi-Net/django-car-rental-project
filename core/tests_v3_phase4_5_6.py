from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from core.models import NotificationLog
from core.notifications import send_email_notification, send_sms_notification
from fleet.models import Car, CarBrand
from rentals.models import RentalContract
from rentals.services import create_rental_request


class Phase4And5DemoInventoryTests(TestCase):
    def setUp(self):
        self.brand = CarBrand.objects.create(name='تویوتا تست', country='ژاپن')

    def test_demo_image_files_exist_locally_and_priority_works(self):
        car = Car.objects.create(
            brand=self.brand,
            model_name='Corolla',
            year=2023,
            daily_price=4700000,
            capacity=5,
            status='AVAILABLE',
            demo_image='demo_cars/toyota_corolla.webp',
            pickup_address='تهران، میدان ونک',
            latitude=35.7574,
            longitude=51.4104,
        )
        self.assertTrue((Path(settings.BASE_DIR) / 'static' / 'demo_cars' / 'toyota_corolla.webp').is_file())
        self.assertEqual(car.display_image_url, '/static/demo_cars/toyota_corolla.webp')

        # Uploaded media image takes priority over demo_image
        car.image = SimpleUploadedFile('test_car.jpg', b'\xff\xd8\xff\xe0\x00\x10JFIF', content_type='image/jpeg')
        car.save()
        self.assertTrue(car.display_image_url.startswith('/media/cars/'))

        # Missing both images falls back cleanly without breaking templates
        car.delete()
        no_img_car = Car.objects.create(
            brand=self.brand,
            model_name='NoImgModel',
            year=2022,
            daily_price=2000000,
            capacity=5,
            status='AVAILABLE',
        )
        self.assertEqual(no_img_car.display_image_url, '')
        resp = self.client.get(reverse('fleet:car_detail', kwargs={'pk': no_img_car.pk}))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'car-media-placeholder')

    def test_zero_and_missing_coordinates_preserve_exact_location(self):
        zero_car = Car.objects.create(
            brand=self.brand,
            model_name='ZeroCoord',
            year=2023,
            daily_price=3000000,
            capacity=5,
            status='AVAILABLE',
            pickup_address='نقطه آزمون صفر',
            latitude=0,
            longitude=0,
        )
        self.assertTrue(zero_car.has_coordinates)
        resp = self.client.get(reverse('fleet:car_detail', kwargs={'pk': zero_car.pk}))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode('utf-8')
        self.assertIn('id="car-location-data"', html)
        self.assertIn('"lat": 0.0', html)
        self.assertNotIn('35.6892', html)

        missing_car = Car.objects.create(
            brand=self.brand,
            model_name='NoCoord',
            year=2023,
            daily_price=3000000,
            capacity=5,
            status='AVAILABLE',
            pickup_address='',
            latitude=None,
            longitude=None,
        )
        self.assertFalse(missing_car.has_coordinates)
        resp2 = self.client.get(reverse('fleet:car_detail', kwargs={'pk': missing_car.pk}))
        self.assertEqual(resp2.status_code, 200)
        html2 = resp2.content.decode('utf-8')
        self.assertNotIn('id="car-location-data"', html2)


class Phase6NotificationModesTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username='notif_user',
            email='notif@example.com',
            phone_number='09128889977',
            password='Pass!12345',
            role='CUSTOMER',
        )
        self.brand = CarBrand.objects.create(name='تست اعلان', country='ایران')
        self.car = Car.objects.create(
            brand=self.brand,
            model_name='Tara',
            year=2024,
            daily_price=2100000,
            capacity=5,
            status='AVAILABLE',
        )

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend')
    def test_console_backend_marks_email_as_simulated_and_is_sent_false(self):
        log = send_email_notification(
            self.user,
            'تست حالت نمایشی',
            'متن آزمایشی ایمیل',
            event_key='v3:notif:console:1',
        )
        log.refresh_from_db()
        self.assertEqual(log.status, 'SIMULATED')
        self.assertFalse(log.is_sent)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend')
    def test_smtp_failure_records_failed_and_never_fakes_simulated_or_breaks_booking(self):
        today = timezone.localdate()
        start_d = today + timedelta(days=2)
        end_d = today + timedelta(days=4)
        with patch('core.notifications.send_mail', side_effect=TimeoutError('SMTP connection timed out')):
            log = send_email_notification(
                self.user,
                'تست خطای SMTP',
                'متن ایمیل',
                event_key='v3:notif:smtp_fail:1',
            )
        log.refresh_from_db()
        self.assertEqual(log.status, 'FAILED')
        self.assertFalse(log.is_sent)

        # Retry succeeds once SMTP works again
        with patch('core.notifications.send_mail', return_value=1):
            retry_log = send_email_notification(
                self.user,
                'تست خطای SMTP',
                'متن ایمیل',
                event_key='v3:notif:smtp_fail:1',
                allow_retry=True,
            )
        retry_log.refresh_from_db()
        self.assertEqual(retry_log.pk, log.pk)
        self.assertEqual(retry_log.status, 'SENT')
        self.assertTrue(retry_log.is_sent)

        # Notification failure must not corrupt reservation commit
        def failing_notify(_contract):
            raise RuntimeError('Notification transport error')

        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            contract, price_changed = create_rental_request(
                car_id=self.car.pk,
                customer=self.user,
                start_date=start_d,
                end_date=end_d,
                expected_daily_rate=self.car.daily_price,
                notify_callback=failing_notify,
            )
        self.assertFalse(price_changed)
        self.assertEqual(len(callbacks), 1)
        self.assertTrue(RentalContract.objects.filter(pk=contract.pk, status='PENDING').exists())

    def test_sms_always_simulated_only(self):
        log = send_sms_notification(
            self.user,
            'تأیید رزرو',
            'کد رهگیری CR-TEST',
            event_key='v3:notif:sms:1',
        )
        self.assertEqual(log.channel, 'SMS')
        self.assertEqual(log.status, 'SIMULATED')
        self.assertFalse(log.is_sent)

    def test_offline_local_static_assets_and_icons_present(self):
        static_root = Path(settings.BASE_DIR) / 'static'
        required_files = [
            'css/custom.css',
            'css/jalali-datepicker.css',
            'js/jalali-datepicker.js',
            'images/favicon.svg',
            'images/rahsepar-mark.svg',
            'images/rahsepar-logo.svg',
            'images/rahsepar-logo-dark.svg',
            'vendor/bootstrap/bootstrap.rtl.min.css',
            'vendor/bootstrap/bootstrap.bundle.min.js',
            'vendor/bootstrap-icons/bootstrap-icons.min.css',
            'vendor/vazirmatn/Vazirmatn-Variable-font-face.css',
            'vendor/leaflet/leaflet.min.css',
            'vendor/leaflet/leaflet.min.js',
            'vendor/chartjs/chart.umd.min.js',
        ]
        for rel in required_files:
            self.assertTrue((static_root / rel).is_file(), f'Missing local static asset: {rel}')
