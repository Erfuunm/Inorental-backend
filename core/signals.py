from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Booking, send_booking_to_telegram
from core.models import Booking
from visit_request_bot import send_booking_to_group


@receiver(post_save, sender=Booking)
def booking_post_save(sender, instance, created, **kwargs):
    if created:
        send_booking_to_telegram(instance) 
