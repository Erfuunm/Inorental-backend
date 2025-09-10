from django.core.management.base import BaseCommand

class Command(BaseCommand):
    help = 'Test the Telegram webhook'

    def handle(self, *args, **kwargs):
        import requests
        import json

        WEBHOOK_URL = "https://inorental.canadacentral.cloudapp.azure.com/property/approval/webhook/"

        test_data = {
            "update_id": 123456789,
            "callback_query": {
                "id": "1234567890",
                "from": {
                    "id": 123456789,
                    "is_bot": False,
                    "first_name": "Test",
                    "username": "test_user"
                },
                "message": {
                    "message_id": 12345,
                    "from": {
                        "id": 1234567890,
                        "is_bot": True,
                        "first_name": "TestBot",
                        "username": "test_bot"
                    },
                    "chat": {
                        "id": -123456789,
                        "title": "Test Group",
                        "type": "group"
                    },
                    "date": 1620000000,
                    "text": "Test property approval",
                    "reply_markup": {
                        "inline_keyboard": [
                            [
                                {"text": "✅ Approve", "callback_data": "property_123_APPROVE"},
                                {"text": "❌ Reject", "callback_data": "property_123_REJECT"}
                            ]
                        ]
                    }
                },
                "chat_instance": "1234567890",
                "data": "property_123_APPROVE"
            }
        }

        response = requests.post(WEBHOOK_URL, json=test_data)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
