from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.sessions.middleware import SessionMiddleware
from django.test import RequestFactory, TestCase
from django.urls import resolve, reverse
from .models import CustomUser
from .views import profile_view, register_view


class AccountsAuthTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.user_data = {
            'username': 'testcustomer',
            'first_name': 'علی',
            'last_name': 'رضایی',
            'email': 'ali@example.com',
            'phone_number': '09120001122',
            'national_code': '0012345678',
            'password1': 'StrongPass123!',
            'password2': 'StrongPass123!',
        }

    def _attach_middleware(self, request, user=None):
        SessionMiddleware(lambda r: None).process_request(request)
        request.session.save()
        MessageMiddleware(lambda r: None).process_request(request)
        request.user = user or AnonymousUser()
        return request

    def test_register_page_renders_password_fields_without_role_selector(self):
        url = reverse('accounts:register')
        self.assertEqual(resolve(url).func, register_view)
        request = self._attach_middleware(self.factory.get(url))
        response = register_view(request)
        self.assertEqual(response.status_code, 200)
        html = response.content.decode('utf-8')
        self.assertIn('name="password1"', html)
        self.assertIn('name="password2"', html)
        self.assertNotIn('name="role"', html)

    def test_register_forces_customer_role_even_if_tampered(self):
        payload = {**self.user_data, 'role': 'MANAGER'}
        response = self.client.post(reverse('accounts:register'), data=payload)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('core:home'))
        user = CustomUser.objects.get(username='testcustomer')
        self.assertEqual(user.role, 'CUSTOMER')
        self.assertFalse(user.is_manager)

    def test_register_rejects_invalid_phone_and_national_code(self):
        payload = {**self.user_data, 'phone_number': 'abc', 'national_code': '123'}
        request = self._attach_middleware(self.factory.post(reverse('accounts:register'), data=payload))
        response = register_view(request)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(CustomUser.objects.filter(username='testcustomer').exists())

    def test_login_blocks_external_open_redirect(self):
        user = CustomUser.objects.create_user(
            username='loginuser',
            password='StrongPass123!',
            phone_number='09120009988',
        )
        response = self.client.post(
            f"{reverse('accounts:login')}?next=https://evil.example.com/phish",
            data={'username': user.username, 'password': 'StrongPass123!'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('core:home'))

    def test_login_allows_safe_local_next_redirect(self):
        user = CustomUser.objects.create_user(
            username='loginuser2',
            password='StrongPass123!',
            phone_number='09120009977',
        )
        target = reverse('fleet:car_list')
        response = self.client.post(
            f"{reverse('accounts:login')}?next={target}",
            data={'username': user.username, 'password': 'StrongPass123!'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, target)

    def test_logout_requires_post(self):
        user = CustomUser.objects.create_user(
            username='logoutuser',
            password='StrongPass123!',
            phone_number='09120007766',
        )
        self.client.force_login(user)
        get_resp = self.client.get(reverse('accounts:logout'))
        self.assertEqual(get_resp.status_code, 405)
        post_resp = self.client.post(reverse('accounts:logout'))
        self.assertEqual(post_resp.status_code, 302)
        self.assertEqual(post_resp.url, reverse('core:home'))

    def test_profile_update_validates_phone_and_national_code(self):
        user = CustomUser.objects.create_user(
            username='profuser',
            password='StrongPass123!',
            first_name='سارا',
            last_name='احمدی',
            email='sara@example.com',
            phone_number='09120005544',
        )
        request = self._attach_middleware(
            self.factory.post(
                reverse('accounts:profile'),
                data={
                    'first_name': 'سارا',
                    'last_name': 'احمدی',
                    'email': 'sara@example.com',
                    'phone_number': '123',
                    'national_code': '999',
                },
            ),
            user=user,
        )
        bad_resp = profile_view(request)
        self.assertEqual(bad_resp.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.phone_number, '09120005544')
