from datetime import date
from urllib.parse import urlencode
from django.conf import settings
from django.utils import timezone
from core.jalali import format_jalali_date, format_toman_persian, to_persian_digits
from .models import Car, CarBrand

RECENTLY_VIEWED_LIMIT = 4
PREFERENCE_COOKIE_MAX_AGE = 30 * 24 * 3600  # 30 days
CONSENT_COOKIE_MAX_AGE = 365 * 24 * 3600    # 1 year

ALLOWED_VIEW_MODES = ('grid', 'list')
DEFAULT_VIEW_MODE = 'grid'

SORT_OPTIONS = {
    'newest': ('-created_at', 'جدیدترین'),
    'price_asc': ('daily_price', 'ارزان‌ترین'),
    'price_desc': ('-daily_price', 'گران‌ترین'),
}
DEFAULT_SORT_BY = 'newest'


def build_cookie_kwargs(max_age=PREFERENCE_COOKIE_MAX_AGE):
    """تنظیمات امن مشترک برای کوکی‌های پروژه (سازگار با localhost در DEBUG=True)."""
    return {
        'max_age': max_age,
        'httponly': True,
        'samesite': 'Lax',
        'secure': not settings.DEBUG,
    }


def resolve_view_mode(request):
    """اعتبارسنجی نحوه نمایش لیست خودروها از پارامتر GET یا کوکی با لیست سفید."""
    get_val = request.GET.get('view')
    if get_val in ALLOWED_VIEW_MODES:
        return get_val, True

    cookie_val = request.COOKIES.get('car_view_mode')
    if cookie_val in ALLOWED_VIEW_MODES:
        return cookie_val, False

    return DEFAULT_VIEW_MODE, False


def resolve_sort_by(request):
    """اعتبارسنجی ترتیب مرتب‌سازی خودروها از پارامتر GET یا کوکی با لیست سفید."""
    get_val = request.GET.get('sort')
    if get_val in SORT_OPTIONS:
        return get_val, True

    cookie_val = request.COOKIES.get('car_sort_by')
    if cookie_val in SORT_OPTIONS:
        return cookie_val, False

    return DEFAULT_SORT_BY, False


def record_recently_viewed_car(session, car_id):
    """افزودن شناسه خودرو به ابتدای لیست خودروهای اخیراً مشاهده‌شده در سشن (حداکثر ۴ مورد یکتا)."""
    raw_ids = session.get('recently_viewed_cars', [])
    cleaned_ids = []
    for item in raw_ids if isinstance(raw_ids, list) else []:
        try:
            pk = int(item)
        except (TypeError, ValueError):
            continue
        if pk != int(car_id) and pk not in cleaned_ids:
            cleaned_ids.append(pk)

    cleaned_ids.insert(0, int(car_id))
    session['recently_viewed_cars'] = cleaned_ids[:RECENTLY_VIEWED_LIMIT]


def get_recently_viewed_cars(session, exclude_pk=None):
    """بازیابی خودروهای اخیراً مشاهده‌شده از سشن با حفظ ترتیب بازدید کاربر."""
    raw_ids = session.get('recently_viewed_cars', [])
    if not isinstance(raw_ids, list) or not raw_ids:
        return []

    target_ids = []
    for item in raw_ids:
        try:
            pk = int(item)
        except (TypeError, ValueError):
            continue
        if exclude_pk is not None and pk == int(exclude_pk):
            continue
        if pk not in target_ids:
            target_ids.append(pk)

    if not target_ids:
        return []

    cars_by_id = {
        car.pk: car
        for car in Car.objects.with_related().with_effective_status().filter(pk__in=target_ids)
    }
    return [cars_by_id[pk] for pk in target_ids if pk in cars_by_id]


def save_last_search(session, cleaned_data):
    """ذخیره معیارهای معتبر آخرین جستجوی خودرو در سشن جهت استفاده در رزرو و جستجوهای بعدی."""
    payload = {}
    start_date = cleaned_data.get('start_date')
    end_date = cleaned_data.get('end_date')
    brand = cleaned_data.get('brand')
    capacity = cleaned_data.get('capacity')
    model_query = (cleaned_data.get('model_query') or '').strip()
    min_price = cleaned_data.get('min_price')
    max_price = cleaned_data.get('max_price')

    if start_date:
        payload['start_date'] = start_date.isoformat()
    if end_date:
        payload['end_date'] = end_date.isoformat()
    if brand:
        payload['brand'] = brand.pk
    if capacity:
        payload['capacity'] = int(capacity)
    if model_query:
        payload['model_query'] = model_query
    if min_price is not None:
        payload['min_price'] = str(min_price)
    if max_price is not None:
        payload['max_price'] = str(max_price)

    if payload:
        session['last_search'] = payload


def get_last_search_dates(session):
    """استخراج تاریخ‌های شروع و پایان معتبر از آخرین جستجوی ذخیره‌شده برای پیش‌پر کردن فرم رزرو."""
    last_search = session.get('last_search')
    if not isinstance(last_search, dict):
        return {}

    start_raw = last_search.get('start_date')
    end_raw = last_search.get('end_date')
    if not (start_raw and end_raw):
        return {}

    try:
        start_date = date.fromisoformat(str(start_raw))
        end_date = date.fromisoformat(str(end_raw))
    except ValueError:
        return {}

    today = timezone.localdate()
    if start_date < today or end_date <= start_date:
        return {}

    return {'start_date': start_date, 'end_date': end_date}


def get_last_search_summary(session):
    """تولید خلاصه خوانا و کوئری‌استرینگ بازگردانی برای آخرین جستجوی ذخیره‌شده در سشن."""
    last_search = session.get('last_search')
    if not isinstance(last_search, dict) or not last_search:
        return None

    parts = []
    query_params = {}

    brand_id = last_search.get('brand')
    if brand_id:
        brand = CarBrand.objects.filter(pk=brand_id).first()
        if brand:
            parts.append(f'برند: {brand.name}')
            query_params['brand'] = brand.pk

    if last_search.get('model_query'):
        parts.append(f"مدل: {last_search['model_query']}")
        query_params['model_query'] = last_search['model_query']

    if last_search.get('capacity'):
        parts.append(f"حداقل {to_persian_digits(last_search['capacity'])} نفر")
        query_params['capacity'] = last_search['capacity']

    if last_search.get('min_price'):
        parts.append(f"کف قیمت: {format_toman_persian(last_search['min_price'])} تومان")
        query_params['min_price'] = last_search['min_price']

    if last_search.get('max_price'):
        parts.append(f"سقف قیمت: {format_toman_persian(last_search['max_price'])} تومان")
        query_params['max_price'] = last_search['max_price']

    if last_search.get('start_date') and last_search.get('end_date'):
        j_start = format_jalali_date(last_search['start_date'])
        j_end = format_jalali_date(last_search['end_date'])
        parts.append(f"از {j_start} تا {j_end}")
        query_params['start_date'] = last_search['start_date']
        query_params['end_date'] = last_search['end_date']

    if not parts:
        return None

    return {
        'label': ' | '.join(parts),
        'query_string': urlencode(query_params),
        'raw': last_search,
    }
