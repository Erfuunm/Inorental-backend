from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import models
from .models import Property, Review

class PropertyRatingDistributionView(APIView):
    """
    API endpoint to get rating distribution for a property
    """
    
    def get(self, request, property_slug):
        try:
            property = Property.objects.get(slug=property_slug)
        except Property.DoesNotExist:
            return Response(
                {'error': 'Property not found'},
                status=status.HTTP_404_NOT_FOUND
            )
            
        # Initialize rating distribution with zeros
        rating_dist = {str(i): 0 for i in range(1, 6)}
        
        # Get all reviews for this property and count ratings
        reviews = Review.objects.filter(property=property)
        for review in reviews:
            rating = str(review.rating)
            if rating in rating_dist:
                rating_dist[rating] += 1
                
        # Calculate total reviews
        total_reviews = reviews.count()
        
        # Calculate average rating
        avg_rating = reviews.aggregate(avg_rating=models.Avg('rating'))['avg_rating'] or 0
        
        response_data = {
            'property_id': property.id,
            'total_reviews': total_reviews,
            'average_rating': round(float(avg_rating), 1) if avg_rating else 0,
            'rating_distribution': rating_dist
        }
        
        return Response(response_data, status=status.HTTP_200_OK)
