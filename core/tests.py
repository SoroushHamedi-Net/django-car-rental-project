import os
from io import StringIO
from unittest.mock import patch
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.sessions.middleware import SessionMiddleware
from django.core.management import call_command
from django.core.management.base import CommandError
from django.http import HttpResponseForbidden, HttpResponseNotFound
from django.test import RequestFactory, TestCase, override_settings
from django.urls import resolve, reverse
from accounts.models import CustomUser
from fleet.models import Car
from .middleware import RequestLoggingMiddleware
from .models import NotificationLog
from .notifications import send_email_notification
from .views import custom_403_view, custom_404_view, home_view


class CoreHomeAndSeedTests(TestCase):
    def test_home_view_renders_successfully(self):
        url = reverse('core:home')
        self.assertEqual(resolve(url).func, home_view)
        request = RequestFactory().get(url)
        SessionMiddleware(lambda r: None).process_request(request)
        request.session.save()
        MessageMiddleware(lambda r: None).process_request(request)
        request.user = AnonymousUser()

        resp = home_view(request)
        self.assertEqual(resp.status_code, 200)
        self.assertIn('سامانه اجاره خودرو', resp.content.decode('utf-8'))

    @override_settings(DEBUG=False)
    def test_seed_data_refuses_without_force_when_debug_false(self):
        with self.assertRaises(CommandError):
            call_command('seed_data', stdout=StringIO())

    @override_settings(DEBUG=True)
    def test_seed_data_populates_consistent_gregorian_years_idempotently(self):
        env_clean = {
            k: v for k, v in os.environ.items()
            if k not in ('SEED_ADMIN_PASSWORD', 'SEED_CUSTOMER_PASSWORD')
        }
        with patch.dict(os.environ, env_clean, clear=True):
            out = StringIO()
            call_command('seed_data', stdout=out)
            output_text = out.getvalue()
            self.assertIn('SEED_ADMIN_PASSWORD', output_text)
            self.assertIn('SEED_CUSTOMER_PASSWORD', output_text)

            first_count = Car.objects.count()
            self.assertEqual(first_count, 20)
            self.assertFalse(Car.objects.filter(year__lt=2000).exists())
            for city in ('تبریز', 'تهران', 'مشهد', 'اصفهان', 'شیراز'):
                self.assertEqual(Car.objects.filter(pickup_address__startswith=city).count(), 4)
            self.assertEqual(Car.objects.filter(demo_image='').count(), 0)
            for car in Car.objects.all():
                self.assertTrue(car.display_image_url.startswith('/static/demo_cars/'))

            # اجرای مجدد نباید رکورد تکراری بسازد
            call_command('seed_data', stdout=out)
            self.assertEqual(Car.objects.count(), first_count)

    @override_settings(DEBUG=True)
    def test_seed_data_with_both_env_passwords_configured_never_prints_secrets(self):
        admin_secret = 'TestSeedAdminPass!88'
        cust_secret = 'TestSeedCustPass!88'
        with patch.dict(
            os.environ,
            {'SEED_ADMIN_PASSWORD': admin_secret, 'SEED_CUSTOMER_PASSWORD': cust_secret},
        ):
            out = StringIO()
            call_command('seed_data', stdout=out)
            output_text = out.getvalue()
            self.assertNotIn(admin_secret, output_text)
            self.assertNotIn(cust_secret, output_text)
            self.assertNotIn('SEED_ADMIN_PASSWORD', output_text)
            self.assertNotIn('SEED_CUSTOMER_PASSWORD', output_text)

        mgr = CustomUser.objects.get(username='manager1')
        cust = CustomUser.objects.get(username='customer1')
        self.assertTrue(mgr.check_password(admin_secret))
        self.assertTrue(cust.check_password(cust_secret))

    @override_settings(DEBUG=True)
    def test_seed_data_with_partial_env_passwords_configured(self):
        admin_secret = 'PartialAdminPass!77'
        env_partial = {
            k: v for k, v in os.environ.items()
            if k not in ('SEED_ADMIN_PASSWORD', 'SEED_CUSTOMER_PASSWORD')
        }
        env_partial['SEED_ADMIN_PASSWORD'] = admin_secret
        with patch.dict(os.environ, env_partial, clear=True):
            out = StringIO()
            call_command('seed_data', stdout=out)
            output_text = out.getvalue()
            self.assertNotIn(admin_secret, output_text)
            self.assertNotIn('SEED_ADMIN_PASSWORD', output_text)
            self.assertIn('SEED_CUSTOMER_PASSWORD', output_text)

        cust_secret = 'PartialCustPass!77'
        env_partial2 = {
            k: v for k, v in os.environ.items()
            if k not in ('SEED_ADMIN_PASSWORD', 'SEED_CUSTOMER_PASSWORD')
        }
        env_partial2['SEED_CUSTOMER_PASSWORD'] = cust_secret
        with patch.dict(os.environ, env_partial2, clear=True):
            out2 = StringIO()
            call_command('seed_data', stdout=out2)
            output_text2 = out2.getvalue()
            self.assertNotIn(cust_secret, output_text2)
            self.assertNotIn('SEED_CUSTOMER_PASSWORD', output_text2)

    @override_settings(DEBUG=False)
    def test_seed_data_allows_execution_with_force_flag(self):
        env_clean = {
            k: v for k, v in os.environ.items()
            if k not in ('SEED_ADMIN_PASSWORD', 'SEED_CUSTOMER_PASSWORD')
        }
        with patch.dict(os.environ, env_clean, clear=True):
            out = StringIO()
            call_command('seed_data', force=True, stdout=out)
            self.assertEqual(Car.objects.count(), 20)


class CorePhase3ManagerCookiesLoggingTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username='notif_user',
            password='Password123!',
            phone_number='09125000001',
        )

    def test_notification_log_manager_queries(self):
        NotificationLog.objects.create(
            recipient=self.user,
            channel='SMS',
            status='SIMULATED',
            subject='OTP',
            message='شبیه‌سازی پیامک (بدون کد خام)',
            is_sent=False,
        )
        NotificationLog.objects.create(
            recipient=self.user,
            channel='EMAIL',
            status='SENT',
            subject='Sent Email',
            message='متن ایمیل ارسالی',
            is_sent=True,
        )
        NotificationLog.objects.create(
            recipient=self.user,
            channel='EMAIL',
            status='FAILED',
            subject='Failed Email',
            message='متن ایمیل',
            is_sent=False,
        )
        self.assertEqual(NotificationLog.objects.sent().count(), 1)
        self.assertEqual(NotificationLog.objects.simulated().count(), 1)
        self.assertEqual(NotificationLog.objects.failed().count(), 1)
        self.assertEqual(NotificationLog.objects.by_channel('SMS').count(), 1)
        self.assertEqual(NotificationLog.objects.for_user(self.user).recent(limit=1).count(), 1)

    def _make_home_request(self, cookies=None):
        req = RequestFactory().get(reverse('core:home'))
        if cookies:
            req.COOKIES.update(cookies)
        SessionMiddleware(lambda r: None).process_request(req)
        req.session.save()
        MessageMiddleware(lambda r: None).process_request(req)
        req.user = AnonymousUser()
        return req

    def test_cookie_consent_banner_and_accept_endpoint(self):
        home_resp = home_view(self._make_home_request())
        self.assertIn('id="cookie-consent-banner"', home_resp.content.decode('utf-8'))

        # ریدایرکت خارجی باید مسدود شود
        accept_resp = self.client.post(
            reverse('core:accept_cookies'),
            data={'next': 'https://evil.example.com/'},
        )
        self.assertEqual(accept_resp.status_code, 302)
        self.assertEqual(accept_resp.url, reverse('core:home'))
        self.assertEqual(accept_resp.cookies['cookie_consent'].value, 'accepted')
        self.assertTrue(accept_resp.cookies['cookie_consent']['httponly'])

        # پس از پذیرش کوکی، بنر دیگر نمایش داده نمی‌شود
        home_after = home_view(self._make_home_request(cookies={'cookie_consent': 'accepted'}))
        self.assertNotIn('id="cookie-consent-banner"', home_after.content.decode('utf-8'))

    def test_request_logging_middleware_logs_requests_4xx_and_exceptions(self):
        middleware_ok = RequestLoggingMiddleware(home_view)
        with self.assertLogs('core', level='INFO') as cm_ok:
            resp = middleware_ok(self._make_home_request())
        self.assertEqual(resp.status_code, 200)
        self.assertIn('HTTP GET / -> 200', '\n'.join(cm_ok.output))

        middleware_404 = RequestLoggingMiddleware(lambda r: HttpResponseNotFound('Not found'))
        req_404 = RequestFactory().get('/nonexistent-phase3-path/')
        req_404.user = AnonymousUser()
        with self.assertLogs('core', level='WARNING') as cm_404:
            resp_404 = middleware_404(req_404)
        self.assertEqual(resp_404.status_code, 404)
        self.assertIn('HTTP GET /nonexistent-phase3-path/ -> 404', '\n'.join(cm_404.output))

        middleware_403 = RequestLoggingMiddleware(lambda r: HttpResponseForbidden('Forbidden'))
        req_403 = RequestFactory().get('/forbidden-phase3-path/')
        req_403.user = self.user
        with self.assertLogs('car_rental.security', level='WARNING') as cm_403:
            resp_403 = middleware_403(req_403)
        self.assertEqual(resp_403.status_code, 403)
        self.assertIn('Unauthorized HTTP response (403)', '\n'.join(cm_403.output))

        with self.assertLogs('core', level='ERROR') as cm_exc:
            middleware_ok.process_exception(req_403, RuntimeError('boom'))
        self.assertIn('Unhandled exception', '\n'.join(cm_exc.output))

    def test_custom_403_and_404_handlers_and_email_failure_logging(self):
        req_403 = self._make_home_request()
        req_403.user = self.user
        with self.assertLogs('car_rental.security', level='WARNING') as cm_403:
            resp_403 = custom_403_view(req_403, exception=PermissionError('denied'))
        self.assertEqual(resp_403.status_code, 403)
        self.assertIn('عدم دسترسی مجاز', resp_403.content.decode('utf-8'))
        self.assertIn('403 Forbidden handler triggered', '\n'.join(cm_403.output))

        resp_404 = self.client.get('/this-route-does-not-exist-phase4/')
        self.assertEqual(resp_404.status_code, 404)
        self.assertIn('صفحه مورد نظر یافت نشد', resp_404.content.decode('utf-8'))

        # خطا در ارسال ایمیل نباید باعث کرش شود و باید is_sent=False ثبت کند
        self.user.email = 'fail@example.com'
        self.user.save(update_fields=['email'])
        with patch('core.notifications.send_mail', side_effect=OSError('SMTP down')):
            with self.assertLogs('core', level='ERROR'):
                log_entry = send_email_notification(self.user, 'تست خطا', 'متن تست')
        self.assertFalse(log_entry.is_sent)
