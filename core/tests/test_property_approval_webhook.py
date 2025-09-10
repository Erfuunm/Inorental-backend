import json
from unittest.mock import patch, MagicMock
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase, APIClient
from core.models import Property, PropertyStatus, User

class PropertyApprovalWebhookTest(APITestCase):
    def setUp(self):
        self.client = APIClient()
        # The URL is configured without the /api/ prefix in core/urls.py
        self.url = '/property/approval/webhook/'
        
        # Create a test user and property
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            first_name='Test',
            last_name='User',
            telegram_chat_id='123456789'  # Add telegram_chat_id for notifications
        )
        
        self.property = Property.objects.create(
            host=self.user,
            title='Test Property',
            description='A test property',
            address_street='123 Test St',
            address_city='Test City',
            address_state='TS',
            address_postal_code='12345',
            address_country='Testland',
            property_type='apartment',
            price_per_month=1000.00,
            max_guests=4,
            num_bedrooms=2,
            num_beds=2,
            num_private_bathrooms=1,
            free_capacity=2,
            additional_capacity=2,
            additional_capacity_percentage=10.00,
            status=PropertyStatus.PENDING
        )
        
        # Sample payload for approving a property
        self.approve_payload = {
            "callback_query": {
                "id": "123456789",
                "from": {
                    "id": 987654321,
                    "first_name": "Admin",
                    "username": "admin_bot"
                },
                "message": {
                    "message_id": 111,
                    "chat": {
                        "id": -1001234567890,
                        "title": "Property Approvals"
                    },
                    "date": 1620000000,
                    "text": "New property pending approval"
                },
                "data": f"property_{self.property.property_id}_APPROVE"
            }
        }
        
        # Sample payload for rejecting a property
        self.reject_payload = {
            "callback_query": {
                "id": "123456790",
                "from": {
                    "id": 987654321,
                    "first_name": "Admin",
                    "username": "admin_bot"
                },
                "message": {
                    "message_id": 112,
                    "chat": {
                        "id": -1001234567890,
                        "title": "Property Approvals"
                    },
                    "date": 1620000000,
                    "text": "New property pending approval"
                },
                "data": f"property_{self.property.property_id}_REJECT"
            }
        }
    
    @patch('requests.post')
    def test_approve_property(self, mock_post):
        # Mock the Telegram API responses
        # First call: editMessageText
        # Second call: sendMessage to host
        # Third call: answerCallbackQuery
        mock_responses = [
            MagicMock(status_code=200, json=lambda: {"ok": True, "result": {"message_id": 111}}),
            MagicMock(status_code=200, json=lambda: {"ok": True, "result": {"message_id": 112}}),
            MagicMock(status_code=200, json=lambda: {"ok": True})
        ]
        mock_post.side_effect = mock_responses
        
        # Ensure the user has a telegram_chat_id
        self.user.telegram_chat_id = '123456789'
        self.user.save()
        
        # Send the approval request
        response = self.client.post(
            self.url,
            data=json.dumps(self.approve_payload),
            content_type='application/json'
        )
        
        # Check the response
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"ok": True})
        
        # Check that the property was approved
        self.property.refresh_from_db()
        self.assertEqual(self.property.status, PropertyStatus.APPROVED)
        
        # Check that the Telegram API was called the expected number of times
        self.assertEqual(mock_post.call_count, 3)
    
    @patch('requests.post')
    def test_reject_property(self, mock_post):
        # Mock the Telegram API responses
        # First call: editMessageText
        # Second call: sendMessage to host
        # Third call: answerCallbackQuery
        mock_responses = [
            MagicMock(status_code=200, json=lambda: {"ok": True, "result": {"message_id": 111}}),
            MagicMock(status_code=200, json=lambda: {"ok": True, "result": {"message_id": 112}}),
            MagicMock(status_code=200, json=lambda: {"ok": True})
        ]
        mock_post.side_effect = mock_responses
        
        # Ensure the user has a telegram_chat_id
        self.user.telegram_chat_id = '123456789'
        self.user.save()
        
        # Send the rejection request
        response = self.client.post(
            self.url,
            data=json.dumps(self.reject_payload),
            content_type='application/json'
        )
        
        # Check the response
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"ok": True})
        
        # Check that the property was rejected
        self.property.refresh_from_db()
        self.assertEqual(self.property.status, PropertyStatus.REJECTED)
        
        # Check that the Telegram API was called the expected number of times
        self.assertEqual(mock_post.call_count, 3)
    
    def test_invalid_payload(self):
        # Test with missing callback_query
        invalid_payload = {}
        response = self.client.post(
            self.url,
            data=json.dumps(invalid_payload),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data, {"ok": False, "error": "No callback data provided"})
    
    @patch('requests.post')
    def test_nonexistent_property(self, mock_post):
        # Test with non-existent property ID
        invalid_payload = self.approve_payload.copy()
        invalid_payload["callback_query"]["data"] = "property_999999_APPROVE"
        
        # Mock the Telegram API response for error case
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_post.return_value = mock_response
        
        response = self.client.post(
            self.url,
            data=json.dumps(invalid_payload),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data, {"ok": False, "error": "Property not found"})
