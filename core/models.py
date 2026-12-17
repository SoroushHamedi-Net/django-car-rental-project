from django.conf import settings
from django.db import models
from django.db.models import Q


class NotificationLogQuerySet(models.QuerySet):
    """کوئری‌ست سفارشی گزارش اعلان‌ها برای فیلتر وضعیت ارسال، کانال و کاربر گیرنده."""

    def pending(self):
        return self.filter(status='PENDING')

    def sent(self):
        return self.filter(status='SENT', is_sent=True)

    def simulated(self):
        return self.filter(status='SIMULATED', is_sent=False)

    def failed(self):
        return self.filter(status='FAILED')

    def unknown(self):
        return self.filter(status='UNKNOWN', is_sent=False)

    def by_channel(self, channel):
        return self.filter(channel=channel)

    def for_user(self, user):
        return self.filter(recipient=user)

    def recent(self, limit=20):
        return self.order_by('-created_at')[:limit]


class NotificationLogManager(models.Manager.from_queryset(NotificationLogQuerySet)):
    """منیجر سفارشی مدل NotificationLog برای بازیابی تاریخچه اعلان‌های ارسالی و ناموفق."""


class NotificationLog(models.Model):
    """
    ثبت تاریخچه اعلان‌های ارسالی (ایمیل و شبیه‌سازی پیامک / اطلاع‌رسانی) به کاربران و مدیران.
    توجه: هرگز کد OTP یا توکن خام تأیید نباید در message ذخیره شود.
    """
    CHANNEL_CHOICES = (
        ('EMAIL', 'پست الکترونیکی (ایمیل)'),
        ('SMS', 'پیام کوتاه (SMS — شبیه‌سازی)'),
    )
    STATUS_CHOICES = (
        ('PENDING', 'در حال ارسال (رزروشده)'),
        ('SENT', 'ارسال‌شده'),
        ('SIMULATED', 'شبیه‌سازی‌شده (ارسال واقعی انجام نشده)'),
        ('FAILED', 'ناموفق'),
        ('SKIPPED', 'ارسال‌نشده (نبود نشانی/شماره)'),
        ('UNKNOWN', 'نتیجه نامعلوم (نیازمند بررسی)'),
    )

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name='گیرنده پیام'
    )
    channel = models.CharField(
        max_length=10,
        choices=CHANNEL_CHOICES,
        default='SMS',
        verbose_name='کانال ارسال'
    )
    status = models.CharField(
        max_length=16,
        choices=STATUS_CHOICES,
        default='SIMULATED',
        verbose_name='نتیجه تحویل'
    )
    event_key = models.CharField(
        max_length=120,
        blank=True,
        default='',
        db_index=True,
        verbose_name='کلید یکتای رویداد'
    )
    subject = models.CharField(
        max_length=200,
        blank=True,
        verbose_name='موضوع اعلان'
    )
    message = models.TextField(
        verbose_name='متن پیام'
    )
    is_sent = models.BooleanField(
        default=False,
        verbose_name='ارسال واقعی موفق'
    )
    demo_seed_key = models.CharField(
        max_length=64,
        unique=True,
        null=True,
        blank=True,
        default=None,
        editable=False,
        verbose_name='کلید داده نمایشی',
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='زمان ثبت'
    )

    objects = NotificationLogManager()

    class Meta:
        verbose_name = 'گزارش اعلان'
        verbose_name_plural = 'گزارش اعلان‌ها'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['event_key'],
                condition=~Q(event_key=''),
                name='unique_notification_event_key',
            ),
        ]

    def save(self, *args, **kwargs):
        expected_is_sent = self.status == 'SENT'
        if self.is_sent != expected_is_sent:
            self.is_sent = expected_is_sent
            update_fields = kwargs.get('update_fields')
            if update_fields is not None:
                fields = set(update_fields)
                fields.add('is_sent')
                kwargs['update_fields'] = list(fields)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"اعلان {self.get_channel_display()} به {self.recipient} ({self.created_at.strftime('%Y-%m-%d %H:%M')})"
