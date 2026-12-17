import ipaddress
import logging
import re
from django.conf import settings

_SENSITIVE_PATH_PATTERNS = [
    (re.compile(r'(/accounts/verify-email/)[^/\s"\'?]+(/|$|\s|"|\'|\?)'), r'\1<redacted>\2'),
]


def _normalize_ip(raw_ip):
    if not raw_ip:
        return None
    candidate = str(raw_ip).strip()
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def get_client_ip(request):
    """
    استخراج امن نشانی IP کاربر:
    - در اتصال مستقیم همیشه از REMOTE_ADDR استفاده می‌شود.
    - هدر X-Forwarded-For فقط زمانی بررسی می‌شود که REMOTE_ADDR در فهرست TRUSTED_PROXY_IPS باشد.
    """
    if request is None:
        return 'unknown'

    remote_raw = (request.META.get('REMOTE_ADDR') or '').strip()
    remote_ip = _normalize_ip(remote_raw) or remote_raw or 'unknown'

    trusted_proxies = set(getattr(settings, 'TRUSTED_PROXY_IPS', ()) or ())
    if remote_ip not in trusted_proxies:
        return remote_ip

    forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if not forwarded_for:
        return remote_ip

    hops = [part.strip() for part in forwarded_for.split(',') if part.strip()]
    for hop in reversed(hops):
        normalized = _normalize_ip(hop)
        if not normalized:
            continue
        if normalized not in trusted_proxies:
            return normalized
    return remote_ip


def sanitize_log_text(text):
    """پاک‌سازی مسیرها و توکن‌های حساس درون متن لاگ‌ها (شامل لاگ دسترسی django.server)."""
    if not text:
        return text
    sanitized = str(text)
    for pattern, repl in _SENSITIVE_PATH_PATTERNS:
        sanitized = pattern.sub(repl, sanitized)
    return sanitized


def sanitize_log_path(path):
    """پاک‌سازی توکن‌های حساس درون مسیرهای URL پیش از ثبت در لاگ‌ها."""
    if not path:
        return ''
    sanitized = str(path).split('?', 1)[0]
    return sanitize_log_text(sanitized)


class SensitivePathRedactionFilter(logging.Filter):
    """فیلتر logging برای پوشاندن توکن‌های مسیر تأیید در لاگ دسترسی سرور و خطاها."""

    def filter(self, record):
        if isinstance(record.msg, str):
            record.msg = sanitize_log_text(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    sanitize_log_text(arg) if isinstance(arg, str) else arg
                    for arg in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: (sanitize_log_text(v) if isinstance(v, str) else v)
                    for k, v in record.args.items()
                }
        return True


def mask_email(email):
    if not email or '@' not in email:
        return '<hidden>'
    local, domain = email.split('@', 1)
    prefix = local[:1] if local else ''
    return f'{prefix}***@{domain}'


def mask_phone(phone):
    if not phone:
        return '<hidden>'
    cleaned = str(phone).strip()
    if len(cleaned) <= 4:
        return '***'
    return f'{cleaned[:4]}***{cleaned[-2:]}'
