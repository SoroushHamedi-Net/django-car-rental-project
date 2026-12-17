import logging
from django.contrib.auth.signals import user_login_failed
from django.db.models.signals import post_migrate, post_save, pre_save
from django.dispatch import receiver
from core.utils import get_client_ip
from .models import CustomUser, VerificationToken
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


@receiver(pre_save, sender=CustomUser)
def capture_previous_role_state(sender, instance, raw=False, update_fields=None, **kwargs):
    """ذخیره موقت نقش و اطلاعات تماس قبلی و بازنشانی پرچم تأیید در صورت تغییر واقعی ایمیل یا تلفن."""
    if raw or not instance.pk:
        instance._role_or_super_changed = True
        instance._email_changed = False
        instance._phone_changed = False
        return
    prev = CustomUser.objects.filter(pk=instance.pk).values(
        'role', 'is_superuser', 'email', 'phone_number'
    ).first()
    if prev is None:
        instance._role_or_super_changed = True
        instance._email_changed = False
        instance._phone_changed = False
    else:
        fields_set = set(update_fields) if update_fields is not None else None
        checking_email = fields_set is None or 'email' in fields_set
        checking_phone = fields_set is None or 'phone_number' in fields_set
        instance._role_or_super_changed = (
            prev['role'] != instance.role or prev['is_superuser'] != instance.is_superuser
        )
        instance._email_changed = checking_email and (
            (prev['email'] or '').strip().lower() != (instance.email or '').strip().lower()
        )
        instance._phone_changed = checking_phone and (
            (prev['phone_number'] or '').strip() != (instance.phone_number or '').strip()
        )
        if instance._email_changed:
            instance.is_email_verified = False
        if instance._phone_changed:
            instance.is_phone_verified = False


@receiver(post_save, sender=CustomUser)
def sync_custom_user_permissions_group(sender, instance, created=False, raw=False, update_fields=None, **kwargs):
    """همگام‌سازی عضویت گروه و ابطال توکن‌های قدیمی در صورت تغییر واقعی ایمیل یا تلفن."""
    if raw:
        return
    if not created:
        if getattr(instance, '_email_changed', False):
            VerificationToken.objects.for_user(instance).by_type('EMAIL').filter(is_used=False).update(is_used=True)
        if getattr(instance, '_phone_changed', False):
            VerificationToken.objects.for_user(instance).by_type('SMS').filter(is_used=False).update(is_used=True)
        if update_fields is not None and not {'role', 'is_superuser'}.intersection(update_fields):
            return
        if not getattr(instance, '_role_or_super_changed', True):
            return
    sync_user_groups(instance)


@receiver(post_migrate)
def setup_default_groups_on_migrate(sender, **kwargs):
    """اطمینان از تعریف گروه‌های Managers و Customers پس از اجرای مایگریشن‌ها."""
    if getattr(sender, 'name', '') in ('accounts', 'fleet', 'rentals', 'core'):
        ensure_groups_and_permissions()
