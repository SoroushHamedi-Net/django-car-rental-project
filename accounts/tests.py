from datetime import timedelta
from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.sessions.middleware import SessionMiddleware
from django.test import RequestFactory, TestCase
from django.urls import resolve, reverse
from django.utils import timezone
from .forms import ProfileUpdateForm, UserRegistrationForm, normalize_digits
from .models import CustomUser, VerificationToken
from .views import login_view, profile_view, register_view


class AccountsAuthTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.user_data = {
            'username': 'testcustomer',
            'first_name': 'علی',
            'last_name': 'رضایی',
            'email': 'ali@example.com',
            'phone_number': '09120001122',
            'national_code': '0012345679',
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

    def test_persian_and_arabic_digits_normalize_and_prevent_duplicate_phones(self):
        self.assertEqual(normalize_digits('۰۹۱۲۳۴۵۶۷۸۹'), '09123456789')
        self.assertEqual(normalize_digits('٠٩١٢٣٤٥٦٧٨٩'), '09123456789')

        CustomUser.objects.create_user(
            username='ascii_phone_user',
            password='StrongPass123!',
            phone_number='09123456789',
        )

        # شماره تکراری با ارقام فارسی نباید بتواند یکتایی شماره را دور بزند
        dup_form = UserRegistrationForm(data={
            **self.user_data,
            'username': 'persian_dup_user',
            'phone_number': '۰۹۱۲۳۴۵۶۷۸۹',
        })
        self.assertFalse(dup_form.is_valid())
        self.assertIn('phone_number', dup_form.errors)

        # شماره جدید با ارقام فارسی باید به ASCII نرمال و ذخیره شود
        valid_form = UserRegistrationForm(data={
            **self.user_data,
            'username': 'persian_valid_user',
            'phone_number': '۰۹۱۲۸۸۸۷۷۶۶',
            'national_code': '۰۰۱۲۳۴۵۶۷۹',
        })
        self.assertTrue(valid_form.is_valid(), valid_form.errors)
        created_user = valid_form.save()
        self.assertEqual(created_user.phone_number, '09128887766')
        self.assertEqual(created_user.national_code, '0012345679')

    def test_national_code_checksum_and_identical_digits_validation(self):
        # ارقام تکراری (مثل 1111111111) و رقم کنترل اشتباه باید رد شوند
        for bad_code in ('1111111111', '۰۰۰۰۰۰۰۰۰۰', '0012345678', '1234567890'):
            form = UserRegistrationForm(data={
                **self.user_data,
                'username': f'user_{bad_code}',
                'phone_number': '09127776655',
                'national_code': bad_code,
            })
            self.assertFalse(form.is_valid(), f'Expected {bad_code} to be rejected')
            self.assertIn('national_code', form.errors)

        # در ویرایش پروفایل هم کد ملی معتبر با ارقام فارسی نرمال می‌شود
        user = CustomUser.objects.create_user(
            username='prof_norm',
            password='StrongPass123!',
            phone_number='09126665544',
        )
        prof_form = ProfileUpdateForm(
            data={
                'first_name': 'رضا',
                'last_name': 'کریمی',
                'email': 'reza@example.com',
                'phone_number': '۰۹۱۲۶۶۶۵۵۴۴',
                'national_code': '۰۰۱۲۳۴۵۶۷۹',
            },
            instance=user,
        )
        self.assertTrue(prof_form.is_valid(), prof_form.errors)
        self.assertEqual(prof_form.cleaned_data['phone_number'], '09126665544')
        self.assertEqual(prof_form.cleaned_data['national_code'], '0012345679')


class AccountsPhase3ManagerSessionLoggingTests(TestCase):
    def setUp(self):
        self.customer_verified = CustomUser.objects.create_user(
            username='mgr_cust1',
            password='StrongPassword!123',
            phone_number='09121112233',
            role='CUSTOMER',
            is_email_verified=True,
            is_phone_verified=True,
        )
        self.customer_inactive = CustomUser.objects.create_user(
            username='mgr_cust2',
            password='StrongPassword!123',
            phone_number='09121112244',
            role='CUSTOMER',
            is_active=False,
        )
        self.manager = CustomUser.objects.create_user(
            username='mgr_staff',
            password='StrongPassword!123',
            phone_number='09121112255',
            role='MANAGER',
        )
        self.superuser = CustomUser.objects.create_superuser(
            username='mgr_super',
            email='super@example.com',
            password='StrongPassword!123',
            phone_number='09121112266',
        )

    def test_custom_user_manager_domain_queries_and_chaining(self):
        self.assertEqual(CustomUser.objects.customers().count(), 2)
        self.assertEqual(CustomUser.objects.customers().active_users().count(), 1)
        self.assertEqual(CustomUser.objects.customers().verified_emails().count(), 1)
        self.assertEqual(CustomUser.objects.customers().verified_phones().count(), 1)
        self.assertEqual(CustomUser.objects.managers().count(), 2)
        self.assertIn(self.superuser, CustomUser.objects.managers())

    def test_verification_token_manager_valid_and_expired(self):
        valid_token = VerificationToken.objects.create(
            user=self.customer_verified,
            token='123456',
            token_type='SMS',
        )
        used_token = VerificationToken.objects.create(
            user=self.customer_verified,
            token='654321',
            token_type='SMS',
            is_used=True,
        )
        expired_token = VerificationToken.objects.create(
            user=self.customer_verified,
            token='old-email-token',
            token_type='EMAIL',
            expires_at=timezone.now() - timedelta(hours=1),
        )

        valid_qs = VerificationToken.objects.for_user(self.customer_verified).valid()
        self.assertEqual(list(valid_qs), [valid_token])
        expired_qs = VerificationToken.objects.for_user(self.customer_verified).expired()
        self.assertCountEqual(list(expired_qs), [used_token, expired_token])
        self.assertEqual(VerificationToken.objects.by_type('EMAIL').count(), 1)

    def test_login_remember_me_controls_session_expiry(self):
        # بدون تیک مرا به خاطر بسپار: انقضا با بستن مرورگر
        resp_no_remember = self.client.post(
            reverse('accounts:login'),
            data={'username': 'mgr_cust1', 'password': 'StrongPassword!123'},
        )
        self.assertEqual(resp_no_remember.status_code, 302)
        self.assertTrue(self.client.session.get_expire_at_browser_close())

        self.client.post(reverse('accounts:logout'))

        # با تیک مرا به خاطر بسپار: سشن ماندگار (۱۴ روز)
        resp_remember = self.client.post(
            reverse('accounts:login'),
            data={'username': 'mgr_cust1', 'password': 'StrongPassword!123', 'remember_me': 'on'},
        )
        self.assertEqual(resp_remember.status_code, 302)
        self.assertFalse(self.client.session.get_expire_at_browser_close())
        self.assertEqual(self.client.session.get_expiry_age(), settings.SESSION_COOKIE_AGE)

    def test_security_logging_on_login_failed_login_logout_and_forbidden_route(self):
        secret_pw = 'StrongPassword!123'
        wrong_pw = 'WrongSecretPassword!999'

        # ورود ناموفق (با RequestFactory برای جلوگیری از باگ copy(context) در Python 3.14)
        factory = RequestFactory()
        fail_req = factory.post(
            reverse('accounts:login'),
            data={'username': 'mgr_cust1', 'password': wrong_pw},
        )
        SessionMiddleware(lambda r: None).process_request(fail_req)
        fail_req.session.save()
        MessageMiddleware(lambda r: None).process_request(fail_req)
        fail_req.user = AnonymousUser()

        with self.assertLogs('car_rental.security', level='WARNING') as cm_fail:
            fail_resp = login_view(fail_req)
        self.assertEqual(fail_resp.status_code, 200)
        joined_fail = '\n'.join(cm_fail.output)
        self.assertIn('Failed login attempt', joined_fail)
        self.assertIn('mgr_cust1', joined_fail)
        self.assertNotIn(wrong_pw, joined_fail)

        # ورود موفق و دسترسی غیرمجاز مشتری به مسیر مدیر و خروج
        with self.assertLogs('car_rental.security', level='INFO') as cm_sec:
            self.client.post(
                reverse('accounts:login'),
                data={'username': 'mgr_cust1', 'password': secret_pw, 'remember_me': 'on'},
            )
            self.client.get(reverse('fleet:manager_car_list'))
            self.client.post(reverse('accounts:logout'))
        joined_sec = '\n'.join(cm_sec.output)
        self.assertIn('Login success', joined_sec)
        self.assertIn('Unauthorized manager-route access attempt', joined_sec)
        self.assertIn('Logout success', joined_sec)
        self.assertNotIn(secret_pw, joined_sec)
