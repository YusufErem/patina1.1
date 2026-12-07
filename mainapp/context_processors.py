from .models import GoogleReview
from django.conf import settings

def google_reviews_context(request):
    """Google yorum rozeti ve harita kartı için ortak değerler.

    Puan/yorum sayısı artık veritabanındaki eski kopyadan gösterilmiyor (bir yıl geride kalmıştı).
    Canlı rakamları Google'ın harita kartı gösteriyor; rozet sadece "180+" gibi eskimeyen bir alt sınır yazar.
    """
    count = max(GoogleReview.objects.count(), settings.GOOGLE_REVIEWS_FLOOR)
    lang = (getattr(request, 'LANGUAGE_CODE', None) or 'tr')[:2]
    cid = settings.GOOGLE_PLACE_CID
    return {
        'google_reviews_count': count,
        'google_reviews_label': f'{count // 10 * 10}+' if count >= 10 else str(count),
        'google_rating': settings.GOOGLE_RATING,
        'google_review_url': settings.GOOGLE_REVIEW_URL,
        'google_maps_url': f'https://www.google.com/maps?cid={cid}',
        'google_maps_embed_url': f'https://maps.google.com/maps?cid={cid}&hl={lang}&output=embed',
    }


def virtual_tour_context(request):
    """360° tur adresini tüm şablonlara ekler"""
    return {'VIRTUAL_TOUR_URL': settings.VIRTUAL_TOUR_URL}


def seo_context(request):
    """Başlık, açıklama, canonical, hreflang ve Open Graph değerleri (mainapp/seo.py)."""
    from . import seo
    return {'seo': seo.build(request)}
