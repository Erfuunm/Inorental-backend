from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from .models import Visitor
from .serializers import VisitorSerializer
from core.models import Property

class VisitorViewSet(viewsets.ModelViewSet):
    queryset = Visitor.objects.all()
    serializer_class = VisitorSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['get'])
    def property_visitors(self, request):
        """
        Get all visitors assigned to a specific property
        """
        property_id = request.query_params.get('property_id')
        if not property_id:
            return Response(
                {'error': 'property_id parameter is required'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            property_obj = Property.objects.get(property_id=property_id)
            visitors = property_obj.visitors.all()
            serializer = self.get_serializer(visitors, many=True)
            return Response(serializer.data)
        except Property.DoesNotExist:
            return Response(
                {'error': 'Property not found'}, 
                status=status.HTTP_404_NOT_FOUND
            )

    @action(detail=True, methods=['get'])
    def booking_url(self, request, pk=None):
        """
        Generate a booking URL for a specific visitor and booking
        """
        visitor = self.get_object()
        booking_id = request.query_params.get('booking_id')
        
        if not booking_id:
            return Response(
                {'error': 'booking_id parameter is required'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from core.models import Booking
            booking = Booking.objects.get(booking_id=booking_id)
            booking_url = visitor.generate_booking_url(booking)
            
            if booking_url:
                return Response({'booking_url': booking_url})
            else:
                return Response(
                    {'error': 'Visitor does not have a booking URL configured'}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
        except Booking.DoesNotExist:
            return Response(
                {'error': 'Booking not found'}, 
                status=status.HTTP_404_NOT_FOUND
            )
