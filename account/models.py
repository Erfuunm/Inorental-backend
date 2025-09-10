from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator

class User(AbstractUser):
    # userId is inherited from AbstractUser as id
    first_name = models.CharField(max_length=30, blank=True)
    last_name = models.CharField(max_length=30, blank=True)
    email = models.EmailField(unique=True)
    phone_regex = RegexValidator(
        regex=r'^\+?1?\d{9,15}$',
        message="Phone number must be entered in the format: '+999999999'. Up to 15 digits allowed."
    )
    phone = models.CharField(validators=[phone_regex], max_length=17, blank=True, null=True)
    profile_picture_url = models.URLField(blank=True, null=True)
    bio = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    user_type = models.CharField(max_length=50, blank=True, null=True)  # New nullable field
    
    # Google OAuth fields
    google_id = models.CharField(max_length=100, blank=True, null=True, unique=True)
    google_email = models.EmailField(blank=True, null=True)
    is_google_user = models.BooleanField(default=False)

    # Azure Entra ID fields
    azure_oid = models.CharField(max_length=100, blank=True, null=True, unique=True)
    azure_email = models.EmailField(blank=True, null=True)
    is_azure_user = models.BooleanField(default=False)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']  # username is required by AbstractUser, but we use email for login

    def save(self, *args, **kwargs):
        
        if self.email:
            self.email = self.email.lower()
        
        if self.google_email:
            self.google_email = self.google_email.lower()
        
        if self.azure_email:
            self.azure_email = self.azure_email.lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email