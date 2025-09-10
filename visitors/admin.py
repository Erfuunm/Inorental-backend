from django.contrib import admin
from .models import Visitor

@admin.register(Visitor)
class VisitorAdmin(admin.ModelAdmin):
    """Admin interface for the Visitor model."""
    list_display = ('name', 'email', 'phone', 'booking_url')
    search_fields = ('name', 'email', 'phone', 'booking_url')
    fieldsets = (
        ('Visitor Information', {
            'fields': ('name', 'email', 'phone', 'booking_url')
        }),
    )
