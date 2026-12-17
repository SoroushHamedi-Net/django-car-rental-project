import logging
import time
from .utils import get_client_ip, sanitize_log_path

logger = logging.getLogger('core')
security_logger = logging.getLogger('car_rental.security')

SLOW_REQUEST_THRESHOLD_MS = 1000.0


class RequestLoggingMiddleware:
    """
    میدل‌ویر ثبت لاگ درخواست‌ها، خطاهای ۴xx/۵xx، درخواست‌های کند و استثناهای کنترل‌نشده
    همراه با پاک‌سازی توکن‌های حساس درون مسیر URL.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start_time = time.perf_counter()
        response = self.get_response(request)
        duration_ms = (time.perf_counter() - start_time) * 1000.0

        raw_path = request.path
        if raw_path.startswith(('/static/', '/media/', '/favicon.ico')):
            return response

        safe_path = sanitize_log_path(raw_path)
        user = getattr(request, 'user', None)
        username = user.username if getattr(user, 'is_authenticated', False) else 'anonymous'
        ip = get_client_ip(request)
        status_code = response.status_code

        msg = (
            f'HTTP {request.method} {safe_path} -> {status_code} '
            f'| user={username} | ip={ip} | duration={duration_ms:.1f}ms'
        )

        if status_code >= 500:
            logger.error(msg)
        elif status_code in (401, 403):
            logger.warning(msg)
            security_logger.warning(
                f'Unauthorized HTTP response ({status_code}) on {request.method} {safe_path} '
                f'by user={username} from ip={ip}'
            )
        elif status_code >= 400:
            logger.warning(msg)
        elif duration_ms >= SLOW_REQUEST_THRESHOLD_MS:
            logger.warning(f'Slow request detected: {msg}')
        else:
            logger.info(msg)

        return response

    def process_exception(self, request, exception):
        user = getattr(request, 'user', None)
        username = user.username if getattr(user, 'is_authenticated', False) else 'anonymous'
        ip = get_client_ip(request)
        safe_path = sanitize_log_path(getattr(request, 'path', ''))
        logger.exception(
            f'Unhandled exception on {request.method} {safe_path} '
            f'| user={username} | ip={ip}: {exception}'
        )
        return None
