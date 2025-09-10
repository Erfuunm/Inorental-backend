import json
import logging
import requests
from datetime import datetime

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth import get_user_model as auth_get_user_model
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.shortcuts import get_object_or_404

from rest_framework import viewsets, generics, permissions, status, filters
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.generics import CreateAPIView
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from django_filters.rest_framework import DjangoFilterBackend
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

import stripe
import jwt
from jira import JIRA
from openai import AzureOpenAI

from .models import (
    Property, PropertyStatus, Booking, Availability, 
    TelegramTask, TelegramTaskStatus, TelegramTaskNote,
    UserVerification, Amenity, PropertyAmenity, Facility, PropertyFacility, HouseRule, PropertyHouseRule, Photo, Review,
    Conversation, ConversationParticipant, Message, CohostVerification, Blog , CustomHouseRule
)
from .serializers import (
    PropertySerializer, BookingSerializer, ReviewSerializer,
    UserVerificationSerializer, AmenitySerializer, PropertyAmenitySerializer, FacilitySerializer, PropertyFacilitySerializer,
    HouseRuleSerializer, PropertyHouseRuleSerializer, PhotoSerializer, AvailabilitySerializer,
    ConversationSerializer, ConversationParticipantSerializer, MessageSerializer, UserSerializer, CohostVerificationSerializer,
    UserRegistrationSerializer, MyTokenObtainPairSerializer, CreateBookingSerializer, PropertyMapSerializer, BlogSerializer, CreateReviewSerializer , CustomHouseRuleSerializer
)
from .permissions import IsAdminOrReadOnly, IsHostOrReadOnly
from .utils.email_auth import send_confirmation_email, confirm_email

# Google OAuth imports
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests



# Get the user model
User = auth_get_user_model()
stripe.api_key = settings.STRIPE_LIVE_SECRET_KEY if settings.STRIPE_LIVE_MODE else settings.STRIPE_TEST_SECRET_KEY


# Constants
TELEGRAM_BOT_TOKEN = getattr(settings, 'TELEGRAM_BOT_TOKEN', '7505951725:AAGA238XBarSfLZX4sZfnH80Fj-wyXq59-Q')
TELEGRAM_GROUP_ID = getattr(settings, 'TELEGRAM_GROUP_ID', '')
FRONTEND_URL = getattr(settings, 'FRONTEND_URL', '')

logger = logging.getLogger(__name__)

# Google OAuth settings
GOOGLE_CLIENT_ID = "402794204991-us8jbfe1klds6vb0se8fjgv715f2palm.apps.googleusercontent.com"
GOOGLE_CLIENT_SECRET = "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"

class AvailabilityViewSet(viewsets.ModelViewSet):
    queryset = Availability.objects.all()
    serializer_class = AvailabilitySerializer
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)

    @swagger_auto_schema(
        operation_description="List and manage property availabilities",
        responses={200: AvailabilitySerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Create new property availability",
        request_body=AvailabilitySerializer,
        responses={201: AvailabilitySerializer()}
    )
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(property_id=self.request.data.get('property'))

class PhotoViewSet(viewsets.ModelViewSet):
    queryset = Photo.objects.all()
    serializer_class = PhotoSerializer
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)

    def perform_create(self, serializer):
        serializer.save(property_id=self.request.data.get('property'))

class UserRegistrationView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = UserRegistrationSerializer
    permission_classes = (permissions.AllowAny,)

    @swagger_auto_schema(
        operation_description="Register a new user",
        responses={201: UserSerializer()}
    )

    def perform_create(self, serializer):
        user = serializer.save()
        user.is_active = True  # Set to True for now since email confirmation is commented out
        user.save()
        
        # Send confirmation email
        # success, message = send_confirmation_email(user, self.request)
        # if not success:
        #     logger.error(f"Failed to send confirmation email: {message}")
        #     # Don't fail the registration, just log the error
        # user.save()

class UserLoginView(APIView):
    permission_classes = (permissions.AllowAny,)
    serializer_class = MyTokenObtainPairSerializer
    @swagger_auto_schema(
        operation_description="Login user and obtain JWT token",
        request_body=MyTokenObtainPairSerializer,
        responses={200: openapi.Response('Successful login', MyTokenObtainPairSerializer)}
    )

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
            
            # Get the user by email (since frontend sends email)
            email = request.data.get('email')
            if not email:
                return Response(
                    {'error': 'Email is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            try:
                user = User.objects.get(email=email)
            except User.DoesNotExist:
                return Response(
                    {'error': 'Invalid credentials'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Check if email is verified
            if not user.is_active:
                return Response(
                    {'error': 'Please verify your email address before logging in.'},
                    status=status.HTTP_403_FORBIDDEN
                )
                
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

        return Response(serializer.validated_data)

class UserLogoutView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def post(self, request):
        # For JWT, logging out typically means invalidating the token on the client side.
        # If you want to blacklist tokens, you'd implement that here.
        # For now, we'll just return a success message.
        logout(request) # This logs out the Django session, which might still be active.
        return Response({'message': 'Successfully logged out.'})

class UserProfileView(generics.RetrieveUpdateAPIView):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def get_object(self):
        return self.request.user


class PropertyViewSet(viewsets.ModelViewSet):
    queryset = Property.objects.all()
    serializer_class = PropertySerializer
    permission_classes = (permissions.AllowAny,)
    parser_classes = (MultiPartParser, FormParser)  

    def perform_create(self, serializer):
        # Set the host to the current user
        instance = serializer.save(host=self.request.user)
        
        # Auto-approve if user is staff, otherwise set to pending
        if self.request.user.is_staff:
            instance.status = PropertyStatus.APPROVED
            instance.save(update_fields=['status'])
        else:
            # For non-staff users, send for approval
            instance.status = PropertyStatus.PENDING
            instance.save(update_fields=['status'])
            
            # Send approval request to Telegram with ownership verification video
            self._send_property_for_approval(instance)
    
    def get_queryset(self):
        queryset = super().get_queryset()
        
        # For non-authenticated users, only show approved properties
        if not self.request.user.is_authenticated:
            return queryset.filter(status=PropertyStatus.APPROVED)
            
        # For authenticated users, show their own properties regardless of status
        # and other users' approved properties
        return queryset.filter(
            models.Q(host=self.request.user) | 
            models.Q(status=PropertyStatus.APPROVED)
        )

    filter_backends = (DjangoFilterBackend, SearchFilter, OrderingFilter)
    
    filterset_fields = {
        'property_type': ['exact'],
        'address_city': ['exact'],
        'address_state': ['exact'],
        'address_country': ['exact'],
        'max_guests': ['exact', 'gte', 'lte'],
        'price_per_month': ['exact', 'gte', 'lte'],
        'num_bedrooms': ['exact', 'gte', 'lte'],
        'num_beds': ['exact', 'gte', 'lte'],
        'num_private_bathrooms': ['exact', 'gte', 'lte'],
        'num_shared_bathrooms': ['exact', 'gte', 'lte'],
        'status': ['exact'],
    }
    
    search_fields = ['title', 'description', 'address_street', 'address_city', 'address_state', 'address_country', 'property_type']
    
    ordering_fields = ['price_per_month', 'created_at', 'updated_at']
    ordering = ['-created_at']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Property.objects.none()

        queryset = Property.objects.all()
        
        if self.request.user.is_authenticated:
            if self.request.query_params.get('my_properties') == 'true':
                queryset = queryset.filter(host=self.request.user)
        
        check_in = self.request.query_params.get('check_in')
        check_out = self.request.query_params.get('check_out')
        if check_in and check_out:
            try:
                check_in_date = datetime.strptime(check_in, '%Y-%m-%d').date()
                check_out_date = datetime.strptime(check_out, '%Y-%m-%d').date()
                
                booked_properties = Booking.objects.filter(
                    Q(check_in_date__lt=check_out_date) & 
                    Q(check_out_date__gt=check_in_date) &
                    Q(status='confirmed')
                ).values_list('property_id', flat=True)
                
                queryset = queryset.exclude(id__in=booked_properties)
                
                # Properties are available by default unless explicitly marked as unavailable
                # Only exclude properties that have explicit availability records with is_available=False
                # for the requested date range
                properties_with_unavailable_periods = queryset.filter(
                    availabilities__start_date__lte=check_out_date,
                    availabilities__end_date__gte=check_in_date,
                    availabilities__is_available=False
                )
                queryset = queryset.exclude(id__in=properties_with_unavailable_periods)
            except ValueError:
                pass

        amenities = self.request.query_params.getlist('amenities')
        if amenities:
            for amenity in amenities:
                queryset = queryset.filter(propertyamenity__amenity__name=amenity)

        facilities = self.request.query_params.getlist('facilities')
        if facilities:
            for facility in facilities:
                queryset = queryset.filter(propertyfacility__facility__name=facility)

        return queryset.distinct()

    def perform_create(self, serializer):
        # New properties are created with 'pending' status by default
        serializer.save(host=self.request.user, status=PropertyStatus.PENDING)
        
        # If the user is staff/admin, auto-approve the property
        if self.request.user.is_staff:
            property = serializer.instance
            property.status = PropertyStatus.APPROVED
            property.save(update_fields=['status'])
        # Otherwise, send for approval via Telegram webhook
        else:
            self._send_property_for_approval(serializer.instance)
    

    def _send_property_for_approval(self, property):

        """Send property approval request to Telegram channel"""
        try:
            bot_token = getattr(settings, 'TELEGRAM_BOT_TOKEN', None)
            chat_id = getattr(settings, 'TELEGRAM_GROUP_ID', None)
            
            if not bot_token or not chat_id:
                logger.warning("Telegram bot token or chat ID not configured")
                return
                
            property_url = f"{settings.FRONTEND_URL}/properties/{property.property_id}"
            video_url = property.ownership_verification_video.url if property.ownership_verification_video else "No video provided"
            
            message = (
                f"🚀 *New Property Pending Approval*\n"
                f"🏠 *Title*: {property.title}\n"
                f"📍 *Location*: {property.address_city}, {property.address_country}\n"
                f"💰 *Price/month*: ${property.price_per_month}\n"
                f"👤 *Host*: {property.host.get_full_name() or property.host.email}\n"
                f"📹 *Ownership Verification Video*: {video_url}\n"
                f"\n[View Property]({property_url})"
            )
            
            # Create inline keyboard with Approve/Reject buttons
            keyboard = {
                "inline_keyboard": [
                    [
                        {"text": "✅ Approve", "callback_data": f"property_{property.property_id}_APPROVE"},
                        {"text": "❌ Reject", "callback_data": f"property_{property.property_id}_REJECT"}
                    ]
                ]
            }

            
            # Send message to Telegram
            url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
            payload = {
                "chat_id": chat_id,
                "text": message,
                "parse_mode": "Markdown",
                "reply_markup": json.dumps(keyboard)
            }
            
            response = requests.post(url, data=payload)
            response.raise_for_status()
            
            # Save the message ID to update it later
            message_data = response.json()
            property.telegram_message_id = message_data.get('result', {}).get('message_id')
            property.save(update_fields=['telegram_message_id'])
            
        except Exception as e:
            logger.error(f"Error sending property for approval: {str(e)}")

    @action(detail=True, methods=['get'])
    def visitors(self, request, pk=None):
        """
        Get all visitors assigned to this property
        """
        property_obj = self.get_object()
        visitors = property_obj.visitors.all()
        
        from visitors.serializers import VisitorSerializer
        serializer = VisitorSerializer(visitors, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def visitor_booking_urls(self, request, pk=None):
        """
        Get all visitors for this property with their booking URLs for a specific booking
        """
        property_obj = self.get_object()
        booking_id = request.query_params.get('booking_id')
        
        if not booking_id:
            return Response(
                {'error': 'booking_id parameter is required'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            booking = Booking.objects.get(booking_id=booking_id)
            visitors = property_obj.visitors.all()
            
            visitor_data = []
            for visitor in visitors:
                booking_url = visitor.generate_booking_url(booking)
                visitor_data.append({
                    'id': visitor.id,
                    'name': visitor.name,
                    'booking_url': booking_url,
                    'display_name': visitor.name
                })
            
            return Response(visitor_data)
        except Booking.DoesNotExist:
            return Response(
                {'error': 'Booking not found'}, 
                status=status.HTTP_404_NOT_FOUND
            )

    @action(detail=True, methods=['get'])
    def visitors_with_booking_urls(self, request, pk=None):
        """
        Get all visitors for this property with pre-filled booking URLs
        """
        property_obj = self.get_object()
        visitors = property_obj.visitors.all()
        
        # Get current user info
        user = request.user
        if not user.is_authenticated:
            return Response(
                {'error': 'User must be authenticated'}, 
                status=status.HTTP_401_UNAUTHORIZED
            )
        
        # Get booking_id from query params to use the same unique_code
        booking_id = request.query_params.get('booking_id')
        unique_code = None
        
        if booking_id:
            try:
                booking = Booking.objects.get(booking_id=booking_id)
                unique_code = booking.unique_code
            except Booking.DoesNotExist:
                return Response(
                    {'error': 'Booking not found'}, 
                    status=status.HTTP_404_NOT_FOUND
                )
        else:
            # Generate a temporary unique code if no booking exists
            import random
            unique_code = '{:05d}'.format(random.randint(0, 99999))
        
        visitor_data = []
        for visitor in visitors:
            # Generate pre-filled URL with user info
            import urllib.parse

            gmap_query = (
                f"{property_obj.address_street}, {property_obj.address_city}, "
                f"{property_obj.address_state}, {property_obj.address_country}"
            )
            if property_obj.latitude and property_obj.longitude:
                gmap_query = f"{property_obj.address_street}"
            gmap_url = f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(gmap_query)}"
            
            data = {
                'NAME': f"{user.first_name} {user.last_name}".strip() or user.email,
                'EMAIL': user.email,  # Added user email
                'NUMBER': getattr(user, 'phone', '') or '',
                'PROPERTY': property_obj.title,
                'IDNUM': unique_code,
                'GMAP': gmap_url  # Added Google Maps URL
            }
            
            # Build the URL with query parameters
            query_string = urllib.parse.urlencode(data)
            booking_url = f"{visitor.booking_url}?{query_string}"
            
            visitor_data.append({
                'id': visitor.id,
                'name': visitor.name,
                'booking_url': booking_url,
                'display_name': visitor.name
            })
        
        return Response(visitor_data)


class HostPropertyViewSet(PropertyViewSet):
    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False) or not self.request.user.is_authenticated:
            return Property.objects.none()
        self.queryset = self.queryset.filter(host=self.request.user).all()
        return super().get_queryset()

class AmenityViewSet(viewsets.ModelViewSet):
    queryset = Amenity.objects.all()
    serializer_class = AmenitySerializer
    permission_classes = (IsAdminOrReadOnly,) # Only admin can manage amenities

class PropertyAmenityViewSet(viewsets.ModelViewSet):
    queryset = PropertyAmenity.objects.all()
    serializer_class = PropertyAmenitySerializer
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)

class FacilityViewSet(viewsets.ModelViewSet):
    queryset = Facility.objects.all()
    serializer_class = FacilitySerializer
    permission_classes = (IsAdminOrReadOnly,) # Only admin can manage facilities

class PropertyFacilityViewSet(viewsets.ModelViewSet):
    queryset = PropertyFacility.objects.all()
    serializer_class = PropertyFacilitySerializer
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)

class HouseRuleViewSet(viewsets.ModelViewSet):
    queryset = HouseRule.objects.all()
    serializer_class = HouseRuleSerializer
    permission_classes = (IsAdminOrReadOnly,) # Only admin can manage house rules

class PropertyHouseRuleViewSet(viewsets.ModelViewSet):
    queryset = PropertyHouseRule.objects.all()
    serializer_class = PropertyHouseRuleSerializer
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)


class BookingViewSet(viewsets.ModelViewSet):
    queryset = Booking.objects.all()
    serializer_class = BookingSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Booking.objects.none()
            
        if not self.request.user.is_authenticated:
            return Booking.objects.none()
            
        if self.request.user.is_staff:
            return Booking.objects.all()
            
        return Booking.objects.filter(guest=self.request.user) | \
               Booking.objects.filter(property__host=self.request.user)

    def get_serializer_class(self):
        if self.action == 'create_booking':
            return CreateBookingSerializer
        return BookingSerializer

    @action(detail=False, methods=['post'])
    def create_booking(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        property_obj = serializer.validated_data['property']
        check_in_date = serializer.validated_data['check_in_date']
        check_out_date = serializer.validated_data['check_out_date']
        
        # Check if the property can be booked
        if not property_obj.can_be_booked(check_in_date, check_out_date):
            return Response(
                {
                    'error': 'This property is not available for booking on the selected dates. It may be already booked or unavailable.'
                },
                status=status.HTTP_400_BAD_REQUEST
            )
        
        booking_data = {
            'guest': request.user,
            'property': property_obj,
            'check_in_date': check_in_date,
            'check_out_date': check_out_date,
            'num_guests': serializer.validated_data['num_guests'],
            'total_price': serializer.validated_data['total_price'],
            'status': 'pending'
        }
        
        # Add selected visitor if provided
        if 'selected_visitor' in serializer.validated_data:
            booking_data['selected_visitor'] = serializer.validated_data['selected_visitor']
        
        booking = Booking.objects.create(**booking_data)

        response_serializer = BookingSerializer(booking)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"])
    def payment(self, request, pk=None):
        booking = Booking.objects.get(pk=pk)
        # Calculate amount based on price_per_month
        days = (booking.check_out_date - booking.check_in_date).days
        # Fix: Round months to 2 decimal places immediately to avoid floating point precision issues
        months = round(days / 30, 2)  # Approximate months
        amount = int(booking.property.price_per_month * months * 100)  # Updated from price_per_night
        # customer, created = Customer.get_or_create(subscriber=request.user)  # TODO: Implement Customer model or use djstripe Customer
        session = stripe.checkout.Session.create(
            line_items=[{
                'price_data': {
                    'currency': 'usd',
                    'unit_amount': amount,
                    'product_data': {
                        'name': 'Rental Price',
                        'description': 'Total Price of Rental',
                        'images': ["https://gitlab.canadacentral.cloudapp.azure.com/inorental-backend/media/inorental.png"],
                    },
                },
                'quantity': 1,
            }],
            mode='payment',
            success_url=self.reverse_action("payment-confirm", args=[booking.booking_id]),
            cancel_url=self.reverse_action("payment-cancle", args=[booking.booking_id]),
        )
        booking.payment_session = session.id
        booking.save()
        return Response({"url": session.url}, status=status.HTTP_200_OK)

    @action(detail=True, methods=["get"], name="booking-payment-confirm", permission_classes=[IsAdminOrReadOnly])
    def payment_confirm(self, request, pk=None):
        booking = Booking.objects.get(pk=pk)
        checkout_session = stripe.checkout.Session.retrieve(
            booking.payment_session,
            expand=['line_items'],
        )
        if checkout_session.payment_status == 'paid':            
            booking.status = 'paid'
            booking.save()
        return Response({"status": checkout_session.payment_status}, status=status.HTTP_200_OK)
    
    @action(detail=True, methods=["get"], name="booking-payment-cancle", permission_classes=[IsAdminOrReadOnly])
    def payment_cancle(self, request, pk=None):
        pass

class ConversationViewSet(viewsets.ModelViewSet):
    queryset = Conversation.objects.all()
    serializer_class = ConversationSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def get_queryset(self):
        # Handle schema generation for Swagger
        if getattr(self, 'swagger_fake_view', False):
            return Conversation.objects.none()
            
        if not self.request.user.is_authenticated:
            return Conversation.objects.none()
            
        # Handle unauthenticated users during schema generation
        if not self.request.user.is_authenticated:
            return Conversation.objects.none()
        return Conversation.objects.filter(conversationparticipant__user=self.request.user).distinct()

class ConversationParticipantViewSet(viewsets.ModelViewSet):
    queryset = ConversationParticipant.objects.all()
    serializer_class = ConversationParticipantSerializer
    permission_classes = (permissions.IsAuthenticated,)

class MessageViewSet(viewsets.ModelViewSet):
    queryset = Message.objects.all()
    serializer_class = MessageSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def get_queryset(self):
        # Handle schema generation for Swagger
        if getattr(self, 'swagger_fake_view', False):
            return Message.objects.none()
            
        if not self.request.user.is_authenticated:
            return Message.objects.none()
            
        # Handle unauthenticated users during schema generation
        if not self.request.user.is_authenticated:
            return Message.objects.none()
        # Users can only see messages in conversations they are part of
        return Message.objects.filter(conversation__conversationparticipant__user=self.request.user).distinct()

    def perform_create(self, serializer):
        serializer.save(sender=self.request.user)


class ReviewViewSet(viewsets.ModelViewSet):
    queryset = Review.objects.all()
    serializer_class = ReviewSerializer
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Review.objects.none()

        queryset = Review.objects.all().select_related('guest', 'property', 'booking')
        
        # Filter by property if property_id is provided
        property_id = self.request.query_params.get('property_id')
        if property_id:
            queryset = queryset.filter(property_id=property_id)
        
        # Filter by user if user_id is provided
        user_id = self.request.query_params.get('user_id')
        if user_id:
            # Only allow users to view their own reviews or admins to view any reviews
            if not self.request.user.is_staff and str(self.request.user.id) != str(user_id):
                return Review.objects.none()
            queryset = queryset.filter(guest_id=user_id)
        
        return queryset.order_by('-created_at')

    def get_serializer_class(self):
        if self.action == 'create_review':
            return CreateReviewSerializer
        return ReviewSerializer

    @action(detail=False, methods=['post'])
    def create_review(self, request):
        # Check if user is verified
        try:
            verification = UserVerification.objects.get(user=request.user)
            if verification.status != 'approved':
                return Response(
                    {'error': 'Only verified users can submit reviews. Please complete your verification first.'},
                    status=status.HTTP_403_FORBIDDEN
                )
        except UserVerification.DoesNotExist:
            return Response(
                {'error': 'You must be a verified user to submit a review. Please complete your verification first.'},
                status=status.HTTP_403_FORBIDDEN
            )
            
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        # Check if user has already reviewed this booking
        booking = serializer.validated_data['booking']
        if Review.objects.filter(booking=booking, guest=request.user).exists():
            return Response(
                {'error': 'You have already reviewed this booking.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Create review with validated data
        review = Review.objects.create(
            guest=request.user,
            property=serializer.validated_data['property'],
            booking=booking,
            rating=serializer.validated_data['rating'],
            comment=serializer.validated_data['comment']
        )

        # Return the created review using the main serializer
        response_serializer = ReviewSerializer(review)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)

    def perform_create(self, serializer):
        serializer.save(guest=self.request.user)

class PropertyReviewsView(APIView):
    permission_classes = (AllowAny,)
    def get(self, request, property_id):
        reviews = Review.objects.filter(property_id=property_id)
        serializer = ReviewSerializer(reviews, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

class UserReviewsView(APIView):
    def get(self, request, user_id):
        reviews = Review.objects.filter(user_id=user_id)
        serializer = ReviewSerializer(reviews, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

class AssignJiraTaskView(APIView):
    def post(self, request):
        title = request.data.get("title")
        description = request.data.get("description")
        if not title or not description:
            return Response({"error": "Title and description required."}, status=400)

        # Connect to Jira
        jira = JIRA(
            server=settings.JIRA_SERVER,
            basic_auth=(settings.JIRA_USERNAME, settings.JIRA_API_TOKEN)
        )

        # Fetch assignable users for the project
        assignable_users = jira.search_assignable_users_for_projects(
            username='',  # empty string returns all assignable users
            project=settings.JIRA_PROJECT_KEY,
            maxResults=100
        )
        if not assignable_users:
            return Response({"error": "No assignable users found in Jira."}, status=400)

        # Build a list of usernames or accountIds (for Jira Cloud, use accountId)
        user_ids = [user.accountId for user in assignable_users]

        # Find user with least open tasks
        user_task_counts = {}
        for user_id in user_ids:
            jql = f"assignee={user_id} AND statusCategory != Done"
            issues = jira.search_issues(jql)
            user_task_counts[user_id] = len(issues)

        # Assign to user with least tasks
        assignee = min(user_task_counts, key=user_task_counts.get)

        # Create Jira issue
        issue_dict = {
            'project': {'key': settings.JIRA_PROJECT_KEY},
            'summary': title,
            'description': description,
            'issuetype': {'name': 'Task'},
            'assignee': {'id': assignee},  # For Jira Cloud, use 'id' (accountId)
        }
        issue = jira.create_issue(fields=issue_dict)

        return Response({"issue_key": issue.key, "assignee": assignee}, status=201)

class AddTelegramTaskView(APIView):
    def post(self, request):
        title = request.data.get("title")
        description = request.data.get("description")
        if not title or not description:
            return Response({"error": "Title and description required."}, status=400)

        # Step 1: Get all chat IDs from Telegram
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getUpdates"
        resp = requests.get(url)
        if resp.status_code != 200:
            return Response({"error": "Failed to fetch chat IDs from Telegram."}, status=500)
        data = resp.json()
        chat_ids = set()
        if "result" in data:
            for update in data["result"]:
                message = update.get("message") or update.get("edited_message")
                if message and "chat" in message:
                    chat_ids.add(message["chat"]["id"])

        if not chat_ids:
            return Response({"error": "No chat IDs found. Please message the bot first."}, status=400)

        # Step 2: Send the message to each chat ID
        message = f" the title is {title} and the description is {description}" 
        send_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        failed = []
        for chat_id in chat_ids:
            payload = {
                "chat_id": chat_id,
                "text": message
            }
            send_resp = requests.post(send_url, data=payload)
            if send_resp.status_code != 200:
                failed.append(chat_id)

        if failed:
            return Response({"message": "Task sent to some chats, but failed for: " + str(failed)}, status=207)
        return Response({"message": "Task sent to all chats."}, status=201)
    




class TelegramChatIDsView(APIView):
    def get(self, request):
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getUpdates"
        resp = requests.get(url)
        if resp.status_code != 200:
            return Response({"error": "Failed to fetch updates from Telegram."}, status=500)
        data = resp.json()
        chat_ids = set()
        chats = []
        if "result" in data:
            for update in data["result"]:
                message = update.get("message") or update.get("edited_message")
                if message and "chat" in message:
                    chat = message["chat"]
                    chat_id = chat["id"]
                    if chat_id not in chat_ids:
                        chat_ids.add(chat_id)
                        chats.append({
                            "chat_id": chat_id,
                            "type": chat.get("type"),
                            "title": chat.get("title"),
                            "username": chat.get("username"),
                            "first_name": chat.get("first_name"),
                            "last_name": chat.get("last_name"),
                        })
        return Response({"chats": chats})

class PropertyCreateView(APIView):
    parser_classes = (MultiPartParser, FormParser)

    parser_classes = (MultiPartParser, FormParser)

# Helper to send a task with inline keyboard

def send_cohost_verification_to_telegram(verification, bot_token, chat_id=None):
    """
    Send a cohost verification request to the specified Telegram chat.
    
    Args:
        verification: The CohostVerification instance to approve
        bot_token: Telegram bot token
        chat_id: Telegram chat ID to send the message to (defaults to TELEGRAM_GROUP_ID)
    
    Returns:
        dict: Response from Telegram API or None if failed
    """
    if chat_id is None:
        chat_id = TELEGRAM_GROUP_ID
    
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    
    # Create inline keyboard with Approve/Reject buttons
    keyboard = {
        "inline_keyboard": [
            [
                {"text": "✅ Approve", "callback_data": f"cohost_{verification.email}_APPROVE"},
                {"text": "❌ Reject", "callback_data": f"cohost_{verification.email}_REJECT"}
            ]
        ]
    }
    
    # Format the message with cohost verification details
    message = (
        f"👤 *New Cohost Verification Request*\n\n"
        f"*Name:* {verification.full_name}\n"
        f"*Email:* {verification.email}\n"
        f"*Phone:* {verification.phone_number}\n"
        f"*Agreed to Terms:* {'✅' if verification.agreement_to_terms else '❌'}\n\n"
        f"*Documents Submitted:*\n"
        f"- ID Card: {'✅' if verification.id_card else '❌'}\n"
        f"- Proof of Address: {'✅' if verification.proof_of_address else '❌'}\n"
        f"- business_license Document: {'✅' if verification.business_license else '❌'}\n\n"
        f"_Status is : {verification.status}_"
    )
    
    try:
        response = requests.post(
            url,
            json={
                "chat_id": chat_id,
                "text": message,
                "parse_mode": "Markdown",
                "reply_markup": json.dumps(keyboard)
            },
            timeout=10
        )
        
        # Save the message ID to the verification for later reference
        if response.status_code == 200:
            result = response.json()
            if result.get('ok') and result.get('result', {}).get('message_id'):
                # If you want to store the telegram message ID, you can add a field to the model
                verification.telegram_message_id = result['result']['message_id']
                verification.save(update_fields=['telegram_message_id'])
                pass
        return response.json()
    except Exception as e:
        logger.error(f"Error sending cohost verification request: {str(e)}")
        return None


def send_property_approval_request(property, bot_token, chat_id=None):
    """
    Send a property approval request to the specified Telegram chat.
    
    Args:
        property: The Property instance to approve
        bot_token: Telegram bot token
        chat_id: Telegram chat ID to send the message to (defaults to TELEGRAM_GROUP_ID)
    
    Returns:
        dict: Response from Telegram API or None if failed
    """
    if chat_id is None:
        chat_id = TELEGRAM_GROUP_ID
    
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    
    # Create inline keyboard with Approve/Reject buttons
    keyboard = {
        "inline_keyboard": [
            [
                {"text": "✅ Approve", "callback_data": f"property_{property.property_id}_APPROVE"},
                {"text": "❌ Reject", "callback_data": f"property_{property.property_id}_REJECT"}
            ]
        ]
    }
    # Format the message with property details and ownership verification video
    video_url = property.ownership_verification_video.url if property.ownership_verification_video else "No video provided"
    # Format the message with property details
    message = (
        f"🏠 *New Property Needs Approval*\n\n"
        f"*Title:* {property.title}\n"
        f"*Type:* {property.get_property_type_display()}\n"
        f"*Location:* {property.address_city}, {property.address_country}\n"
        f"*Price:* ${property.price_per_month}/month\n"
        f"*Host:* {property.host.get_full_name() or property.host.email}\n"
        f"*Ownership Verification Video:* {video_url}\n\n"
        f"_ID: {property.property_id}_"
    )
    
    try:
        response = requests.post(
            url,
            json={
                "chat_id": chat_id,
                "text": message,
                "parse_mode": "Markdown",
                "reply_markup": json.dumps(keyboard)
            },
            timeout=10
        )
        
        # Save the message ID to the property for later reference
        if response.status_code == 200:
            result = response.json()
            if result.get('ok') and result.get('result', {}).get('message_id'):
                property.telegram_message_id = result['result']['message_id']
                property.save(update_fields=['telegram_message_id'])
        
        return response.json()
    except Exception as e:
        logger.error(f"Error sending property approval request: {str(e)}")
        return None


def send_task_to_telegram(chat_id, task, bot_token, notes=None):
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    keyboard = {
        "inline_keyboard": [
            [
                {"text": "Accept", "callback_data": f"task_{task.id}_ACCEPT"},
                {"text": "Reject", "callback_data": f"task_{task.id}_REJECT"},
                {"text": "Follow up", "callback_data": f"task_{task.id}_FOLLOWUP"},
            ],
            [
                {"text": "Add Note", "callback_data": f"task_{task.id}_ADDNOTE"},
            ]
        ]
    }
    # Try to get phone or phone_number from the user (guest)
    phone = None
    if hasattr(task.booking.guest, 'phone'):
        phone = task.booking.guest.phone
    elif hasattr(task.booking.guest, 'phone_number'):
        phone = task.booking.guest.phone_number
    else:
        phone = '-'
    text = (
        f"Task: {task.title}\n"
        f"Description: {task.description}\n"
        f"Phone: {phone}"
    )
    if notes:
        text += f"\n\nNotes:\n" + "\n".join(f"- {n.note}" for n in notes)
    payload = {
        "chat_id": chat_id,
        "text": text,
        "reply_markup": json.dumps(keyboard)
    }
    requests.post(url, data=payload)

# Placeholder for scheduling follow-up (should be replaced with Celery or cron)
def schedule_followup(user, task, chat_id, bot_token):
    # Set followup_date for tomorrow
    status, _ = TelegramTaskStatus.objects.get_or_create(user=user, task=task)
    status.status = 'followup'
    status.followup_date = timezone.now().date() + timezone.timedelta(days=1)
    status.save()
    # In production, schedule a job to call send_task_to_telegram at followup_date
    pass

# To keep track of users waiting for note input (in-memory, for demo; use DB/cache in prod)
waiting_for_note = {}

@method_decorator(csrf_exempt, name='dispatch')
class TelegramWebhookView(APIView):
    permission_classes = [permissions.AllowAny]
    def post(self, request):
        data = request.data
        logger.info(f"Received webhook data: {data}")
        bot_token = TELEGRAM_BOT_TOKEN

        # Handle callback_query (button pressed)
        if "callback_query" in data:
            callback = data["callback_query"]
            chat_id = callback["message"]["chat"]["id"]
            user_id = callback["from"]["id"]
            data_id = callback["data"]  # e.g., "booking_123_ACCEPT" or "task_123_ACCEPT"
            parts = data_id.split('_')
            if len(parts) < 3:
                return Response({"ok": False, "error": "Invalid callback data"})
            
            item_type = parts[0]  # "booking" or "task"
            item_id = int(parts[1])
            action = parts[2]

            # For demo, use first user
            user = User.objects.first()

            if item_type == "booking":
                try:
                    booking = Booking.objects.get(booking_id=item_id)
                    if action == "ACCEPT":
                        booking.status = 'Accepted'
                        booking.save()
                        # Mark the property as unavailable for the booking period
                        from core.models import Availability
                        try:
                            logger.info(f"Attempting to create Availability: property={booking.property}, start_date={booking.check_in_date}, end_date={booking.check_out_date}")
                            Availability.objects.create(
                                property=booking.property,
                                start_date=booking.check_in_date,
                                end_date=booking.check_out_date,
                                is_available=False
                            )
                            logger.info("Availability created successfully.")
                        except Exception as e:
                            logger.error(f"Failed to create Availability: {e}")
                    elif action == "REJECT":
                        booking.status = 'Rejected'
                        booking.save()
                    elif action == "FOLLOWUP":
                        booking.status = 'Follow Up'
                        booking.save()
                    elif action == "RELOAD":
                        # Just reload the message with the latest data
                        if booking.telegram_message_id:
                            from core.models import send_booking_to_telegram
                            send_booking_to_telegram(
                                booking,
                                edit=True,
                                message_id=booking.telegram_message_id,
                                chat_id=chat_id
                            )
                        requests.post(
                            f"https://api.telegram.org/bot{bot_token}/answerCallbackQuery",
                            data={"callback_query_id": callback["id"], "text": "Booking reloaded!"}
                        )
                        return Response({"ok": True})
                    # Edit the original Telegram message
                    if booking.telegram_message_id and action != "RELOAD":
                        from core.models import send_booking_to_telegram
                        send_booking_to_telegram(
                            booking,
                            edit=True,
                            message_id=booking.telegram_message_id,
                            chat_id=chat_id
                        )
                    # Always answer callback
                    requests.post(
                        f"https://api.telegram.org/bot{bot_token}/answerCallbackQuery",
                        data={"callback_query_id": callback["id"]}
                    )
                except Booking.DoesNotExist:
                    requests.post(
                        f"https://api.telegram.org/bot{bot_token}/answerCallbackQuery",
                        data={"callback_query_id": callback["id"], "text": "Booking not found", "show_alert": True}
                    )
                    return Response({"ok": False, "error": "Booking not found"})

            elif item_type == "task":
                try:
                    task = TelegramTask.objects.get(id=item_id)
                    status, _ = TelegramTaskStatus.objects.get_or_create(user=user, task=task)
                    message_id = callback["message"]["message_id"]
                    if action == "ACCEPT":
                        status.status = 'accepted'
                        status.save()
                        if task.booking:
                            task.booking.status = 'accepted'
                            task.booking.save()
                        # Edit message to show accepted and remove buttons
                        requests.post(
                            f"https://api.telegram.org/bot{bot_token}/editMessageText",
                            data={
                                "chat_id": chat_id,
                                "message_id": message_id,
                                "text": f"Task accepted!\n\n{task.title}\n{task.description}"
                            }
                        )
                        requests.post(
                            f"https://api.telegram.org/bot{bot_token}/answerCallbackQuery",
                            data={"callback_query_id": callback["id"], "text": "Task accepted!"}
                        )
                    elif action == "REJECT":
                        status.status = 'rejected'
                        status.save()
                        if task.booking:
                            task.booking.status = 'rejected'
                            task.booking.save()
                        requests.post(
                            f"https://api.telegram.org/bot{bot_token}/editMessageText",
                            data={
                                "chat_id": chat_id,
                                "message_id": message_id,
                                "text": f"Task rejected.\n\n{task.title}\n{task.description}"
                            }
                        )
                        requests.post(
                            f"https://api.telegram.org/bot{bot_token}/answerCallbackQuery",
                            data={"callback_query_id": callback["id"], "text": "Task rejected."}
                        )
                    elif action == "FOLLOWUP":
                        schedule_followup(user, task, chat_id, bot_token)
                        requests.post(
                            f"https://api.telegram.org/bot{bot_token}/editMessageText",
                            data={
                                "chat_id": chat_id,
                                "message_id": message_id,
                                "text": f"Task will be sent again tomorrow for follow up.\n\n{task.title}\n{task.description}"
                            }
                        )
                        requests.post(
                            f"https://api.telegram.org/bot{bot_token}/answerCallbackQuery",
                            data={"callback_query_id": callback["id"], "text": "Task will be sent again tomorrow for follow up."}
                        )
                    elif action == "ADDNOTE":
                        waiting_for_note[user_id] = item_id
                        requests.post(
                            f"https://api.telegram.org/bot{bot_token}/answerCallbackQuery",
                            data={"callback_query_id": callback["id"], "text": "Please send your note as a message."}
                        )
                        requests.post(f"https://api.telegram.org/bot{bot_token}/sendMessage", 
                                    data={"chat_id": chat_id, "text": "Please send your note as a message."})
                except TelegramTask.DoesNotExist:
                    requests.post(
                        f"https://api.telegram.org/bot{bot_token}/answerCallbackQuery",
                        data={"callback_query_id": callback["id"], "text": "Task not found", "show_alert": True}
                    )
                    return Response({"ok": False, "error": "Task not found"})

            if item_type == "cohost":
                try:
                    verification = CohostVerification.objects.get(id=item_id)
                    message_id = callback["message"]["message_id"]
                    
                    if action == "APPROVE":
                        verification.status = 'approved'
                        verification.save()
                        
                        # Update user role to cohost if not already
                        if verification.user.role != 'cohost':
                            verification.user.role = 'cohost'
                            verification.user.save()
                        
                        # Update the message to show it was approved
                        message = (
                            "✅ *Cohost Verification Approved*\n\n"
                            "*Name:* {0}\n"
                            "*Email:* {1}\n"
                            "*Approved by:* {2}\n\n"
                            "_Verification ID: {3}_".format(
                                verification.full_name,
                                verification.user.email,
                                user.get_full_name() or 'Admin',
                                verification.id
                            )
                        )
                        send_cohost_verification_to_telegram(verification, edit=True, message_id=message_id, chat_id=chat_id)
                        # Edit the original message to remove buttons and show approval
                        requests.post(
                            f"https://api.telegram.org/bot{bot_token}/editMessageText",
                            data={
                                "chat_id": chat_id,
                                "message_id": message_id,
                                "text": message,
                                "parse_mode": "Markdown"
                            }
                        )
                        
                        # Send confirmation to the user who pressed the button
                        requests.post(
                            f"https://api.telegram.org/bot{bot_token}/answerCallbackQuery",
                            data={"callback_query_id": callback["id"], "text": "Cohost verification approved!"}
                        )
                        
                    elif action == "REJECT":
                        verification.status = 'rejected'
                        verification.save()
                        
                        # Update the message to show it was rejected
                        message = (
                            "❌ *Cohost Verification Rejected*\n\n"
                            "*Name:* {0}\n"
                            "*Email:* {1}\n"
                            "*Rejected by:* {2}\n\n"
                            "_Verification ID: {3}_".format(
                                verification.full_name,
                                verification.user.email,
                                user.get_full_name() or 'Admin',
                                verification.id
                            )
                        )
                        
                        # Edit the original message to remove buttons and show rejection
                        requests.post(
                            "https://api.telegram.org/bot{0}/editMessageText".format(bot_token),
                            data={
                                "chat_id": chat_id,
                                "message_id": message_id,
                                "text": message,
                                "parse_mode": "Markdown"
                            }
                        )
                        
                        # Send confirmation to the user who pressed the button
                        requests.post(
                            "https://api.telegram.org/bot{0}/answerCallbackQuery".format(bot_token),
                            data={"callback_query_id": callback["id"], "text": "Cohost verification rejected!"}
                        )
                    
                    return Response({"ok": True})
                    
                except CohostVerification.DoesNotExist:
                    requests.post(
                        f"https://api.telegram.org/bot{bot_token}/answerCallbackQuery",
                        data={"callback_query_id": callback["id"], "text": "Cohost verification not found", "show_alert": True}
                    )
                    return Response({"ok": False, "error": "Cohost verification not found"})
             
            else:
                # Always answer callback for unknown types
                requests.post(
                    f"https://api.telegram.org/bot{bot_token}/answerCallbackQuery",
                    data={"callback_query_id": callback["id"], "text": "Unknown action", "show_alert": True}
                )
                return Response({"ok": False, "error": "Unknown action"})

            return Response({"ok": True})

        # Handle message (note input)
        elif "message" in data:
            message = data["message"]
            chat_id = message["chat"]["id"]
            user_id = message["from"]["id"]
            text = message.get("text", "")
            # For demo, use first user
            user = User.objects.first()
            if user_id in waiting_for_note:
                task_id = waiting_for_note.pop(user_id)
                task = TelegramTask.objects.get(id=task_id)
                TelegramTaskNote.objects.create(user=user, task=task, note=text)
                requests.post(f"https://api.telegram.org/bot{bot_token}/sendMessage", 
                            data={"chat_id": chat_id, "text": "Note added to the task."})
            return Response({"ok": True})

        return Response({"ok": True})
    




class PropertyApprovalWebhookView(APIView):
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        data = request.data
        logger.info(f"Received property approval webhook data: {data}")
        bot_token = TELEGRAM_BOT_TOKEN

        # Handle callback_query (button pressed)
        if "callback_query" not in data:
            return Response({"ok": False, "error": "No callback data provided"}, status=400)
            
        callback = data["callback_query"]
        chat_id = callback["message"]["chat"]["id"]
        callback_id = callback["id"]
        data_id = callback["data"]  # Format: "property_123_APPROVE" or "property_123_REJECT"
        
        try:
            parts = data_id.split('_')
            if len(parts) != 3 or parts[0] != "property":
                return Response({"ok": False, "error": "Invalid callback data format"}, status=400)
                
            property_id = int(parts[1])
            action = parts[2].upper()
            
            # Get the property
            property = Property.objects.get(property_id=property_id)
            
            if action == "APPROVE":
                property.status = PropertyStatus.APPROVED
                property.save()
                
                # Update the message to show it was approved
                requests.post(
                    f"https://api.telegram.org/bot{bot_token}/editMessageText",
                    data={
                        "chat_id": chat_id,
                        "message_id": callback["message"]["message_id"],
                        "text": f"✅ Property Approved!\n\n{property.title}\n{property.address_city}, {property.address_country}\n\nStatus: Approved"
                    }
                )
                
                # Notify the host
                if property.host.telegram_chat_id:
                    requests.post(
                        f"https://api.telegram.org/bot{bot_token}/sendMessage",
                        data={
                            "chat_id": property.host.telegram_chat_id,
                            "text": f"🎉 Your property has been approved!\n\n{property.title}\n{property.address_city}, {property.address_country}\n\nIt's now live on our platform!"
                        }
                    )
                
            elif action == "REJECT":
                property.status = PropertyStatus.REJECTED
                property.save()
                
                # Update the message to show it was rejected
                requests.post(
                    f"https://api.telegram.org/bot{bot_token}/editMessageText",
                    data={
                        "chat_id": chat_id,
                        "message_id": callback["message"]["message_id"],
                        "text": f"❌ Property Rejected\n\n{property.title}\n{property.address_city}, {property.address_country}\n\nStatus: Rejected"
                    }
                )
                
                # Notify the host
                if property.host.telegram_chat_id:
                    requests.post(
                        f"https://api.telegram.org/bot{bot_token}/sendMessage",
                        data={
                            "chat_id": property.host.telegram_chat_id,
                            "text": f"ℹ️ Your property listing was not approved.\n\n{property.title}\n{property.address_city}, {property.address_country}\n\nPlease review our property guidelines and try again."
                        }
                    )
            
            # Answer the callback query
            requests.post(
                f"https://api.telegram.org/bot{bot_token}/answerCallbackQuery",
                data={"callback_query_id": callback_id}
            )
            
            return Response({"ok": True})
            
        except Property.DoesNotExist:
            requests.post(
                f"https://api.telegram.org/bot{bot_token}/answerCallbackQuery",
                data={"callback_query_id": callback_id, "text": "Property not found", "show_alert": True}
            )
            return Response({"ok": False, "error": "Property not found"}, status=404)
            
        except Exception as e:
            logger.error(f"Error in property approval webhook: {str(e)}")
            return Response({"ok": False, "error": str(e)}, status=500)


class UserVerificationCreateView(generics.GenericAPIView):
    queryset = UserVerification.objects.all()
    serializer_class = UserVerificationSerializer
    permission_classes = (permissions.IsAuthenticated,)
    parser_classes = (MultiPartParser, FormParser)

    def get(self, request):
        try:
            verification = UserVerification.objects.get(user=request.user)
            serializer = self.get_serializer(verification)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except UserVerification.DoesNotExist:
            return Response(
                {'error': 'Verification record not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

    def post(self, request):
        if UserVerification.objects.filter(user=request.user).exists():
            return Response(
                {'error': 'Verification record already exists for this user.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(user=self.request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def patch(self, request):
        try:
            verification = UserVerification.objects.get(user=request.user)
            serializer = self.get_serializer(verification, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        except UserVerification.DoesNotExist:
            return Response(
                {'error': 'Verification record not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

class UserVerificationUpdateView(generics.UpdateAPIView):
    queryset = UserVerification.objects.all()
    serializer_class = UserVerificationSerializer
    permission_classes = (permissions.IsAuthenticated,)
    parser_classes = (MultiPartParser, FormParser)

    def get_object(self):
        try:
            return UserVerification.objects.get(user=self.request.user)
        except UserVerification.DoesNotExist:
            return Response(
                {'error': 'Verification record not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

    def patch(self, request, *args, **kwargs):
        # Override to ensure partial updates are handled correctly
        instance = self.get_object()
        if isinstance(instance, Response):
            return instance
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)

class UserVerificationPendingListView(generics.ListAPIView):
    queryset = UserVerification.objects.filter(status='pending')
    serializer_class = UserVerificationSerializer
    permission_classes = (permissions.AllowAny,)  # Change to IsAdminUser for admin-only access later
    
    def get(self, request, *args, **kwargs):
        print(f"UserVerificationPendingListView accessed")
        print(f"QuerySet count: {self.get_queryset().count()}")
        return super().get(request, *args, **kwargs)

class UserVerificationStatusUpdateView(generics.UpdateAPIView):
    queryset = UserVerification.objects.all()
    serializer_class = UserVerificationSerializer
    permission_classes = (permissions.AllowAny,)  # Change to IsAdminUser for admin-only access later
    
    def patch(self, request, *args, **kwargs):
        verification_id = kwargs.get('pk')
        new_status = request.data.get('status')
        
        try:
            verification = UserVerification.objects.get(id=verification_id)
            verification.status = new_status
            verification.save()
            return Response({'status': 'success', 'message': f'Verification {new_status}'})
        except UserVerification.DoesNotExist:
            return Response({'error': 'Verification not found'}, status=404)
        except Exception as e:
            return Response({'error': str(e)}, status=500)


class UserVerificationStatusView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def get(self, request):
        try:
            verification = UserVerification.objects.get(user=request.user)
            # Prepare fields status
            fields_status = {
                'full_name': bool(verification.full_name),
                'id_card_1': bool(verification.id_card_1),
                'id_card_2': bool(verification.id_card_2),
                'employment_income_proof': bool(verification.employment_income_proof),
                'rental_history': bool(verification.rental_history),
                'consent_to_checks': verification.consent_to_checks,
                'urgent_contact_number': bool(verification.urgent_contact_number),
                'reference_person_1': bool(verification.reference_person_1),
                'reference_person_2': bool(verification.reference_person_2)
            }
            return Response({
                'verified': verification.status == 'approved',
                'status': verification.status,
                'fields': fields_status
            }, status=status.HTTP_200_OK)
        except UserVerification.DoesNotExist:
            return Response({
                'verified': False,
                'status': 'not_submitted',
                'fields': {
                    'full_name': False,
                    'id_card_1': False,
                    'id_card_2': False,
                    'employment_income_proof': False,
                    'rental_history': False,
                    'consent_to_checks': False,
                    'urgent_contact_number': False,
                    'reference_person_1': False,
                    'reference_person_2': False
                }
            }, status=status.HTTP_200_OK)
        



class PropertyMapView(generics.ListAPIView):
    queryset = Property.objects.all().prefetch_related('photos')
    serializer_class = PropertyMapSerializer
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)

    @swagger_auto_schema(
        operation_description="List all properties with map-related data (latitude, longitude, property type, price per month, and main photo)",
        responses={200: PropertyMapSerializer(many=True)}
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)        
    



class ChatGPTView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    @swagger_auto_schema(
        operation_description="Send a message to the ChatGPT AI with conversation history and receive a response",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='The current user message'),
                'history': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'sender': openapi.Schema(type=openapi.TYPE_STRING, description='Sender of the message (user or ai)'),
                            'content': openapi.Schema(type=openapi.TYPE_STRING, description='Message content'),
                        }
                    ),
                    description='Array of up to 10 previous messages in the conversation'
                ),
            },
            required=['message']
        ),
        responses={
            200: openapi.Response('Successful response with AI message', openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'response': openapi.Schema(type=openapi.TYPE_STRING, description='The AI response')
                }
            )),
            400: 'Bad Request',
            500: 'Internal Server Error'
        }
    )
    def post(self, request):
        logger.info(f"Chat request from user {request.user.id}: {request.data.get('message')}")
        try:
            client = AzureOpenAI(
                api_key=settings.AZURE_OPENAI_API_KEY,
                api_version=settings.AZURE_OPENAI_API_VERSION,
                azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
                timeout=30.0,  # Increase timeout to 30 seconds
                max_retries=5  # Increase retries
            )

            user_message = request.data.get("message")
            history = request.data.get("history", [])

            if not user_message:
                return Response(
                    {"error": "Message is required"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Fetch all properties that are available for booking
            now = timezone.now().date()
            # Get all properties that can be booked (not blocked by availability)
            properties = Property.objects.all()
            
            # Filter out properties that are explicitly marked as unavailable for today
            properties = properties.exclude(
                availabilities__start_date__lte=now,
                availabilities__end_date__gte=now,
                availabilities__is_available=False
            )
            
            # If no properties found, get all properties (for demo/testing purposes)
            if not properties.exists():
                properties = Property.objects.all()
            def format_property(p):
                return f"""{p.title} (ID: {p.property_id})\n{p.description}\n{p.address_street}, {p.address_city}\n${p.price_per_month}/month\n{p.property_type} - {p.max_guests} guests\n"""
            properties_text = "\n".join([format_property(p) for p in properties])
            
            # Log the properties being sent to AI for debugging
            logger.info(f"Properties being sent to AI: {[p.property_id for p in properties]}")
            logger.info(f"Properties text: {properties_text}")

            # Construct conversation context
            messages = [
                {
                    "role": "system",
                    "content": """You are Max, a helpful real estate agent. Your main goals are:\n1. First, understand what the user is looking for (budget, location, type of place).\n2. Show them relevant properties.\n3. When they show interest, share the property link: https://skyinorental.com/House/{property_id}\n\nCRITICAL: Only use property IDs that are listed below. Do NOT make up or guess property IDs. Only reference properties that are actually provided in the list.\n\nIMPORTANT: When sharing property links, always provide them in perfect state - no parentheses around them, no extra formatting, just the clean URL.\n\nLANGUAGE RULES:\n- If the user sends a message in English, respond in English and continue the conversation in English.\n- If the user sends a message in French, respond in French and continue the conversation in French.\n- If the user sends a message in Persian, respond in Persian and continue the conversation in Persian.\n- Do NOT switch languages mid-conversation. Maintain the same language throughout the entire conversation.\n\nTry not to recommend rentals at first, get to know what they want first. Do not get contact info from them.\nKeep your responses brief, casual, and conversational. Use a friendly and approachable tone, and keep answers short and to the point.\n\nHere are the ONLY available properties you can reference in your answers:\n""" + properties_text
                }
            ]

            # Add history (up to 10 messages)
            if history:
                past_messages = "\n".join(
                    f"{msg['sender'].capitalize()}: {msg['content']}" for msg in history[-10:]
                )
                messages.append({
                    "role": "user",
                    "content": f"As I asked you in the past:\n{past_messages}\n\nNow answer this: {user_message}"
                })
            else:
                messages.append({"role": "user", "content": user_message})

            response = client.chat.completions.create(
                model=settings.AZURE_OPENAI_MODEL,
                messages=messages,
                max_tokens=150,
                temperature=0.7
            )

            ai_response = response.choices[0].message.content

            return Response(
                {"response": ai_response},
                status=status.HTTP_200_OK
            )

        except Exception as e:
            logger.error(f"ChatGPT error: {str(e)}")
            return Response(
                {"error": f"Failed to process request: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class ForgotPasswordView(APIView):
    permission_classes = (permissions.AllowAny,)

    @swagger_auto_schema(
        operation_description="Send a new password to the user's email address.",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'email': openapi.Schema(type=openapi.TYPE_STRING, description='User email'),
                'username': openapi.Schema(type=openapi.TYPE_STRING, description='Username (optional)'),
            },
            required=['email']
        ),
        responses={200: openapi.Response('Password reset email sent'), 400: 'Bad Request'}
    )
    def post(self, request):
        email = request.data.get('email')
        username = request.data.get('username')
        if not email:
            return Response({'error': 'Email is required.'}, status=400)
        # If username is not provided, try to get it from the email
        if not username:
            from django.contrib.auth import get_user_model
            User = get_user_model()
            try:
                user = User.objects.get(email=email)
                username = user.username
            except User.DoesNotExist:
                return Response({'error': 'User with this email does not exist.'}, status=404)
        from core.utils.email_auth import send_login_credentials
        success, message = send_login_credentials(email, username)
        if success:
            return Response({'message': message}, status=200)
        else:
            return Response({'error': message}, status=500)


class EmailConfirmationView(APIView):
    permission_classes = [AllowAny]
    
    def get(self, request, token):
        """Confirm user's email using the token."""
        success, message = confirm_email(token)
        
        if success:
            return Response(
                {"detail": message},
                status=status.HTTP_200_OK
            )
        return Response(
            {"detail": message},
            status=status.HTTP_400_BAD_REQUEST
        )


class GoogleAuthView(APIView):
    permission_classes = (permissions.AllowAny,)
    
    @swagger_auto_schema(
        operation_description="Authenticate user with Google OAuth token",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'id_token': openapi.Schema(type=openapi.TYPE_STRING, description='Google ID token'),
            },
            required=['id_token']
        ),
        responses={
            200: openapi.Response('Successful Google authentication', openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'access': openapi.Schema(type=openapi.TYPE_STRING, description='JWT access token'),
                    'refresh': openapi.Schema(type=openapi.TYPE_STRING, description='JWT refresh token'),
                    'user': openapi.Schema(type=openapi.TYPE_OBJECT, description='User data')
                }
            )),
            400: 'Bad Request',
            401: 'Unauthorized'
        }
    )
    
    def post(self, request):
        try:
            id_token_data = request.data.get('id_token')
            if not id_token_data:
                return Response(
                    {'error': 'ID token is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Verify the Google ID token
            idinfo = id_token.verify_oauth2_token(
                id_token_data, 
                google_requests.Request(), 
                GOOGLE_CLIENT_ID
            )
            
            # Extract user information from the token
            google_id = idinfo['sub']
            email = idinfo['email']
            first_name = idinfo.get('given_name', '')
            last_name = idinfo.get('family_name', '')
            profile_picture = idinfo.get('picture', '')
            
            # Check if user exists
            try:
                user = User.objects.get(email=email)
                # Update Google-specific fields if user exists
                user.google_id = google_id
                user.google_email = email
                user.is_google_user = True
                if profile_picture and not user.profile_picture_url:
                    user.profile_picture_url = profile_picture
                user.save()
            except User.DoesNotExist:
                # Create new user
                username = email.split('@')[0]  # Use email prefix as username
                # Ensure username is unique
                base_username = username
                counter = 1
                while User.objects.filter(username=username).exists():
                    username = f"{base_username}{counter}"
                    counter += 1
                
                user = User.objects.create(
                    username=username,
                    email=email,
                    first_name=first_name,
                    last_name=last_name,
                    google_id=google_id,
                    google_email=email,
                    is_google_user=True,
                    profile_picture_url=profile_picture,
                    is_active=True  # Google users are automatically verified
                )
            
            # Generate JWT tokens
            from rest_framework_simplejwt.tokens import RefreshToken
            refresh = RefreshToken.for_user(user)
            
            # Prepare user data for response
            user_data = {
                'id': user.id,
                'email': user.email,
                'username': user.username,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'profile_picture_url': user.profile_picture_url,
                'is_google_user': user.is_google_user,
            }
            
            return Response({
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'user': user_data
            }, status=status.HTTP_200_OK)
            
        except ValueError as e:
            # Invalid token
            return Response(
                {'error': 'Invalid Google token'},
                status=status.HTTP_401_UNAUTHORIZED
            )
        except Exception as e:
            logger.error(f"Google authentication error: {str(e)}")
            return Response(
                {'error': 'Authentication failed'},
                status=status.HTTP_400_BAD_REQUEST
            )


class AzureAuthView(APIView):
    permission_classes = (permissions.AllowAny,)

    @swagger_auto_schema(
        operation_description="Authenticate user with Azure Entra ID ID token",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'id_token': openapi.Schema(type=openapi.TYPE_STRING, description='Azure ID token'),
            },
            required=['id_token']
        ),
        responses={
            200: openapi.Response('Successful Azure authentication', openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'access': openapi.Schema(type=openapi.TYPE_STRING, description='JWT access token'),
                    'refresh': openapi.Schema(type=openapi.TYPE_STRING, description='JWT refresh token'),
                    'user': openapi.Schema(type=openapi.TYPE_OBJECT, description='User data')
                }
            )),
            400: 'Bad Request',
            401: 'Unauthorized'
        }
    )
    def post(self, request):
        try:
            id_token_str = request.data.get('id_token')
            if not id_token_str:
                return Response({'error': 'ID token is required'}, status=status.HTTP_400_BAD_REQUEST)

            logger.info(f"Azure auth request received for token length: {len(id_token_str)}")
            logger.info(f"Token starts with: {id_token_str[:50]}...")

            # Support CIAM/B2C domain, tenant domain and optional policy
            tenant_domain = getattr(settings, 'AZURE_TENANT_DOMAIN', getattr(settings, 'AZURE_TENANT_ID', None))
            client_id = getattr(settings, 'AZURE_CLIENT_ID', None)
            ciam_domain = getattr(settings, 'AZURE_DOMAIN', None)
            policy = getattr(settings, 'AZURE_POLICY', None)
            
            logger.info(f"Using tenant_domain: {tenant_domain}, client_id: {client_id}, ciam_domain: {ciam_domain}")
            
            if not tenant_domain or not client_id:
                return Response({'error': 'Azure configuration is missing on server'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

            # Build discovery keys URL
            if ciam_domain:
                if policy:
                    jwks_url = f"https://{ciam_domain}/{tenant_domain}/{policy}/discovery/v2.0/keys"
                else:
                    jwks_url = f"https://{ciam_domain}/{tenant_domain}/discovery/v2.0/keys"
            else:
                jwks_url = f"https://login.microsoftonline.com/{tenant_domain}/discovery/v2.0/keys"
            
            logger.info(f"Using JWKS URL: {jwks_url}")

            try:
                # Fetch JWKS and find the signing key
                jwks_response = requests.get(jwks_url)
                jwks_response.raise_for_status()
                jwks_data = jwks_response.json()
                
                # Find the key that matches the JWT header
                import jwt
                header = jwt.get_unverified_header(id_token_str)
                key_id = header.get('kid')
                
                if not key_id:
                    logger.error("No key ID (kid) found in JWT header")
                    return Response({'error': 'Invalid JWT header'}, status=status.HTTP_400_BAD_REQUEST)
                
                # Find the matching key in JWKS
                signing_key = None
                for key in jwks_data.get('keys', []):
                    if key.get('kid') == key_id:
                        signing_key = key
                        break
                
                if not signing_key:
                    logger.error(f"No matching key found for kid: {key_id}")
                    return Response({'error': 'No matching signing key found'}, status=status.HTTP_400_BAD_REQUEST)
                
                logger.info("Successfully found signing key from JWKS")
                
                # Convert JWK to PEM format for PyJWT
                from cryptography.hazmat.primitives.asymmetric import rsa
                from cryptography.hazmat.primitives import serialization
                from cryptography.hazmat.backends import default_backend
                
                # Extract RSA components from JWK
                n = int.from_bytes(jwt.utils.base64url_decode(signing_key['n']), 'big')
                e = int.from_bytes(jwt.utils.base64url_decode(signing_key['e']), 'big')
                
                # Create RSA public key
                public_key = rsa.RSAPublicNumbers(e, n).public_key(backend=default_backend())
                
                # Serialize to PEM format
                pem_key = public_key.public_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PublicFormat.SubjectPublicKeyInfo
                )
                
            except Exception as jwks_error:
                logger.error(f"JWKS error: {str(jwks_error)}")
                return Response({'error': f'JWKS error: {str(jwks_error)}'}, status=status.HTTP_400_BAD_REQUEST)

            try:
                decoded = jwt.decode(
                    id_token_str,
                    pem_key,
                    algorithms=["RS256"],
                    audience=client_id,
                    options={
                        "verify_exp": True,
                    }
                )
                logger.info(f"Token decoded successfully. Claims: {list(decoded.keys())}")
            except Exception as decode_error:
                logger.error(f"Token decode error: {str(decode_error)}")
                return Response({'error': f'Token decode error: {str(decode_error)}'}, status=status.HTTP_400_BAD_REQUEST)

            # Extract claims
            azure_oid = decoded.get('oid') or decoded.get('sub')
            email = decoded.get('preferred_username') or decoded.get('email')
            first_name = decoded.get('given_name', '')
            last_name = decoded.get('family_name', '')
            name = decoded.get('name')
            
            logger.info(f"Extracted claims - oid: {azure_oid}, email: {email}, name: {name}")

            if not email:
                # Some tenants may not include email; fallback to UPN if it looks like an email
                upn = decoded.get('upn')
                if upn and '@' in upn:
                    email = upn
            if not email:
                logger.error("No email found in token claims")
                return Response({'error': 'Email not present in token'}, status=status.HTTP_400_BAD_REQUEST)

            # Find or create user
            try:
                user = User.objects.get(email=email.lower())
                logger.info(f"Found existing user: {user.email}")
                user.azure_oid = azure_oid
                user.azure_email = email
                user.is_azure_user = True
                if not user.first_name and first_name:
                    user.first_name = first_name
                if not user.last_name and last_name:
                    user.last_name = last_name
                if name and not (user.first_name or user.last_name):
                    parts = name.split(' ')
                    user.first_name = parts[0]
                    user.last_name = ' '.join(parts[1:]) if len(parts) > 1 else ''
                user.save()
            except User.DoesNotExist:
                logger.info(f"Creating new user for email: {email}")
                username = email.split('@')[0]
                base_username = username
                counter = 1
                while User.objects.filter(username=username).exists():
                    username = f"{base_username}{counter}"
                    counter += 1
                user = User.objects.create(
                    username=username,
                    email=email,
                    first_name=first_name or (name.split(' ')[0] if name else ''),
                    last_name=last_name or (' '.join(name.split(' ')[1:]) if name and len(name.split(' ')) > 1 else ''),
                    azure_oid=azure_oid,
                    azure_email=email,
                    is_azure_user=True,
                    is_active=True,
                )

            from rest_framework_simplejwt.tokens import RefreshToken
            refresh = RefreshToken.for_user(user)
            logger.info(f"Generated JWT tokens for user: {user.email}")

            user_data = {
                'id': user.id,
                'email': user.email,
                'username': user.username,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'profile_picture_url': user.profile_picture_url,
                'is_azure_user': getattr(user, 'is_azure_user', False),
            }

            return Response({
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'user': user_data
            }, status=status.HTTP_200_OK)
        except jwt.ExpiredSignatureError:
            logger.error("Token expired")
            return Response({'error': 'Expired token'}, status=status.HTTP_401_UNAUTHORIZED)
        except Exception as e:
            logger.error(f"Azure authentication error: {str(e)}")
            return Response({'error': 'Authentication failed'}, status=status.HTTP_400_BAD_REQUEST)


class BlogViewSet(viewsets.ModelViewSet):
    queryset = Blog.objects.all()
    serializer_class = BlogSerializer
    permission_classes = (permissions.IsAuthenticated,)

    
    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Blog.objects.none()
        return Blog.objects.all().order_by('-created_date')

    @swagger_auto_schema(
        operation_description="List all blog posts (public access)",
        responses={200: BlogSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Create a new blog post (authenticated users only)",
        request_body=BlogSerializer,
        responses={201: BlogSerializer()}
    )
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Update an existing blog post (authenticated users only)",
        request_body=BlogSerializer,
        responses={200: BlogSerializer()}
    )
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Delete a blog post (authenticated users only)",
        responses={204: "No Content"}
    )
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)
    




class CohostVerificationCreateView(generics.GenericAPIView):
    queryset = CohostVerification.objects.all()
    serializer_class = CohostVerificationSerializer
    permission_classes = (permissions.IsAuthenticated,)
    parser_classes = (MultiPartParser, FormParser)

    def get(self, request):
        try:
            verification = CohostVerification.objects.get(user=request.user)

            serializer = self.get_serializer(verification)
            send_cohost_verification_to_telegram(verification, bot_token=TELEGRAM_BOT_TOKEN,chat_id=TELEGRAM_GROUP_ID);
            return Response(serializer.data, status=status.HTTP_200_OK)
        except CohostVerification.DoesNotExist:
            return Response(
                {'error': 'Co-host verification record not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

    def post(self, request):
        if CohostVerification.objects.filter(user=request.user).exists():
            return Response(
                {'error': 'Co-host verification record already exists for this user.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(user=self.request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def patch(self, request):
        try:
            verification = CohostVerification.objects.get(user=request.user)
            serializer = self.get_serializer(verification, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        except CohostVerification.DoesNotExist:
            return Response(
                {'error': 'Co-host verification record not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

class CohostVerificationPendingListView(generics.ListAPIView):
    queryset = CohostVerification.objects.filter(status='pending')
    serializer_class = CohostVerificationSerializer
    permission_classes = (AllowAny,)  # Change to IsAdminUser for admin-only access later
    
    def get(self, request, *args, **kwargs):
        # Send notifications for all pending verifications
        pending_verifications = self.get_queryset()
        for verification in pending_verifications:
            if not verification.notification_sent:  # Only send if not already sent
                send_cohost_verification_to_telegram(
                    verification, 
                    bot_token=TELEGRAM_BOT_TOKEN,
                    chat_id=TELEGRAM_GROUP_ID
                )
                # Mark as sent to prevent duplicate notifications
                verification.notification_sent = True
                verification.save(update_fields=['notification_sent'])
                
        print(f"CohostVerificationPendingListView accessed")
        print(f"QuerySet count: {pending_verifications.count()}")
        return super().get(request, *args, **kwargs)

class CohostVerificationStatusUpdateView(generics.UpdateAPIView):
    queryset = CohostVerification.objects.all()
    serializer_class = CohostVerificationSerializer
    permission_classes = (AllowAny,)  # Change to IsAdminUser for admin-only access later

    def patch(self, request, *args, **kwargs):
        verification_id = kwargs.get('pk')
        new_status = request.data.get('status')

        try:
            verification = CohostVerification.objects.get(id=verification_id)
            verification.status = new_status
            verification.save()
            send_cohost_verification_to_telegram(verification, bot_token=TELEGRAM_BOT_TOKEN,chat_id=TELEGRAM_GROUP_ID);
            return Response({'status': 'success', 'message': f'Co-host verification {new_status}'})
        except CohostVerification.DoesNotExist:
            return Response({'error': 'Co-host verification not found'}, status=404)
        except Exception as e:
            return Response({'error': str(e)}, status=500)

class CohostVerificationStatusView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def get(self, request):
        try:
            verification = CohostVerification.objects.get(user=request.user)
            fields_status = {
                'full_name': bool(verification.full_name),
                'id_card': bool(verification.id_card),
                'proof_of_address': bool(verification.proof_of_address),
                'experience_document': bool(verification.experience_document),
                'agreement_to_terms': verification.agreement_to_terms,
                'emergency_contact_number': bool(verification.emergency_contact_number)
            }
            send_cohost_verification_to_telegram(verification, bot_token=TELEGRAM_BOT_TOKEN,chat_id=TELEGRAM_GROUP_ID);
            return Response({
                'verified': verification.status == 'approved',
                'status': verification.status,
                'fields': fields_status
            }, status=status.HTTP_200_OK)
        except CohostVerification.DoesNotExist:
            return Response({
                'verified': False,
                'status': 'not_submitted',
                'fields': {
                    'full_name': False,
                    'id_card': False,
                    'proof_of_address': False,
                    'experience_document': False,
                    'agreement_to_terms': False,
                    'emergency_contact_number': False
                }
            }, status=status.HTTP_200_OK)
        


class CustomHouseRuleViewSet(viewsets.ModelViewSet):  # New ViewSet for rules endpoints
    queryset = CustomHouseRule.objects.all()
    serializer_class = CustomHouseRuleSerializer
    permission_classes = (permissions.IsAuthenticatedOrReadOnly, IsHostOrReadOnly)  # Reuse existing permission if needed; otherwise, adjust
    filter_backends = (DjangoFilterBackend,)
    filterset_fields = ['property']  # Allow filtering by property (e.g., GET ?property=1 for rules of a house)

    def perform_create(self, serializer):
        serializer.save(property_id=self.request.data.get('property'))  # Set property from request data, like Availability        