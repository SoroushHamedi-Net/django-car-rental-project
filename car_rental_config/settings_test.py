"""
تنظیمات مستقل اجرای تست‌های خودکار در حالت شبه‌تولید (DEBUG=False) روی PostgreSQL.
این فایل امنیت SSL/Cookie را فعال نگه می‌دارد؛ تست‌های کلاینت با HTTPS (secure=True)
و تست‌های امنیتی redirect به HTTPS هر دو به‌صورت شفاف قابل اجرا هستند.
"""
from .settings import *  # noqa: F401, F403

DEBUG = False
ALLOWED_HOSTS = ['testserver', 'localhost', '127.0.0.1']

SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
# SECURE_HSTS_PRELOAD عمداً فعال نشده است (فقط برای دامنه‌های عمومی دائماً HTTPS مناسب است).

EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
TEST_RUNNER = 'car_rental_config.test_runners.HttpsTestRunner'
