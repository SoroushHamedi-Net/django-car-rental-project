import logging
from django.contrib.auth.signals import user_login_failed
from django.db.models.signals import post_migrate, post_save
from django.dispatch import receiver
from core.utils import get_client_ip
from .models import CustomUser
from .permissions import ensure_groups_and_permissions, sync_user_groups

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


@receiver(post_save, sender=CustomUser)
def sync_custom_user_permissions_group(sender, instance, created=False, raw=False, update_fields=None, **kwargs):
    """همگام‌سازی خودکار گروه مجوزهای جنگو با نقش کاربر پس از ایجاد یا تغییر نقش/سطح دسترسی."""
    if raw:
        return
    if not created and update_fields is not None and not {'role', 'is_superuser'}.intersection(update_fields):
        return
    sync_user_groups(instance)


@receiver(post_migrate)
def setup_default_groups_on_migrate(sender, **kwargs):
    """اطمینان از تعریف گروه‌های Managers و Customers پس از اجرای مایگریشن‌ها."""
    if getattr(sender, 'name', '') in ('accounts', 'fleet', 'rentals', 'core'):
        ensure_groups_and_permissions()
