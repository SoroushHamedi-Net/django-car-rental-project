from functools import wraps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect


def manager_required(view_func=None, *, redirect_to='core:home', error_message='دسترسی غیرمجاز: این بخش مخصوص مدیران سامانه است.'):
    """
    دکوراتور کنترل دسترسی جهت محدود کردن نماها به مدیران سامانه (MANAGER یا سوپریوزر).
    """
    def decorator(func):
        @login_required
        @wraps(func)
        def _wrapped_view(request, *args, **kwargs):
            if not getattr(request.user, 'is_manager', False):
                messages.error(request, error_message)
                return redirect(redirect_to)
            return func(request, *args, **kwargs)
        return _wrapped_view

    if view_func is not None:
        return decorator(view_func)
    return decorator
