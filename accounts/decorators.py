import logging
from functools import wraps
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from core.utils import get_client_ip

security_logger = logging.getLogger('car_rental.security')


def manager_required(
    view_func=None,
    *,
    redirect_to='core:home',
    error_message='دسترسی غیرمجاز: این بخش مخصوص مدیران سامانه است.',
):
    """
    دکوراتور کنترل دسترسی جهت محدود کردن نماها به مدیران سامانه (MANAGER یا سوپریوزر).
    در صورت عدم احراز نقش مدیر، رویداد امنیتی ثبت شده و خطای ۴۰۳ صادر می‌شود.
    """
    def decorator(func):
        @login_required
        @wraps(func)
        def _wrapped_view(request, *args, **kwargs):
            if not getattr(request.user, 'is_manager', False):
                security_logger.warning(
                    f'Unauthorized manager-route access attempt | user={request.user.username} '
                    f'| role={getattr(request.user, "role", "UNKNOWN")} '
                    f'| path={request.path} | ip={get_client_ip(request)}'
                )
                raise PermissionDenied(error_message)
            return func(request, *args, **kwargs)
        return _wrapped_view

    if view_func is not None:
        return decorator(view_func)
    return decorator
