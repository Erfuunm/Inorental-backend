from django.test import TestCase
from django.contrib.auth import get_user_model
from unittest.mock import patch
from .models import Property, Booking, send_booking_to_telegram, PropertyType
from decimal import Decimal
from datetime import date

class TelegramNotificationTest(TestCase):
    def setUp(self):
        # Create test user
        User = get_user_model()
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            first_name='Test',
            last_name='User'
        )

        # Create test property
        self.property = Property.objects.create(
                host=self.user,
                title='Test Property',
                description='A test property',
                address_street='Valiasr St.',
                address_city='Tehran',
                address_state='Tehran',
                address_zip_code='12345',
                address_country='Iran',
                property_type=PropertyType.APARTMENT,
                room_category='Private Room',
                price_per_night=100.00,
                max_guests=2
            )

        # Create test booking
        self.booking = Booking.objects.create(
            guest=self.user,
            property=self.property,
            check_in_date=date(2024, 1, 1),
            check_out_date=date(2024, 1, 5),
            num_guests=2,
            total_price=Decimal('1000.00'),
            status='Pending'
        )

    @patch('requests.post')
    def test_send_booking_to_telegram(self, mock_post):
        # Test sending booking notification
        send_booking_to_telegram(self.booking)

        # Verify that requests.post was called
        mock_post.assert_called_once()

        # Get the call arguments
        call_args = mock_post.call_args
        url = call_args[0][0]
        data = call_args[1]['json']

        # Verify the URL and data
        self.assertTrue('api.telegram.org/bot' in url)
        self.assertEqual(data['text'], (
            f"🏠 Property: {self.property.title}\n"
            f"📍 Address: {self.property.address_city}, {self.property.address_street}\n"
            f"👤 Renter: {self.user.first_name} {self.user.last_name}\n"
            f"🗓 Dates: {self.booking.check_in_date} - {self.booking.check_out_date}\n"
            f"💵 Price: {self.booking.total_price}\n"
        ))
