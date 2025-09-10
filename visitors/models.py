from django.db import models
from django.conf import settings
from django.utils import timezone

class Visitor(models.Model):
    """
    Model to store information about visitors (our agents).
    """
    name = models.CharField(max_length=200, help_text="Full name of the visitor/agent")
    email = models.EmailField(blank=True, null=True, help_text="Email address (optional)")
    phone = models.CharField(max_length=20, blank=True, null=True, help_text="Phone number (optional)")
    booking_url = models.URLField(help_text="YouCanBookMe base URL (e.g., https://ashikaa3f.youcanbook.me/)")
    
    class Meta:
        ordering = ['name']
        verbose_name = 'Visitor'
        verbose_name_plural = 'Visitors'
    
    def __str__(self):
        return self.name

    def generate_booking_url(self, booking):
        """
        Generate a complete booking URL with pre-filled data for a specific booking.
        """
        if not self.booking_url:
            return None
        
        import urllib.parse
        
        # Prepare the data to pre-fill
        data = {
            'FNAME': f"{booking.guest.first_name} {booking.guest.last_name}",
            'Q1': booking.unique_code,  # 5-digit unique code
            'jumpDate': booking.check_in_date.strftime('%Y-%m-%d'),
            'i': f"itt_{booking.unique_code}-{booking.booking_id}"
        }
        
        # Add email if available
        if booking.guest.email:
            data['EMAIL'] = booking.guest.email
        
        # Add phone if available
        if hasattr(booking.guest, 'phone') and booking.guest.phone:
            data['PHONE'] = booking.guest.phone
        
        # Add property name
        data['PROPERTY'] = booking.property.title
        
        # Build the URL with query parameters
        query_string = urllib.parse.urlencode(data)
        return f"{self.booking_url}?{query_string}"



