from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.core.exceptions import ValidationError
from .models import CustomUser


def _validate_phone_number(phone, exclude_pk=None):
    """اعتبارسنجی مشترک فرمت و یکتایی شماره تماس."""
    if not phone:
        return phone
    phone = phone.strip()
    if not phone.isdigit() or len(phone) < 10 or len(phone) > 15:
        raise ValidationError('شماره تماس معتبر نیست (باید عددی بین ۱۰ تا ۱۵ رقم باشد).')
    qs = CustomUser.objects.filter(phone_number=phone)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    if qs.exists():
        raise ValidationError('این شماره تماس قبلاً در سامانه ثبت شده است.')
    return phone


def _validate_national_code(code):
    """اعتبارسنجی مشترک فرمت ۱۰ رقمی کد ملی."""
    if not code:
        return None
    code = code.strip()
    if not code.isdigit() or len(code) != 10:
        raise ValidationError('کد ملی باید دقیقاً ۱۰ رقم عددی باشد.')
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
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '۰۹۱۲۳۴۵۶۷۸۹', 'dir': 'ltr'})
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
            'phone_number': forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
            'national_code': forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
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
