from .models import GoogleReview
from django.conf import settings
from django.db.models import Avg

def google_reviews_context(request):
    """Tüm template'lere Google yorum sayısını ve ortalama rating'i ekler"""
    total_count = GoogleReview.objects.count()
    avg_rating = GoogleReview.objects.aggregate(Avg('rating'))['rating__avg'] or 0
    avg_rating = round(avg_rating, 1)
    
    return {
        'total_reviews_count': total_count,
        'avg_rating': avg_rating,
    }


def virtual_tour_context(request):
    """360° tur adresini tüm şablonlara ekler"""
    return {'VIRTUAL_TOUR_URL': settings.VIRTUAL_TOUR_URL}
