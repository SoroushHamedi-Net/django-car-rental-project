from io import StringIO
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.sessions.middleware import SessionMiddleware
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import RequestFactory, TestCase, override_settings
from django.urls import resolve, reverse
from fleet.models import Car
from .views import home_view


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
        out = StringIO()
        call_command('seed_data', stdout=out)
        output_text = out.getvalue()
        self.assertIn('SEED_ADMIN_PASSWORD', output_text)
        self.assertIn('SEED_CUSTOMER_PASSWORD', output_text)

        first_count = Car.objects.count()
        self.assertEqual(first_count, 10)
        self.assertFalse(Car.objects.filter(year__lt=2000).exists())

        # اجرای مجدد نباید رکورد تکراری بسازد
        call_command('seed_data', stdout=out)
        self.assertEqual(Car.objects.count(), first_count)

    @override_settings(DEBUG=False)
    def test_seed_data_allows_execution_with_force_flag(self):
        out = StringIO()
        call_command('seed_data', force=True, stdout=out)
        self.assertEqual(Car.objects.count(), 10)
