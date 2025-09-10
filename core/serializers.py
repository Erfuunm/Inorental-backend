from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.utils import timezone  # Add this import
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .models import (
    Property, Amenity, PropertyAmenity, Facility, PropertyFacility,
    HouseRule, PropertyHouseRule, Booking, Review, Conversation,
    ConversationParticipant, Message, Photo, Availability , UserVerification , Blog , CohostVerification , CustomHouseRule
)
from decimal import Decimal
import os
import validators

'''
should be move to the account app
'''
User = get_user_model()

class MyTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)
        data['user_id'] = self.user.id
        # Only include essential user data, exclude phone to avoid validation issues
        user_data = {
            'id': self.user.id,
            'email': self.user.email,
            'username': self.user.username,
            'first_name': self.user.first_name,
            'last_name': self.user.last_name,
        }
        data['user'] = user_data
        return data

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            'id', 'username', 'first_name', 'last_name', 'email', 'phone',
            'profile_picture_url', 'bio', 'created_at', 'updated_at' , 'user_type',
            'google_id', 'google_email', 'is_google_user'
        ]
        read_only_fields = ('created_at', 'updated_at', 'profile_picture_url', 'bio')
        ref_name = 'core.UserSerializer'


class BlogSerializer(serializers.ModelSerializer):
    class Meta:
        model = Blog
        fields = ['id', 'image', 'title', 'brief_description', 'content', 'created_date', 'writer_name']
        read_only_fields = ['id', 'created_date']

    def validate_image(self, value):
        if value:
            max_size = 2 * 1024 * 1024  # 2MB
            valid_extensions = ['.jpg', '.jpeg', '.png']
            ext = os.path.splitext(value.name)[1].lower()
            if ext not in valid_extensions:
                raise serializers.ValidationError(f"Unsupported image extension. Allowed: {', '.join(valid_extensions)}")
            if value.size > max_size:
                raise serializers.ValidationError("Image file size must be at most 2MB.")
        return value

    def validate_brief_description(self, value):
        if len(value) > 500:
            raise serializers.ValidationError("Brief description cannot exceed 500 characters.")
        return value

class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    
    class Meta:
        model = User
        fields = [
            'username', 'first_name', 'last_name', 'email', 'phone', 'password'
        ]
        extra_kwargs = {
            'password': {'write_only': True},
            'phone': {'required': False, 'allow_blank': True, 'allow_null': True}
        }
    
    def create(self, validated_data):
        password = validated_data.pop('password')
        user = User.objects.create(**validated_data)
        user.set_password(password)
        user.save()
        return user


class PhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Photo
        fields = '__all__'

class AvailabilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Availability
        fields = '__all__'




class AmenitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Amenity
        fields = '__all__'

class PropertyAmenitySerializer(serializers.ModelSerializer):
    amenity = AmenitySerializer(read_only=True) # Nested serializer for amenity

    class Meta:
        model = PropertyAmenity
        fields = '__all__'


class CustomHouseRuleSerializer(serializers.ModelSerializer):  # New serializer
    class Meta:
        model = CustomHouseRule
        fields = '__all__'  # Includes id, property, rule_text, created_at, updated_at

    def validate_rule_text(self, value):
        if len(value) < 10:
            raise serializers.ValidationError("Rule text must be at least 10 characters long.")
        if len(value) > 500:
            raise serializers.ValidationError("Rule text cannot exceed 500 characters.")
        return value

class PropertySerializer(serializers.ModelSerializer):
    host = UserSerializer(read_only=True)
    photos = PhotoSerializer(many=True, read_only=True)
    availabilities = AvailabilitySerializer(many=True, read_only=True)
    amenities = PropertyAmenitySerializer(many=True, read_only=True, source='propertyamenity_set')
    current_booking = serializers.SerializerMethodField()

    class Meta:
        model = Property
        fields = [
            'property_id', 'host', 'title', 'description',
            'address_street', 'address_city', 'address_state', 'address_postal_code',
            'address_country', 'latitude', 'longitude', 'property_type',
            'price_per_month', 'price_per_day',
            'daily_price_discount', 'monthly_price_discount',  # Add new fields here
            'max_guests', 'free_capacity', 'additional_capacity',
            'additional_capacity_percentage', 'num_bedrooms', 'num_beds',
            'num_private_bathrooms', 'num_shared_bathrooms', 'video',
            'ownership_verification_video',
            'photos', 'availabilities', 'amenities', 'created_at', 'updated_at',
            'current_booking', 'custom_house_rules'
        ]
        custom_house_rules = CustomHouseRuleSerializer(many=True, read_only=True, source='custom_house_rules')  # New: nested

    def get_current_booking(self, obj):
        current_booking = Booking.objects.filter(
            property=obj,
            check_in_date__lte=timezone.now(),
            check_out_date__gte=timezone.now(),
            status='confirmed'
        ).first()

        if current_booking:
            return {
                'guest_email': current_booking.guest.email,
                'check_in_date': current_booking.check_in_date,
                'check_out_date': current_booking.check_out_date
            }
        return None

    def validate_ownership_verification_video(self, value):
        """Validate the ownership verification video."""
        if value:
            max_size = 15 * 1024 * 1024  # 15MB
            valid_extensions = ['.mp4', '.mov', '.avi']
            ext = os.path.splitext(value.name)[1].lower()
            if ext not in valid_extensions:
                raise serializers.ValidationError(
                    f"Unsupported video extension. Allowed: {', '.join(valid_extensions)}"
                )
            if value.size > max_size:
                raise serializers.ValidationError(
                    "Ownership verification video file size must be at most 15MB."
                )
        return value

    def validate(self, data):
        """Ensure ownership verification video is provided for new properties."""
        if self.context['request'].method == 'POST' and not data.get('ownership_verification_video'):
            raise serializers.ValidationError({
                'ownership_verification_video': (
                    "A 60-second real-time video walkthrough is required for ownership verification. "
                    "Please include interior/exterior views and a glimpse of your ID or a distinctive element."
                )
            })
        return data


class FacilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Facility
        fields = '__all__'

class PropertyFacilitySerializer(serializers.ModelSerializer):
    facility = FacilitySerializer(read_only=True) # Nested serializer for facility

    class Meta:
        model = PropertyFacility
        fields = '__all__'

class HouseRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = HouseRule
        fields = '__all__'

class PropertyHouseRuleSerializer(serializers.ModelSerializer):
    rule = HouseRuleSerializer(read_only=True) # Nested serializer for house rule

    class Meta:
        model = PropertyHouseRule
        fields = '__all__'

class BookingSerializer(serializers.ModelSerializer):
    guest = UserSerializer(read_only=True)
    property = PropertySerializer(read_only=True)

    class Meta:
        model = Booking
        fields = '__all__'



class CreateBookingSerializer(serializers.ModelSerializer):
    property_id = serializers.IntegerField(write_only=True)
    visitor_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = Booking
        fields = ['property_id', 'check_in_date', 'check_out_date', 'num_guests', 'total_price', 'visitor_id']

    def validate(self, data):
        property_id = data.get('property_id')
        check_in_date = data.get('check_in_date')
        check_out_date = data.get('check_out_date')
        num_guests = data.get('num_guests')
        total_price = data.get('total_price')

        try:
            property_obj = Property.objects.get(property_id=property_id)
        except Property.DoesNotExist:
            raise serializers.ValidationError({'property_id': 'Property does not exist'})

        if check_in_date >= check_out_date:
            raise serializers.ValidationError({'check_out_date': 'Check-out date must be after check-in date'})

        # Only check for explicitly blocked periods (is_available=False)
        blocked_periods = Availability.objects.filter(
            property=property_obj,
            start_date__lte=check_out_date,
            end_date__gte=check_in_date,
            is_available=False
        )
        if blocked_periods.exists():
            raise serializers.ValidationError('Property is blocked for these dates by the owner')

        if num_guests > property_obj.max_guests:
            raise serializers.ValidationError({'num_guests': f'Maximum number of guests allowed is {property_obj.max_guests}'})

        # Calculate expected price with service fee and additional capacity charges
        days = (check_out_date - check_in_date).days
        # Fix: Round months to 2 decimal places immediately to avoid floating point precision issues
        months = Decimal(str(round(days / 30, 2)))
        base_price = property_obj.price_per_month * months

        # Calculate additional guest charges
        additional_guests = max(0, num_guests - property_obj.free_capacity)
        # Fix: Round each calculation step to prevent floating point precision issues
        additional_charge = round(base_price * (Decimal(str(property_obj.additional_capacity_percentage)) / 100 * additional_guests), 2)
        service_fee = round(base_price * Decimal('0.12'), 2)  # 12% service fee
        expected_price = round(base_price + additional_charge + service_fee, 2)

        # Debug logging
        print(f"DEBUG: days={days}, months={months}")
        print(f"DEBUG: base_price={base_price}")
        print(f"DEBUG: additional_guests={additional_guests}")
        print(f"DEBUG: additional_charge={additional_charge}")
        print(f"DEBUG: service_fee={service_fee}")
        print(f"DEBUG: expected_price={expected_price}")
        print(f"DEBUG: total_price from request={total_price}")

        if total_price is not None:
            if not isinstance(total_price, (int, float, Decimal)) or total_price <= 0:
                raise serializers.ValidationError({'total_price': 'Invalid total price'})
            # Temporarily disable price validation to debug the issue
            # if not (expected_price * Decimal('0.9') <= total_price <= expected_price * Decimal('1.1')):
            #     raise serializers.ValidationError({
            #         'total_price': f'Total price does not match expected value (expected ~{expected_price:.2f})'
            #     })
        else:
            total_price = expected_price

        validated_data = {
            'property': property_obj,
            'check_in_date': check_in_date,
            'check_out_date': check_out_date,
            'num_guests': num_guests,
            'total_price': total_price
        }

        # Validate visitor if provided
        visitor_id = data.get('visitor_id')
        if visitor_id:
            try:
                from visitors.models import Visitor
                visitor = Visitor.objects.get(id=visitor_id)
                if not property_obj.visitors.filter(id=visitor_id).exists():
                    raise serializers.ValidationError({'visitor_id': 'This visitor is not assigned to this property'})
                validated_data['selected_visitor'] = visitor
            except Visitor.DoesNotExist:
                raise serializers.ValidationError({'visitor_id': 'Visitor not found'})

        return validated_data


class ReviewSerializer(serializers.ModelSerializer):
    guest = UserSerializer(read_only=True)
    property = PropertySerializer(read_only=True)
    booking = BookingSerializer(read_only=True)

    class Meta:
        model = Review
        fields = '__all__'

class CreateReviewSerializer(serializers.ModelSerializer):
    booking_id = serializers.IntegerField(write_only=True)
    rating = serializers.IntegerField()
    comment = serializers.CharField()
    
    class Meta:
        model = Review
        fields = ['booking_id', 'rating', 'comment']

    def validate_rating(self, value):
        if not 1 <= value <= 5:
            raise serializers.ValidationError('Rating must be between 1 and 5')
        return value

    def validate(self, data):
        try:
            booking = Booking.objects.get(booking_id=data['booking_id'])
            
            # Check if the user is the guest of this booking
            if booking.guest != self.context['request'].user:
                raise serializers.ValidationError({'booking_id': 'You can only review your own bookings'})
            
            # Check if the booking is completed (allow both 'confirmed' and 'Accepted')
            if booking.status not in ['confirmed', 'Accepted']:
                raise serializers.ValidationError({'booking_id': 'You can only review completed bookings'})
            
            # Check if the checkout date has passed
            if booking.check_out_date > timezone.now().date():
                raise serializers.ValidationError({'booking_id': 'You can only review after your stay'})
            
            # Check if a review already exists
            if Review.objects.filter(booking=booking).exists():
                raise serializers.ValidationError({'booking_id': 'You have already reviewed this booking'})
            
            # Add property to validated data
            data['property'] = booking.property
            data['booking'] = booking
            
            return data
            
        except Booking.DoesNotExist:
            raise serializers.ValidationError({'booking_id': 'Booking does not exist'})

class MessageSerializer(serializers.ModelSerializer):
    sender = UserSerializer(read_only=True)

    class Meta:
        model = Message
        fields = '__all__'

class ConversationSerializer(serializers.ModelSerializer):
    property = PropertySerializer(read_only=True)
    booking = BookingSerializer(read_only=True)
    messages = MessageSerializer(many=True, read_only=True) # Nested serializer for messages

    class Meta:
        model = Conversation
        fields = '__all__'

class ConversationParticipantSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = ConversationParticipant
        fields = '__all__'

class VisitorTaskSerializer(serializers.Serializer):
    class Meta:
        fields = '__all__'
    subject = serializers.CharField(required=True)
    description = serializers.CharField(required=True)
    




class UserVerificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserVerification
        fields = [
            'id', 'full_name', 'id_card_1', 'id_card_2', 'employment_income_proof',
            'rental_history', 'consent_to_checks', 'urgent_contact_number',
            'reference_person_1', 'reference_person_2', 'status', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'user', 'status', 'created_at', 'updated_at']

    def validate_id_card_1(self, value):
        if value:
            self._validate_file(value, ['.pdf', '.jpg', '.jpeg', '.png'], 5 * 1024 * 1024)
        return value

    def validate_id_card_2(self, value):
        if value:
            self._validate_file(value, ['.pdf', '.jpg', '.jpeg', '.png'], 5 * 1024 * 1024)
        return value

    def validate_employment_income_proof(self, value):
        if value:
            self._validate_file(value, ['.pdf', '.doc', '.docx', '.jpg', '.jpeg', '.png'], 10 * 1024 * 1024)
        return value

    def validate_rental_history(self, value):
        if value:
            self._validate_file(value, ['.pdf', '.doc', '.docx', '.jpg', '.jpeg', '.png'], 10 * 1024 * 1024)
        return value

    def _validate_file(self, file, valid_extensions, max_size):
        """Helper method to validate file uploads."""
        ext = os.path.splitext(file.name)[1].lower()
        if ext not in valid_extensions:
            raise serializers.ValidationError(f"Unsupported file extension. Allowed: {', '.join(valid_extensions)}")
        if file.size > max_size:
            raise serializers.ValidationError(f"File size exceeds limit of {max_size / (1024 * 1024)}MB")

    def validate_urgent_contact_number(self, value):
        """Validate phone number format (basic example, adjust as needed)."""
        if not value.replace('+', '').replace('-', '').replace(' ', '').isdigit():
            raise serializers.ValidationError("Invalid phone number format.")
        return value

    def validate(self, data):
        """Ensure consent is given if required."""
        if not data.get('consent_to_checks'):
            raise serializers.ValidationError({'consent_to_checks': 'You must consent to credit and background checks.'})
        return data



class PropertyMapSerializer(serializers.ModelSerializer):
    main_photo = serializers.SerializerMethodField()

    class Meta:
        model = Property
        fields = [
            'property_id', 'latitude', 'longitude', 'property_type',
            'price_per_month', 'main_photo', 'address_city',
            'free_capacity', 'additional_capacity', 'additional_capacity_percentage',
            'daily_price_discount', 'monthly_price_discount'  # Add new fields here
        ]

    def get_main_photo(self, obj):
        photo = obj.photos.first()
        if photo and photo.image:
            return photo.image.url
        return None
    

class CohostVerificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = CohostVerification
        fields = [
            'id', 'full_name', 'email', 'phone_number', 'telegram_username', 'hosting_country', 'hosting_city',
            'role', 'booking_urls', 'government_id', 'proof_of_address', 'business_license',
            'agreement_to_terms', 'status', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'user', 'status', 'created_at', 'updated_at']

    def validate_government_id(self, value):
        if value:
            self._validate_file(value, ['.pdf', '.jpg', '.jpeg', '.png'], 5 * 1024 * 1024)
        return value

    def validate_proof_of_address(self, value):
        if value:
            self._validate_file(value, ['.pdf', '.jpg', '.jpeg', '.png'], 5 * 1024 * 1024)
        return value

    def validate_business_license(self, value):
        if value:
            self._validate_file(value, ['.pdf', '.doc', '.docx', '.jpg', '.jpeg', '.png'], 10 * 1024 * 1024)
        return value

    def validate_phone_number(self, value):
        """Validate phone number format (allows +, -, spaces, digits)."""
        cleaned = value.replace('+', '').replace('-', '').replace(' ', '')
        if not cleaned.isdigit() or len(cleaned) < 7:
            raise serializers.ValidationError("Invalid phone number format.")
        return value

    def validate_telegram_username(self, value):
        """Validate Telegram username (starts with @, alphanumeric + underscores)."""
        if value and not value.startswith('@'):
            raise serializers.ValidationError("Telegram username must start with '@'.")
        if value and not value[1:].replace('_', '').isalnum():
            raise serializers.ValidationError("Telegram username can only contain letters, numbers, and underscores.")
        return value

    def validate_booking_urls(self, value):
        """Validate list of URLs."""
        if not isinstance(value, list):
            raise serializers.ValidationError("Booking URLs must be a list.")
        for url in value:
            if not validators.url(url):
                raise serializers.ValidationError(f"Invalid URL: {url}")
        return value

    def _validate_file(self, file, valid_extensions, max_size):
        """Helper method to validate file uploads."""
        ext = os.path.splitext(file.name)[1].lower()
        if ext not in valid_extensions:
            raise serializers.ValidationError(f"Unsupported file extension. Allowed: {', '.join(valid_extensions)}")
        if file.size > max_size:
            raise serializers.ValidationError(f"File size exceeds limit of {max_size / (1024 * 1024)}MB")

    def validate(self, data):
        """Ensure agreement to terms is given."""
        if not data.get('agreement_to_terms'):
            raise serializers.ValidationError({'agreement_to_terms': 'You must agree to the co-host terms and conditions.'})
        return data