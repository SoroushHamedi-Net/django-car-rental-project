from django.conf import settings


def local_demo_notice(request):
    """
    ارائه پیام راهنمای «حالت تست محلی» در زمان فعال بودن DEBUG
    برای نمایش لینک تأیید ایمیل یا کد ۶ رقمی OTP بدون نیاز به سرویس‌دهنده خارجی.
    """
    if not settings.DEBUG or not hasattr(request, 'session'):
        return {'local_demo_notice': None}

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return {'local_demo_notice': None}

    if request.path.startswith(('/static/', '/media/', '/favicon.ico')):
        return {'local_demo_notice': None}

    notice = request.session.pop('local_demo_notice', None)
    return {'local_demo_notice': notice}
