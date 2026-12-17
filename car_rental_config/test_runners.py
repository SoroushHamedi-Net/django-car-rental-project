from django.test import Client, SimpleTestCase
from django.test.client import MULTIPART_CONTENT
from django.test.runner import DiscoverRunner


class HttpsDefaultClient(Client):
    """
    کلاینت آزمایشی پیش‌فرض HTTPS برای اجرای تست‌ها با تنظیمات شبه‌تولید (SECURE_SSL_REDIRECT=True).
    تست‌های ریدایرکت HTTP->HTTPS با ارسال صریح secure=False همچنان رفتار انتقال را می‌آزمایند.
    """

    def get(self, path, data=None, follow=False, secure=True, *, headers=None, **extra):
        return super().get(path, data=data, follow=follow, secure=secure, headers=headers, **extra)

    def post(self, path, data=None, content_type=MULTIPART_CONTENT, follow=False, secure=True, *, headers=None, **extra):
        return super().post(path, data=data, content_type=content_type, follow=follow, secure=secure, headers=headers, **extra)

    def head(self, path, data=None, follow=False, secure=True, *, headers=None, **extra):
        return super().head(path, data=data, follow=follow, secure=secure, headers=headers, **extra)

    def options(self, path, data='', content_type='application/octet-stream', follow=False, secure=True, *, headers=None, **extra):
        return super().options(path, data=data, content_type=content_type, follow=follow, secure=secure, headers=headers, **extra)

    def put(self, path, data='', content_type='application/octet-stream', follow=False, secure=True, *, headers=None, **extra):
        return super().put(path, data=data, content_type=content_type, follow=follow, secure=secure, headers=headers, **extra)

    def patch(self, path, data='', content_type='application/octet-stream', follow=False, secure=True, *, headers=None, **extra):
        return super().patch(path, data=data, content_type=content_type, follow=follow, secure=secure, headers=headers, **extra)

    def delete(self, path, data='', content_type='application/octet-stream', follow=False, secure=True, *, headers=None, **extra):
        return super().delete(path, data=data, content_type=content_type, follow=follow, secure=secure, headers=headers, **extra)


class HttpsTestRunner(DiscoverRunner):
    """اجراکننده تست با کلاینت پیش‌فرض HTTPS بدون تضعیف تنظیمات امنیتی settings_test."""

    def run_suite(self, suite, **kwargs):
        original_client_class = SimpleTestCase.client_class
        SimpleTestCase.client_class = HttpsDefaultClient
        try:
            return super().run_suite(suite, **kwargs)
        finally:
            SimpleTestCase.client_class = original_client_class
