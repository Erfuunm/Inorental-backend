from django.db import models
import json
import requests
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.db.models import JSONField

User = get_user_model()

class TelegramTask(models.Model):
    title = models.CharField(max_length=255)
    description = models.TextField()
    booking = models.ForeignKey('Booking', on_delete=models.CASCADE, null=True, blank=True, related_name='telegram_tasks')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        if self.booking:
            return f"Task for Booking {self.booking_id}: {self.title}"
        return self.title

class TelegramTaskStatus(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    task = models.ForeignKey(TelegramTask, on_delete=models.CASCADE)
    status = models.CharField(max_length=20, choices=[('pending', 'Pending'), ('accepted', 'Accepted'), ('rejected', 'Rejected'), ('followup', 'Follow up')], default='pending')
    followup_date = models.DateField(null=True, blank=True)

class TelegramTaskNote(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    task = models.ForeignKey(TelegramTask, on_delete=models.CASCADE)
    note = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)



def validate_video_size(value):
    max_size = 15 * 1024 * 1024  # 15MB
    if value.size > max_size:
        raise ValidationError('Video file size must be at most 15MB.')

class PropertyType(models.TextChoices):
    PRIVATE_ROOM = 'private_room', 'Private Room'
    SUITE = 'suite', 'Suite'
    APARTMENT = 'apartment', 'Apartment'
    HOUSE = 'house', 'House'
    GUEST_HOUSE = 'guest_house', 'Guest House'
    CABIN_COTTAGE = 'cabin_cottage', 'Cabin/Cottage'
    SERVICED_APARTMENT = 'serviced_apartment', 'Serviced Apartment'
    CAMPER_AND_RVS = 'camper_and_rvs', 'Camper and RVs'
    OFFICE = 'office', 'Office'

class PropertyStatus(models.TextChoices):
    PENDING = 'pending', 'Pending Approval'
    APPROVED = 'approved', 'Approved'
    REJECTED = 'rejected', 'Rejected'

class Property(models.Model):
    property_id = models.AutoField(primary_key=True)
    host = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='properties')
    title = models.CharField(max_length=255)
    description = models.TextField()
    address_street = models.CharField(max_length=255)
    address_city = models.CharField(max_length=100)
    address_state = models.CharField(max_length=100)
    address_postal_code = models.CharField(max_length=20)
    address_country = models.CharField(max_length=100)
    latitude = models.DecimalField(max_digits=15, decimal_places=12, null=True, blank=True)
    longitude = models.DecimalField(max_digits=15, decimal_places=12, null=True, blank=True)
    property_type = models.CharField(
        max_length=30,
        choices=PropertyType.choices,
        default=PropertyType.APARTMENT
    )
    status = models.CharField(
        max_length=20,
        choices=PropertyStatus.choices,
        default=PropertyStatus.PENDING,
        help_text='Approval status of the property'
    )
    telegram_message_id = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        help_text='Telegram message ID for the approval request',
        db_index=True
    )
    daily_price_discount = models.DecimalField(
        max_digits=5, decimal_places=2, default=0.00,
        help_text="Discount percentage for daily price (e.g., 10.00 for 10%)"
    )
    monthly_price_discount = models.DecimalField(
        max_digits=5, decimal_places=2, default=0.00,
        help_text="Discount percentage for monthly price (e.g., 10.00 for 10%)"
    )
    price_per_month = models.DecimalField(max_digits=10, decimal_places=2)  # Changed from price_per_night
    price_per_day = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, default=0)  # New field: nullable, default 0
    max_guests = models.IntegerField()
    free_capacity = models.IntegerField(default=0, help_text="Number of guests included in base price without additional cost")
    additional_capacity = models.IntegerField(default=0, help_text="Number of additional guests allowed beyond free capacity")
    additional_capacity_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, default=0.00,
        help_text="Percentage increase in price per additional guest beyond free capacity (e.g., 5.00 for 5%)"
    )
    num_bedrooms = models.IntegerField(null=True, blank=True)
    num_beds = models.IntegerField(null=True, blank=True)
    num_private_bathrooms = models.IntegerField(null=True, blank=True)
    num_shared_bathrooms = models.IntegerField(null=True, blank=True)
    video = models.FileField(upload_to='property_videos/', null=True, blank=True, validators=[validate_video_size])
    ownership_verification_video = models.FileField(upload_to='ownership_verification_videos/', null=True, blank=True, validators=[validate_video_size])
    
    visitors = models.ManyToManyField('visitors.Visitor', blank=True, related_name='properties')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title

    def clean(self):
        if self.free_capacity + self.additional_capacity > self.max_guests:
            raise ValidationError("Free capacity plus additional capacity cannot exceed max guests.")
        if self.additional_capacity_percentage < 0:
            raise ValidationError("Additional capacity percentage cannot be negative.")
        # Add validation for ownership verification in production
        if not self.ownership_verification_video and self.status == PropertyStatus.APPROVED:
            raise ValidationError("An ownership verification video is required for approved properties.")
        if self.daily_price_discount < 0 or self.daily_price_discount > 100:
            raise ValidationError("Daily price discount percentage must be between 0 and 100.")
        if self.monthly_price_discount < 0 or self.monthly_price_discount > 100:
            raise ValidationError("Monthly price discount percentage must be between 0 and 100.")    

    def can_be_booked(self, check_in_date, check_out_date):
        """Check if this property can be booked for the given date range"""
        # Only block if there's an explicit availability record with is_available=False for this period
        blocked_periods = Availability.objects.filter(
            property=self,
            start_date__lte=check_out_date,
            end_date__gte=check_in_date,
            is_available=False
        )
        
        # If there are blocked periods, return False. Otherwise, allow booking
        return not blocked_periods.exists()

def validate_image_size(value):
    max_size = 2 * 1024 * 1024  # 2MB
    if value.size > max_size:
        raise ValidationError('Image file size must be at most 2MB.')

class Amenity(models.Model):
    amenity_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100, unique=True)
    icon = models.ImageField(upload_to='amenity_icons/', blank=True, null=True, validators=[validate_image_size])

    def __str__(self):
        return self.name
    

class CustomHouseRule(models.Model):
    custom_house_rule_id = models.AutoField(primary_key=True)  
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='custom_house_rules')
    rule_text = models.TextField() 
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Rule for {self.property.title}: {self.rule_text[:50]}..."  # Truncate for display    

class PropertyAmenity(models.Model):
    property = models.ForeignKey(Property, on_delete=models.CASCADE)
    amenity = models.ForeignKey(Amenity, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('property', 'amenity')

    def __str__(self):
        return f"{self.property.title} - {self.amenity.name}"

class Facility(models.Model):
    facility_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100, unique=True)
    icon = models.CharField(max_length=100, blank=True, null=True)

    def __str__(self):
        return self.name

class PropertyFacility(models.Model):
    property = models.ForeignKey(Property, on_delete=models.CASCADE)
    facility = models.ForeignKey(Facility, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('property', 'facility')

    def __str__(self):
        return f"{self.property.title} - {self.facility.name}"

class HouseRule(models.Model):
    rule_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.name

class PropertyHouseRule(models.Model):
    property = models.ForeignKey(Property, on_delete=models.CASCADE)
    rule = models.ForeignKey(HouseRule, on_delete=models.CASCADE)
    is_allowed = models.BooleanField(default=True)
    custom_note = models.TextField(blank=True, null=True)

    class Meta:
        unique_together = ('property', 'rule')

    def __str__(self):
        return f"{self.property.title} - {self.rule.name}"

class Booking(models.Model):
    booking_id = models.AutoField(primary_key=True)
    guest = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='bookings')
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='bookings')
    check_in_date = models.DateField()
    check_out_date = models.DateField()
    num_guests = models.IntegerField()
    total_price = models.DecimalField(max_digits=15, decimal_places=2)
    status = models.CharField(max_length=50, default='Pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    payment_session = models.CharField(max_length=256, default='')
    telegram_message_id = models.CharField(max_length=64, blank=True, null=True)
    unique_code = models.CharField(max_length=5, unique=True, blank=True, null=True)
    selected_visitor = models.ForeignKey('visitors.Visitor', on_delete=models.SET_NULL, null=True, blank=True, related_name='bookings')
    def __str__(self):
        return f"Booking {self.booking_id} by {self.guest.email} for {self.property.title}"

    def save(self, *args, **kwargs):
        if not self.unique_code:
            import random
            from django.db import IntegrityError
            for _ in range(10):
                code = '{:05d}'.format(random.randint(0, 99999))
                if not Booking.objects.filter(unique_code=code).exists():
                    self.unique_code = code
                    break
            else:
                raise IntegrityError('Could not generate a unique 5-digit code for Booking.')
        super().save(*args, **kwargs)

class Review(models.Model):
    review_id = models.AutoField(primary_key=True)
    guest = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reviews')
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='reviews')
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name='review')
    rating = models.IntegerField() # 1-5 stars
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Review for {self.property.title} by {self.guest.email}"

class Conversation(models.Model):
    conversation_id = models.AutoField(primary_key=True)
    property = models.ForeignKey(Property, on_delete=models.SET_NULL, null=True, blank=True, related_name='conversations')
    booking = models.ForeignKey(Booking, on_delete=models.SET_NULL, null=True, blank=True, related_name='conversations')
    last_message_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Conversation {self.conversation_id}"

class ConversationParticipant(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('conversation', 'user')

    def __str__(self):
        return f"{self.user.email} in Conversation {self.conversation.conversation_id}"

class Message(models.Model):
    message_id = models.AutoField(primary_key=True)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_messages')
    content = models.TextField()
    sent_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Message {self.message_id} from {self.sender.email}"

class Photo(models.Model):
    photo_id = models.AutoField(primary_key=True)
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='photos')
    image = models.ImageField(upload_to='property_photos/')
    description = models.CharField(max_length=255, blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Photo for {self.property.title} ({self.photo_id})"

class Availability(models.Model):
    availability_id = models.AutoField(primary_key=True)
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='availabilities')
    start_date = models.DateField()
    end_date = models.DateField()
    is_available = models.BooleanField(default=True) # True for available, False for blocked

    class Meta:
        verbose_name_plural = "Availabilities"
        unique_together = ('property', 'start_date', 'end_date')

    def __str__(self):
        return f"Availability for {self.property.title} from {self.start_date} to {self.end_date}"


TELEGRAM_BOT_TOKEN = '8014991619:AAEsx23YPUN3v9mInD-CAXT-7pNIELSbCfU'
TELEGRAM_GROUP_ID = -4940627097  

def send_booking_to_telegram(booking, edit=False, message_id=None, chat_id=None):
    renter = booking.guest
    property = booking.property
    # Fetch the actual verification status from UserVerification
    try:
        verification = renter.verification
        verification_status = verification.status.capitalize()
    except Exception:
        verification_status = 'Not Verified'
    # Try to get phone or phone_number from the user (guest)
    phone = getattr(renter, 'phone', None) or getattr(renter, 'phone_number', None) or '-'
    # Add visitor information if selected
    visitor_info = ""
    booking_url = ""
    if booking.selected_visitor:
        visitor = booking.selected_visitor
        visitor_info = f"\U0001F464 Visitor: {visitor.first_name} {visitor.last_name}\n"
        booking_url = visitor.generate_booking_url(booking)
        if booking_url:
            visitor_info += f"\U0001F4CE Booking URL: {booking_url}\n"
    
    text = (
        f"\U0001F3E0 Property: {property.title}\n"
        f"\U0001F4CD Address: {property.address_city}, {property.address_street}\n"
        f"\U0001F511 Booking Code: {booking.unique_code}\n"
        f"\U0001F464 Renter: {renter.first_name} {renter.last_name}\n"
        f"\U0001F4DE Phone: {renter.phone if renter.phone else 'N/A'}\n"
        f"\u2705 Verification Status: {verification_status}\n"
        f"\U0001F4C8 Dates: {booking.check_in_date} - {booking.check_out_date}\n"
        f"\U0001F4B5 Price: {booking.total_price}\n"
        f"\U0001F4DD Status: {booking.status}"
        f"{visitor_info}"
    )
    keyboard = {
        "inline_keyboard": [
            [
                {"text": "\u2705 Accept", "callback_data": f"booking_{booking.booking_id}_ACCEPT"},
                {"text": "\u23F3 Follow Up", "callback_data": f"booking_{booking.booking_id}_FOLLOWUP"},
                {"text": "\u274C Reject", "callback_data": f"booking_{booking.booking_id}_REJECT"},
                {"text": "\U0001F504 Reload", "callback_data": f"booking_{booking.booking_id}_RELOAD"},
            ]
        ]
    }
    if not edit:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        data = {
            "chat_id": TELEGRAM_GROUP_ID,
            "text": text,
            "reply_markup": json.dumps(keyboard),
        }
        response = requests.post(url, data=data)
        if response.status_code == 200:
            result = response.json().get('result', {})
            booking.telegram_message_id = result.get('message_id')
            booking.save()
            return result.get('message_id')
        return None
    else:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/editMessageText"
        data = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "reply_markup": json.dumps(keyboard),
        }
        requests.post(url, data=data)
        return message_id
        

class UserVerification(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='verification')
    full_name = models.CharField(max_length=255)
    id_card_1 = models.FileField(upload_to='verification/id_cards/', null=True, blank=True)
    id_card_2 = models.FileField(upload_to='verification/id_cards/', null=True, blank=True)
    employment_income_proof = models.FileField(upload_to='verification/employment/', null=True, blank=True)
    rental_history = models.FileField(upload_to='verification/rental_history/', null=True, blank=True)
    consent_to_checks = models.BooleanField(default=False)
    urgent_contact_number = models.CharField(max_length=20)
    reference_person_1 = models.CharField(max_length=255)
    reference_person_2 = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    status = models.CharField(max_length=50, default='pending', choices=[
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ])

    def __str__(self):
        return f"Verification for {self.user.email}"


class Blog(models.Model):
    image = models.ImageField(upload_to='blog_images/', null=True, blank=True)
    title = models.CharField(max_length=255)
    brief_description = models.TextField(max_length=500)
    content = models.TextField()
    created_date = models.DateTimeField(auto_now_add=True)
    writer_name = models.CharField(max_length=100)
    
    def __str__(self):
        return self.title
    

class CohostVerification(models.Model):
    ROLE_CHOICES = [
        ('host', 'Host'),
        ('cohost', 'Cohost'),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='cohost_verification')
    full_name = models.CharField(max_length=255)
    email = models.EmailField(max_length=255)  # New: Verification-specific email (may differ from user.email)
    phone_number = models.CharField(max_length=20)  # Renamed from emergency_contact_number
    telegram_username = models.CharField(max_length=100, blank=True, null=True, help_text="e.g., @username")  # New
    hosting_country = models.CharField(max_length=100)  # New
    hosting_city = models.CharField(max_length=100)  # New
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='cohost')  # New: Host or Cohost
    booking_urls = JSONField(default=list, blank=True)  # New: List of URLs, e.g., ["url1", "url2"]
    government_id = models.FileField(upload_to='cohost_verification/id_cards/', null=True, blank=True)  # Renamed from id_card
    proof_of_address = models.FileField(upload_to='cohost_verification/address/', null=True, blank=True)
    business_license = models.FileField(upload_to='cohost_verification/business/', null=True, blank=True, help_text="Optional: Business license if managing professionally")  # New (replaces experience_document)
    agreement_to_terms = models.BooleanField(default=False, help_text="Agreement to platform's co-host terms and conditions")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True),
    telegram_message_id = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        help_text='Telegram message ID for the approval request',
        db_index=True
    ),
    notification_sent = models.BooleanField(default=False),
    status = models.CharField(max_length=50, default='pending', choices=[
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ])

    def __str__(self):
        return f"Cohost Verification for {self.user.email}"  