from django.contrib import admin
from .models import NotificationLog


@admin.register(NotificationLog)
class NotificationLogAdmin(admin.ModelAdmin):
    list_display = ('recipient', 'channel', 'status', 'is_sent', 'subject', 'created_at')
    list_filter = ('channel', 'status', 'is_sent', 'created_at')
    search_fields = ('recipient__username', 'subject')
    readonly_fields = ('recipient', 'channel', 'status', 'is_sent', 'event_key', 'subject', 'message', 'created_at')
    ordering = ('-created_at',)

    def has_add_permission(self, request):
        return False
