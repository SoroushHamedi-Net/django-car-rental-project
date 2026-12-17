import re
from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import CustomUser, VerificationToken


_DIGIT_TRANSLATION_TABLE = str.maketrans(
    '۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩',
    '01234567890123456789',
)


def normalize_digits(value):
    """تبدیل ارقام فارسی و عربی به ارقام استاندارد انگلیسی (ASCII)."""
    if value is None:
        return value
    return str(value).translate(_DIGIT_TRANSLATION_TABLE)


def _validate_phone_number(phone, exclude_pk=None):
    """اعتبارسنجی مشترک فرمت و یکتایی شماره تماس همراه با نرمال‌سازی ارقام."""
    if not phone:
        return phone
    phone = normalize_digits(phone).strip()
    if not re.fullmatch(r'09\d{9}', phone, re.ASCII):
        raise ValidationError('شماره تماس معتبر نیست (باید ۱۱ رقم بوده و با 09 شروع شود).')
    qs = CustomUser.objects.filter(phone_number=phone)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    if qs.exists():
        raise ValidationError('این شماره تماس قبلاً در سامانه ثبت شده است.')
    return phone


def _validate_national_code(code):
    """اعتبارسنجی مشترک فرمت ۱۰ رقمی و الگوریتم کنترلی کد ملی ایران."""
    if not code:
        return None
    code = normalize_digits(code).strip()
    if not code:
        return None
    if not re.fullmatch(r'\d{10}', code, re.ASCII):
        raise ValidationError('کد ملی باید دقیقاً ۱۰ رقم عددی باشد.')
    if len(set(code)) == 1:
        raise ValidationError('کد ملی وارد شده معتبر نیست.')
    check = int(code[9])
    total = sum(int(code[i]) * (10 - i) for i in range(9))
    remainder = total % 11
    if not ((remainder < 2 and check == remainder) or (remainder >= 2 and check == 11 - remainder)):
        raise ValidationError('کد ملی وارد شده معتبر نیست.')
    return code


class UserRegistrationForm(UserCreationForm):
    """
    فرم ثبت‌نام مشتری جدید با شماره تماس و کد ملی؛ نقش کاربر به صورت امن روی CUSTOMER تنظیم می‌شود.
    """
    email = forms.EmailField(
        required=True,
        label='آدرس ایمیل',
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'name@example.com'})
    )
    first_name = forms.CharField(
        max_length=150,
        required=True,
        label='نام',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'نام خود را وارد کنید'})
    )
    last_name = forms.CharField(
        max_length=150,
        required=True,
        label='نام خانوادگی',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'نام خانوادگی خود را وارد کنید'})
    )
    phone_number = forms.CharField(
        max_length=15,
        required=True,
        label='شماره همراه',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '09123456789', 'dir': 'ltr'})
    )
    national_code = forms.CharField(
        max_length=10,
        required=False,
        label='کد ملی',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'کد ملی ۱۰ رقمی (اختیاری)', 'dir': 'ltr'})
    )

    class Meta:
        model = CustomUser
        fields = (
            'username',
            'first_name',
            'last_name',
            'email',
            'phone_number',
            'national_code',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({'class': 'form-control', 'placeholder': 'نام کاربری انگلیسی', 'dir': 'ltr'})
        self.fields['username'].label = 'نام کاربری'
        if 'password1' in self.fields:
            self.fields['password1'].widget.attrs.update({'class': 'form-control', 'placeholder': 'رمز عبور امن', 'dir': 'ltr'})
            self.fields['password1'].label = 'رمز عبور'
        if 'password2' in self.fields:
            self.fields['password2'].widget.attrs.update({'class': 'form-control', 'placeholder': 'تکرار رمز عبور', 'dir': 'ltr'})
            self.fields['password2'].label = 'تکرار رمز عبور'

    def clean_phone_number(self):
        return _validate_phone_number(self.cleaned_data.get('phone_number'))

    def clean_national_code(self):
        return _validate_national_code(self.cleaned_data.get('national_code'))

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = 'CUSTOMER'
        if commit:
            user.save()
        return user


class UserLoginForm(AuthenticationForm):
    """
    فرم ورود کاربران با استایل بوت‌استرپ و پیام‌های راهنما.
    """
    username = forms.CharField(
        label='نام کاربری',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'نام کاربری', 'dir': 'ltr', 'autofocus': True})
    )
    password = forms.CharField(
        label='رمز عبور',
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'رمز عبور', 'dir': 'ltr'})
    )
    remember_me = forms.BooleanField(
        required=False,
        initial=True,
        label='مرا به خاطر بسپار (به مدت ۱۴ روز)',
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input', 'id': 'id_remember_me'}),
    )


class ProfileUpdateForm(forms.ModelForm):
    """
    فرم ویرایش اطلاعات کاربری و پروفایل.
    """
    class Meta:
        model = CustomUser
        fields = ['first_name', 'last_name', 'email', 'phone_number', 'national_code']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
            'phone_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '09123456789', 'dir': 'ltr'}),
            'national_code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'کد ملی ۱۰ رقمی (اختیاری)', 'dir': 'ltr'}),
        }
        labels = {
            'first_name': 'نام',
            'last_name': 'نام خانوادگی',
            'email': 'آدرس ایمیل',
            'phone_number': 'شماره همراه',
            'national_code': 'کد ملی',
        }

    def clean_phone_number(self):
        return _validate_phone_number(self.cleaned_data.get('phone_number'), exclude_pk=self.instance.pk)

    def clean_national_code(self):
        return _validate_national_code(self.cleaned_data.get('national_code'))

    def save(self, commit=True):
        with transaction.atomic():
            prev = (
                CustomUser.objects.select_for_update()
                .filter(pk=self.instance.pk)
                .values('email', 'phone_number')
                .first()
            )
            old_email = ((prev or {}).get('email') or '').strip().lower()
            old_phone = ((prev or {}).get('phone_number') or '').strip()

            user = super().save(commit=False)
            new_email = (user.email or '').strip().lower()
            new_phone = (user.phone_number or '').strip()
            email_changed = new_email != old_email
            phone_changed = new_phone != old_phone

            if email_changed:
                user.is_email_verified = False
            if phone_changed:
                user.is_phone_verified = False

            if commit:
                user.save()
                if email_changed:
                    VerificationToken.objects.for_user(user).by_type('EMAIL').filter(is_used=False).update(is_used=True)
                if phone_changed:
                    VerificationToken.objects.for_user(user).by_type('SMS').filter(is_used=False).update(is_used=True)
        return user


class SmsOtpVerifyForm(forms.Form):
    """
    فرم تایید کد پیامکی ۶ رقمی (OTP) با پشتیبانی از ارقام فارسی و عربی.
    """
    otp_code = forms.CharField(
        max_length=12,
        required=True,
        label='کد تأیید ۶ رقمی پیامکی',
        widget=forms.TextInput(attrs={
            'class': 'form-control form-control-lg text-center fw-bold tabular-nums',
            'placeholder': '------',
            'dir': 'ltr',
            'maxlength': '6',
            'autocomplete': 'one-time-code',
            'inputmode': 'numeric',
        })
    )

    def clean_otp_code(self):
        code = normalize_digits(self.cleaned_data.get('otp_code') or '').strip()
        if not re.fullmatch(r'\d{6}', code, re.ASCII):
            raise ValidationError('کد تأیید باید دقیقاً ۶ رقم عددی باشد.')
        return code
