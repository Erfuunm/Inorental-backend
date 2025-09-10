from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from core.models import Property, Booking
from visitors.models import Visitor

User = get_user_model()

class Command(BaseCommand):
    help = 'Test visitor booking URL generation'

    def handle(self, *args, **options):
        # Create a test user
        user, created = User.objects.get_or_create(
            email='test@example.com',
            defaults={
                'first_name': 'Test',
                'last_name': 'User',
                'username': 'testuser'
            }
        )

        # Create a test property
        property_obj, created = Property.objects.get_or_create(
            title='Test Property',
            defaults={
                'host': user,
                'description': 'A test property',
                'address_street': '123 Test St',
                'address_city': 'Test City',
                'address_state': 'Test State',
                'address_postal_code': '12345',
                'address_country': 'Test Country',
                'price_per_month': 1000.00,
                'max_guests': 2,
                'num_bedrooms': 1,
                'num_beds': 1,
                'num_private_bathrooms': 1
            }
        )

        # Create a test visitor
        visitor, created = Visitor.objects.get_or_create(
            email='visitor@example.com',
            defaults={
                'first_name': 'Test',
                'last_name': 'Visitor',
                'booking_url': 'https://ashikaa3f.youcanbook.me/'
            }
        )

        # Assign visitor to property
        property_obj.visitors.add(visitor)

        # Create a test booking
        from datetime import date, timedelta
        check_in_date = date.today() + timedelta(days=7)
        check_out_date = date.today() + timedelta(days=14)
        
        booking, created = Booking.objects.get_or_create(
            guest=user,
            property=property_obj,
            check_in_date=check_in_date,
            check_out_date=check_out_date,
            defaults={
                'num_guests': 2,
                'total_price': 1000.00,
                'status': 'pending',
                'selected_visitor': visitor
            }
        )

        # Test the booking URL generation
        booking_url = visitor.generate_booking_url(booking)
        
        self.stdout.write(
            self.style.SUCCESS(f'Test completed successfully!')
        )
        self.stdout.write(f'Property: {property_obj.title}')
        self.stdout.write(f'Visitor: {visitor.first_name} {visitor.last_name}')
        self.stdout.write(f'Booking ID: {booking.booking_id}')
        self.stdout.write(f'Unique Code: {booking.unique_code}')
        self.stdout.write(f'Generated URL: {booking_url}')
        
        # Test telegram message
        from core.models import send_booking_to_telegram
        try:
            message_id = send_booking_to_telegram(booking)
            self.stdout.write(f'Telegram message sent with ID: {message_id}')
        except Exception as e:
            self.stdout.write(
                self.style.WARNING(f'Telegram message failed: {e}')
            ) 