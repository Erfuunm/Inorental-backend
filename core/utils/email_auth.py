import random
import string
import smtplib
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from django.conf import settings
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.utils.crypto import get_random_string
from django.utils import timezone
from django.core.exceptions import ImproperlyConfigured
from django.urls import reverse
from django.contrib.sites.shortcuts import get_current_site

def generate_random_password(length=12):
    """Generate a random password with specified length."""
    characters = string.ascii_letters + string.digits + string.punctuation
    password = ''.join(random.choice(characters) for _ in range(length))
    return password

def send_login_credentials(user_email, username):
    """Generate a password, update user's password, and send login credentials via email."""
    try:
        # Generate a random password
        new_password = generate_random_password()
        
        # Update or create user
        user, created = User.objects.get_or_create(
            username=username,
            defaults={'email': user_email}
        )
        
        # Set the new password
        user.set_password(new_password)
        user.save()
        
        # Email content
        subject = 'Your Login Credentials'
        message = f"""
        Dear {username},
        
        Your account has been created/updated. Here are your login credentials:
        
        Username: {username}
        Password: {new_password}
        
        Please use these credentials to log in and change your password after logging in.
        """
        
        # Send email
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user_email],
            fail_silently=False,
        )
        
        return True, f"Credentials sent to {user_email}"
    
    except Exception as e:
        return False, f"Error: {str(e)}"

def generate_email_confirmation_token():
    """Generate a secure token for email confirmation."""
    return get_random_string(length=50)

def send_confirmation_email(user, request):
    """Send an email with confirmation link to the user."""
    try:
        # Generate token
        token = generate_email_confirmation_token()
        user.email_confirmation_token = token
        user.email_confirmation_sent_at = timezone.now()
        user.save()

        # Build confirmation URL
        current_site = get_current_site(request)
        confirmation_path = reverse('confirm-email', kwargs={'token': token})
        confirmation_url = f"https://{current_site.domain}{confirmation_path}"

        # Email content
        subject = 'Please confirm your email address'
        message = f"""
        Hello {user.username},

        Thank you for registering. Please click the link below to confirm your email address:

        {confirmation_url}

        This link will expire in 24 hours.

        If you didn't create an account, please ignore this email.
        """

        # Send email
        send_mail(
            subject=subject.strip(),
            message=message.strip(),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
        return True, "Confirmation email sent"
    except Exception as e:
        return False, str(e)

def confirm_email(token):
    """Confirm user's email using the token."""
    try:
        user = User.objects.get(email_confirmation_token=token)
        
        # Check if token is expired (24 hours)
        if user.email_confirmation_sent_at < timezone.now() - timedelta(hours=24):
            return False, "Confirmation link has expired. Please request a new one."
        
        # Update user
        user.is_active = True
        user.email_verified = True
        user.email_confirmation_token = None
        user.email_confirmation_sent_at = None
        user.save()
        
        return True, "Email confirmed successfully"
    except User.DoesNotExist:
        return False, "Invalid confirmation link"
    except Exception as e:
        return False, str(e)

def configure_email_settings():
    """Ensure email settings are configured in Django settings."""
    required_settings = [
        'EMAIL_BACKEND',
        'EMAIL_HOST',
        'EMAIL_PORT',
        'EMAIL_USE_TLS',
        'EMAIL_HOST_USER',
        'EMAIL_HOST_PASSWORD',
        'DEFAULT_FROM_EMAIL'
    ]
    
    for setting in required_settings:
        if not hasattr(settings, setting):
            raise ImproperlyConfigured(f"{setting} is not configured in Django settings")