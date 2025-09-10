from django.contrib import admin
from .models import (
    Property, Amenity, PropertyAmenity, Facility, PropertyFacility,
    HouseRule, PropertyHouseRule, Booking, Review, Conversation,
    ConversationParticipant, Message, Photo, Availability, UserVerification , Blog , CohostVerification , CustomHouseRule
)
from visitors.models import Visitor


class PropertyAmenityInline(admin.TabularInline):
    model = PropertyAmenity
    extra = 1  # Number of empty forms to display
    verbose_name = "Property Amenity"
    verbose_name_plural = "Property Amenities"


class CustomHouseRuleInline(admin.TabularInline):  # New inline for rules
    model = CustomHouseRule
    extra = 1  # Number of empty forms to display
    verbose_name = "Custom House Rule"
    verbose_name_plural = "Custom House Rules"    


class PropertyVisitorInline(admin.TabularInline):
    model = Property.visitors.through
    extra = 1
    verbose_name = "Visitor"
    verbose_name_plural = "Visitors"


class PropertyAdmin(admin.ModelAdmin):
    inlines = [PropertyAmenityInline, PropertyVisitorInline, CustomHouseRuleInline]  # Add new inline to existing list
    list_display = ('title', 'host', 'property_type', 'price_per_month', 'price_per_day', 'address_city', 'created_at')  # Add price_per_day
    list_filter = ('property_type', 'address_city', 'address_state')
    search_fields = ('title', 'description', 'address_street', 'address_city')


class CohostVerificationAdmin(admin.ModelAdmin):  # New admin for CohostVerification
    list_display = ('user', 'full_name', 'email', 'phone_number', 'status', 'created_at')  # Display key fields
    list_editable = ('status',)  # Allow inline editing of status (pending/approved/rejected)
    list_filter = ('status', 'role', 'created_at')  # Filters for status, etc.
    search_fields = ('user__email', 'full_name', 'email')  # Search by email/full name
    actions = ['approve_verifications', 'reject_verifications']  # Custom actions

    def approve_verifications(self, request, queryset):
        queryset.update(status='approved')
    approve_verifications.short_description = "Approve selected co-host verifications"

    def reject_verifications(self, request, queryset):
        queryset.update(status='rejected')
    reject_verifications.short_description = "Reject selected co-host verifications"    


admin.site.register(Property, PropertyAdmin)
admin.site.register(Amenity)
admin.site.register(PropertyAmenity)
admin.site.register(Facility)
admin.site.register(PropertyFacility)
admin.site.register(HouseRule)
admin.site.register(PropertyHouseRule)
admin.site.register(Booking)
admin.site.register(Review)
admin.site.register(Conversation)
admin.site.register(ConversationParticipant)
admin.site.register(Message)
admin.site.register(UserVerification)
admin.site.register(Photo)
admin.site.register(Blog)
admin.site.register(Availability)
admin.site.register(CohostVerification, CohostVerificationAdmin)  # Register new admin
admin.site.register(CustomHouseRule)