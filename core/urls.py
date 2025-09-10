# core/urls.py

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from .views_rating import PropertyRatingDistributionView
from .views import EmailConfirmationView

# Create a router
router = DefaultRouter()

def get_urlpatterns():
    from .views import (
        UserRegistrationView, UserLoginView, UserLogoutView, UserProfileView,
        PropertyViewSet, HostPropertyViewSet, AmenityViewSet, PropertyAmenityViewSet, FacilityViewSet,
        PropertyFacilityViewSet, HouseRuleViewSet, PropertyHouseRuleViewSet,
        BookingViewSet, ReviewViewSet, ConversationViewSet, ConversationParticipantViewSet,
        MessageViewSet, PhotoViewSet, AvailabilityViewSet, AssignJiraTaskView, AddTelegramTaskView,
        TelegramWebhookView, UserVerificationCreateView, UserVerificationPendingListView,
        UserVerificationStatusUpdateView, UserVerificationStatusView, PropertyMapView,
        ForgotPasswordView,
        ChatGPTView, GoogleAuthView, BlogViewSet ,     CohostVerificationCreateView, CohostVerificationPendingListView,
        CohostVerificationStatusUpdateView, CohostVerificationStatusView , AzureAuthView
    )
    
    # Register existing viewsets
    router.register(r'properties', PropertyViewSet, basename='property')
    router.register(r'host-properties', HostPropertyViewSet, basename='host-property')
    router.register(r'amenities', AmenityViewSet)
    router.register(r'property-amenities', PropertyAmenityViewSet)
    router.register(r'facilities', FacilityViewSet)
    router.register(r'property-facilities', PropertyFacilityViewSet)
    router.register(r'house-rules', HouseRuleViewSet)
    router.register(r'property-house-rules', PropertyHouseRuleViewSet)
    router.register(r'bookings', BookingViewSet)
    router.register(r'reviews', ReviewViewSet)
    router.register(r'conversations', ConversationViewSet)
    router.register(r'conversation-participants', ConversationParticipantViewSet)
    router.register(r'messages', MessageViewSet)
    router.register(r'photos', PhotoViewSet)
    router.register(r'availabilities', AvailabilityViewSet)
    router.register(r'blogs', BlogViewSet, basename='blog')  
    
    urlpatterns = [
        path('register/', UserRegistrationView.as_view(), name='user-register'),
        path('login/', UserLoginView.as_view(), name='user-login'),
        path('logout/', UserLogoutView.as_view(), name='user-logout'),
        path('auth/google/', GoogleAuthView.as_view(), name='google-auth'),
        path('auth/azure/', AzureAuthView.as_view(), name='azure-auth'),
        path('properties/map-data/', PropertyMapView.as_view(), name='property-map-data'),
        path('verify/', UserVerificationCreateView.as_view(), name='user-verification'),
        path('verify/pending/', UserVerificationPendingListView.as_view(), name='user-verification-pending'),
        path('verify/<int:pk>/status/', UserVerificationStatusUpdateView.as_view(), name='user-verification-status-update'),
        path('verify/status/', UserVerificationStatusView.as_view(), name='user-verification-status'),
        path('profile/', UserProfileView.as_view(), name='user-profile'),
        path('chat/', ChatGPTView.as_view(), name='chat-gpt'),
        path('', include(router.urls)),
        path('properties/<int:property_id>/reviewsbyproperty/', views.PropertyReviewsView.as_view(), name='property-reviews'),
        path('property/approval/webhook/', views.PropertyApprovalWebhookView.as_view(), name='property-approval-webhook'),
        path('properties/<slug:property_slug>/rating-distribution/', PropertyRatingDistributionView.as_view(), name='property-rating-distribution'),
        path('properties/<int:user_id>/reviewsbyuser/', views.UserReviewsView.as_view(), name='user-reviews'),
        path('assign-jira-task/', AssignJiraTaskView.as_view(), name='assign-jira-task'),
        path('add-telegram-task/', AddTelegramTaskView.as_view(), name='add-telegram-task'),
        path('telegram/webhook/', TelegramWebhookView.as_view(), name='telegram-webhook'),
        path('forgot-password/', ForgotPasswordView.as_view(), name='forgot-password'),
        path('confirm-email/<str:token>/', EmailConfirmationView.as_view(), name='confirm-email'),
        path('verify/cohost/', CohostVerificationCreateView.as_view(), name='cohost-verification'),
        path('verify/cohost/pending/', CohostVerificationPendingListView.as_view(), name='cohost-verification-pending'),
        path('verify/cohost/<int:pk>/status/', CohostVerificationStatusUpdateView.as_view(), name='cohost-verification-status-update'),
        path('verify/cohost/status/', CohostVerificationStatusView.as_view(), name='cohost-verification-status'),
    ]
    
    return urlpatterns

urlpatterns = get_urlpatterns()