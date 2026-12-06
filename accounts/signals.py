import logging
from django.contrib.auth.signals import user_login_failed
from django.dispatch import receiver
from core.utils import get_client_ip

security_logger = logging.getLogger('car_rental.security')


@receiver(user_login_failed)
def log_failed_login(sender, credentials, request, **kwargs):
    """ثبت تلاش‌های ناموفق ورود در لاگ امنیتی بدون ثبت رمز عبور."""
    username = credentials.get('username', 'unknown') if credentials else 'unknown'
    ip = get_client_ip(request)
    path = request.path if request is not None else 'N/A'
    security_logger.warning(
        f'Failed login attempt | username={username} | ip={ip} | path={path}'
    )
