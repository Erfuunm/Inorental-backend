from rest_framework import serializers
from .models import Visitor

class VisitorSerializer(serializers.ModelSerializer):
    """
    Serializer for the Visitor model.
    """
    
    class Meta:
        model = Visitor
        fields = ['id', 'name', 'email', 'phone', 'booking_url']
        read_only_fields = ('id',)
