from django.contrib import admin
from .models import OutgoingEmail


@admin.register(OutgoingEmail)
class OutgoingEmailAdmin(admin.ModelAdmin):
    list_display = (
        'external_id',
        'user_id',
        'email',
        'status',
        'created_at',
        'sent_at',
    )
    search_fields = ('external_id', 'email')
    list_filter = ('status', 'created_at')