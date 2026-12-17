from django.contrib.auth.models import Group, Permission
from django.db import OperationalError, ProgrammingError

MANAGERS_GROUP_NAME = 'Managers'
CUSTOMERS_GROUP_NAME = 'Customers'

CUSTOMER_PERMISSION_SPECS = [
    ('fleet', 'view_car'),
    ('fleet', 'view_carbrand'),
    ('rentals', 'add_rentalcontract'),
    ('rentals', 'view_rentalcontract'),
    ('rentals', 'change_rentalcontract'),
]

MANAGER_PERMISSION_SPECS = CUSTOMER_PERMISSION_SPECS + [
    ('fleet', 'add_car'),
    ('fleet', 'change_car'),
    ('fleet', 'delete_car'),
    ('fleet', 'can_manage_fleet'),
    ('fleet', 'add_carbrand'),
    ('fleet', 'change_carbrand'),
    ('rentals', 'can_review_rental'),
    ('rentals', 'can_complete_rental'),
    ('core', 'view_notificationlog'),
]


def _resolve_permissions(specs):
    perms = []
    for app_label, codename in specs:
        perm = Permission.objects.filter(
            content_type__app_label=app_label,
            codename=codename,
        ).first()
        if perm is not None:
            perms.append(perm)
    return perms


def ensure_groups_and_permissions():
    """
    ایجاد و همگام‌سازی گروه‌های کاربری Managers و Customers با مجوزهای واقعی جنگو
    به صورت کاملاً idempotent (فقط هنگام migrate یا راه‌اندازی اولیه).
    """
    try:
        managers_group, _ = Group.objects.get_or_create(name=MANAGERS_GROUP_NAME)
        customers_group, _ = Group.objects.get_or_create(name=CUSTOMERS_GROUP_NAME)

        customer_perms = _resolve_permissions(CUSTOMER_PERMISSION_SPECS)
        manager_perms = _resolve_permissions(MANAGER_PERMISSION_SPECS)

        if customer_perms:
            customers_group.permissions.set(customer_perms)
        if manager_perms:
            managers_group.permissions.set(manager_perms)
        return managers_group, customers_group
    except (OperationalError, ProgrammingError):
        return None, None


def _get_or_init_groups():
    """دریافت گروه‌های موجود بدون بازنویسی مجوزهای آن‌ها؛ تنها در نبود گروه ایجاد می‌شوند."""
    try:
        managers_group = Group.objects.filter(name=MANAGERS_GROUP_NAME).first()
        customers_group = Group.objects.filter(name=CUSTOMERS_GROUP_NAME).first()
        if managers_group is None or customers_group is None:
            return ensure_groups_and_permissions()
        return managers_group, customers_group
    except (OperationalError, ProgrammingError):
        return None, None


def sync_user_groups(user):
    """
    تخصیص خودکار عضویت گروه بر اساس نقش کاربر (MANAGER یا CUSTOMER)
    بدون بازنویسی یا تنظیم مجدد مجوزهای گروه.
    """
    if user is None or not getattr(user, 'pk', None):
        return

    managers_group, customers_group = _get_or_init_groups()
    if managers_group is None or customers_group is None:
        return

    if getattr(user, 'is_manager', False):
        user.groups.remove(customers_group)
        user.groups.add(managers_group)
    else:
        user.groups.remove(managers_group)
        user.groups.add(customers_group)

    # پاک‌سازی کش مجوزهای نمونه در حافظه تا بررسی بعدی دقیق باشد
    for attr in ('_perm_cache', '_user_perm_cache', '_group_perm_cache'):
        if hasattr(user, attr):
            delattr(user, attr)
