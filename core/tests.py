from io import StringIO
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.sessions.middleware import SessionMiddleware
from django.core.management import call_command
from django.test import RequestFactory, TestCase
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

    def test_seed_data_populates_consistent_gregorian_years_idempotently(self):
        out = StringIO()
        call_command('seed_data', stdout=out)
        first_count = Car.objects.count()
        self.assertEqual(first_count, 10)
        self.assertFalse(Car.objects.filter(year__lt=2000).exists())

        # اجرای مجدد نباید رکورد تکراری بسازد
        call_command('seed_data', stdout=out)
        self.assertEqual(Car.objects.count(), first_count)
