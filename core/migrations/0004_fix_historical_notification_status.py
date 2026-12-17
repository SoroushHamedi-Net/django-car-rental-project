import re
from django.db import migrations


_LEGACY_VERIFY_URL_RE = re.compile(r'(/accounts/verify-email/)[^/\s"\'?]+(/|$|\s|"|\'|\?)')
_LEGACY_OTP_LINE_RE = re.compile(r'(کد\s+ت[اآأ]یید[^:\n]{0,40}:\s*)\d{6}')
_V2_MASKED_EMAIL_PHRASE = 'به‌دلیل محرمانگی در تاریخچه ذخیره نمی‌شود'


def _reconcile_historical_notification_logs(apps, schema_editor):
    """
    مهاجرت اصلاحی تفسیر سوابق اعلان‌های تاریخی:
    - پیامک‌های تاریخی (حتی اگر در 0003 به اشتباه SENT شده باشند) به SIMULATED و is_sent=False بازمی‌گردند.
    - ایمیل‌های V2+ دارای event_key یا متن پوشانده‌شده V2 که SENT هستند حفظ می‌شوند.
    - ایمیل‌های مبهم قدیمی بدون شواهد کافی تحویل واقعی به UNKNOWN و is_sent=False نگاشت می‌شوند.
    - متن‌های قبلاً پوشانده‌شده حفظ و توکن/OTPهای باقی‌مانده مجدداً پوشانده می‌شوند.
    """
    NotificationLog = apps.get_model('core', 'NotificationLog')

    for log in NotificationLog.objects.all().iterator():
        changed_fields = []
        msg = log.message or ''
        redacted_msg = _LEGACY_VERIFY_URL_RE.sub(r'\1<redacted>\2', msg)
        redacted_msg = _LEGACY_OTP_LINE_RE.sub(r'\1******', redacted_msg)
        if redacted_msg != msg:
            log.message = redacted_msg
            msg = redacted_msg
            changed_fields.append('message')

        new_status = log.status
        new_is_sent = bool(log.is_sent)

        if log.channel == 'SMS':
            if log.status in ('FAILED', 'SKIPPED', 'UNKNOWN', 'PENDING') and not log.is_sent:
                new_status = log.status
                new_is_sent = False
            else:
                # سامانه هیچ‌گاه درگاه پیامک واقعی نداشته است
                new_status = 'SIMULATED'
                new_is_sent = False
        elif log.channel == 'EMAIL':
            if log.status in ('SIMULATED', 'FAILED', 'SKIPPED', 'UNKNOWN', 'PENDING'):
                new_is_sent = False
            elif log.status == 'SENT':
                if '(محیط نمایشی)' in msg or 'شبیه‌سازی' in msg:
                    new_status = 'SIMULATED'
                    new_is_sent = False
                elif (log.event_key or '').strip() or _V2_MASKED_EMAIL_PHRASE in msg:
                    new_status = 'SENT'
                    new_is_sent = True
                else:
                    # سوابق قدیمی پیش از V2 که ممکن است با console.EmailBackend ثبت شده باشند
                    new_status = 'UNKNOWN'
                    new_is_sent = False
            else:
                new_status = 'UNKNOWN'
                new_is_sent = False

        if new_status != log.status:
            log.status = new_status
            changed_fields.append('status')
        if new_is_sent != bool(log.is_sent):
            log.is_sent = new_is_sent
            changed_fields.append('is_sent')

        if changed_fields:
            log.save(update_fields=changed_fields)


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0003_alter_notificationlog_status'),
    ]

    operations = [
        migrations.RunPython(_reconcile_historical_notification_logs, migrations.RunPython.noop),
    ]
