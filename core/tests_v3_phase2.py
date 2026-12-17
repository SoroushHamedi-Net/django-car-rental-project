from datetime import date, datetime, timedelta
from decimal import Decimal
import re
from zoneinfo import ZoneInfo

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from core.jalali import (
    format_jalali_date,
    format_jalali_datetime,
    format_toman_persian,
    parse_rental_date_input,
    to_ascii_digits,
    to_persian_digits,
)
from fleet.forms import CarForm, CarSearchFilterForm
from fleet.models import Car, CarBrand
from rentals.forms import RentalRequestForm
from rentals.models import MAX_ADVANCE_DAYS, MAX_RENTAL_DAYS, RentalContract


class V3Phase2JalaliAndLocalizationTests(TestCase):
    def setUp(self):
        self.customer = CustomUser.objects.create_user(
            username='v3_p2_cust',
            email='v3_p2_cust@example.com',
            phone_number='09128200001',
            password='StrongPassword!123',
            role='CUSTOMER',
        )
        self.brand = CarBrand.objects.create(name='تویوتا', country='ژاپن')
        self.car = Car.objects.create(
            brand=self.brand,
            model_name='Corolla',
            year=2023,
            daily_price=Decimal('9500000'),
            capacity=5,
            status='AVAILABLE',
            pickup_address='تبریز، ولیعصر، میدان معلم',
            latitude=38.0666,
            longitude=46.3414,
        )

    def test_n_persian_digit_normalization_and_formatting(self):
        self.assertEqual(to_ascii_digits('۰۹۱۲۳۴۵۶۷۸۹'), '09123456789')
        self.assertEqual(to_ascii_digits('١٤٠٥/٠٩/٢٥'), '1405/09/25')
        self.assertEqual(to_persian_digits('2023'), '۲۰۲۳')
        self.assertEqual(format_toman_persian(9500000), '۹٬۵۰۰٬۰۰۰')
        self.assertEqual(format_toman_persian(0), '۰')

    def test_o_p_jalali_gregorian_conversion_leap_years_nowruz_and_tehran_tz(self):
        # سال ۱۴۰۳ کبیسه است (اسفند ۳۰ روزه) -> ۱۴۰۳/۱۲/۳۰ برابر با ۲۰۲۵-۰۳-۲۰
        self.assertEqual(parse_rental_date_input('۱۴۰۳/۱۲/۳۰'), date(2025, 3, 20))
        self.assertEqual(format_jalali_date(date(2025, 3, 20)), '۱۴۰۳/۱۲/۳۰')

        # نوروز ۱۴۰۴: ۱۴۰۴/۰۱/۰۱ برابر با ۲۰۲۵-۰۳-۲۱
        self.assertEqual(parse_rental_date_input('1404/01/01'), date(2025, 3, 21))
        self.assertEqual(format_jalali_date(date(2025, 3, 21)), '۱۴۰۴/۰۱/۰۱')

        # سال ۱۴۰۴ غیرکبیسه است (اسفند ۲۹ روزه) -> ۱۴۰۴/۱۲/۲۹ برابر با ۲۰۲۶-۰۳-۲۰ و ۱۴۰۵/۰۱/۰۱ برابر با ۲۰۲۶-۰۳-۲۱
        self.assertEqual(parse_rental_date_input('۱۴۰۴/۱۲/۲۹'), date(2026, 3, 20))
        self.assertEqual(parse_rental_date_input('۱۴۰۵/۰۱/۰۱'), date(2026, 3, 21))
        with self.assertRaises(ValueError):
            parse_rental_date_input('۱۴۰۴/۱۲/۳۰')

        # تبدیل زمان با منطقه زمانی Asia/Tehran (۲۲:۰۰ UTC در ۲۰ مارس برابر با ۰۱:۳۰ بامداد ۲۱ مارس / ۱ فروردین ۱۴۰۵ در تهران)
        utc_dt = datetime(2026, 3, 20, 22, 0, tzinfo=ZoneInfo('UTC'))
        self.assertEqual(format_jalali_datetime(utc_dt), '۱۴۰۵/۰۱/۰۱ - ۰۱:۳۰')

    def test_q_invalid_jalali_inputs_rejected_cleanly(self):
        bad_inputs = [
            '۱۴۰۵/۰۷/۳۱',  # مهر ۳۰ روزه است
            '۱۴۰۴/۱۲/۳۰',  # اسفند سال غیرکبیسه
            '۱۴۰۵/۱۳/۰۱',  # ماه نامعتبر
            '۱۴۰۵/۰۰/۱۰',  # ماه صفر
            '۱۴۰۵/۰۱/۰۰',  # روز صفر
            'not-a-date',
        ]
        today_j = format_jalali_date(timezone.localdate() + timedelta(days=2))
        for bad in bad_inputs:
            sf = CarSearchFilterForm(data={'start_date': bad, 'end_date': today_j})
            self.assertFalse(sf.is_valid(), f'Search form accepted invalid Jalali date: {bad}')
            self.assertIn('start_date', sf.errors)

            rf = RentalRequestForm(
                data={'start_date': bad, 'end_date': today_j},
                car=self.car,
                user=self.customer,
            )
            self.assertFalse(rf.is_valid(), f'Rental form accepted invalid Jalali date: {bad}')
            self.assertIn('start_date', rf.errors)

    def test_r_duration_and_advance_boundaries_with_jalali_inputs(self):
        today = timezone.localdate()
        cases = [
            (today + timedelta(days=1), today + timedelta(days=1), False),
            (today + timedelta(days=1), today + timedelta(days=2), True),
            (today + timedelta(days=1), today + timedelta(days=1 + MAX_RENTAL_DAYS), True),
            (today + timedelta(days=1), today + timedelta(days=2 + MAX_RENTAL_DAYS), False),
            (today + timedelta(days=MAX_ADVANCE_DAYS), today + timedelta(days=MAX_ADVANCE_DAYS + 1), True),
            (today + timedelta(days=MAX_ADVANCE_DAYS + 1), today + timedelta(days=MAX_ADVANCE_DAYS + 2), False),
        ]
        for start_g, end_g, expected in cases:
            start_j = format_jalali_date(start_g)
            end_j = format_jalali_date(end_g)
            sf = CarSearchFilterForm(data={'start_date': start_j, 'end_date': end_j})
            rf = RentalRequestForm(
                data={'start_date': start_j, 'end_date': end_j},
                car=self.car,
                user=self.customer,
            )
            self.assertEqual(sf.is_valid(), expected, (start_j, end_j, sf.errors))
            self.assertEqual(rf.is_valid(), expected, (start_j, end_j, rf.errors))
            if expected:
                self.assertEqual(rf.cleaned_data['start_date'], start_g)
                self.assertEqual(rf.cleaned_data['end_date'], end_g)

    def test_s_gregorian_manufacturing_years_with_persian_digits_and_ui_rendering(self):
        # پذیرش سال میلادی با ارقام فارسی در فرم خودرو
        ok_form = CarForm(data={
            'brand': self.brand.pk,
            'model_name': 'Camry',
            'year': '۲۰۲۴',
            'daily_price': '۵٬۰۰۰٬۰۰۰',
            'capacity': '۵',
            'status': 'AVAILABLE',
            'pickup_address': 'تهران، ونک',
        })
        self.assertTrue(ok_form.is_valid(), ok_form.errors)
        self.assertEqual(ok_form.cleaned_data['year'], 2024)
        self.assertEqual(ok_form.cleaned_data['daily_price'], Decimal('5000000'))
        self.assertEqual(ok_form.cleaned_data['capacity'], 5)

        # رد سال شمسی حتی با ارقام فارسی
        jalali_year_form = CarForm(data={
            'brand': self.brand.pk,
            'model_name': 'Camry',
            'year': '۱۴۰۳',
            'daily_price': '۵۰۰۰۰۰۰',
            'capacity': '۵',
            'status': 'AVAILABLE',
            'pickup_address': 'تهران',
        })
        self.assertFalse(jalali_year_form.is_valid())
        self.assertIn('year', jalali_year_form.errors)

        # نمایش سال میلادی با ارقام فارسی (۲۰۲۳) و نرخ با جداکننده ٬ در جزئیات خودرو و فهرست
        detail_html = self.client.get(reverse('fleet:car_detail', args=[self.car.pk])).content.decode('utf-8')
        self.assertIn('۲۰۲۳', detail_html)
        self.assertIn('۹٬۵۰۰٬۰۰۰', detail_html)
        self.assertIn('jalali-datepicker.js', detail_html)
        # آدرس و شناسه‌های فنی دست‌نخورده بمانند
        self.assertIn(f'#{self.car.pk}', detail_html)
        self.assertIn('v3_p2_cust' if False else '46.3414', detail_html)

    def test_jalali_booking_flow_stores_standard_gregorian_dates_in_postgres(self):
        today = timezone.localdate()
        start_g = today + timedelta(days=3)
        end_g = today + timedelta(days=6)
        start_j = format_jalali_date(start_g)
        end_j = format_jalali_date(end_g)

        self.client.force_login(self.customer)
        detail_html = self.client.get(reverse('fleet:car_detail', args=[self.car.pk])).content.decode('utf-8')
        qt_match = re.search(r'name="quote_token"[^>]*value="([^"]+)"', detail_html)
        self.assertIsNotNone(qt_match)

        resp = self.client.post(
            reverse('rentals:create_request', args=[self.car.pk]),
            data={
                'start_date': start_j,
                'end_date': end_j,
                'expected_daily_rate': '9500000',
                'quote_token': qt_match.group(1),
            },
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.url, reverse('rentals:my_rentals'))

        contract = RentalContract.objects.get(customer=self.customer)
        self.assertEqual(contract.start_date, start_g)
        self.assertEqual(contract.end_date, end_g)
        self.assertEqual(contract.total_price, Decimal('28500000'))

        # بررسی نمایش تاریخ شمسی و مبلغ فارسی در صفحه رزروهای من
        my_html = self.client.get(reverse('rentals:my_rentals')).content.decode('utf-8')
        self.assertIn(start_j, my_html)
        self.assertIn(end_j, my_html)
        self.assertIn('۲۸٬۵۰۰٬۰۰۰', my_html)
        self.assertIn('۳ روز', my_html)
