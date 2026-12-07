from urllib.parse import urlparse

from django.conf import settings
from django.http import HttpResponsePermanentRedirect

# CSP: sayfa başka sitelere gömülemez (clickjacking), <base> ve eklenti (object/embed) saldırıları engellenir.
# Bilerek script-src YOK: sitedeki Google etiketi Google Ads dönüşüm/yeniden pazarlama betiklerini
# googleads.g.doubleclick.net ve ülkeye göre değişen google.<ülke> alan adlarından yüklüyor. Bunları güvenle
# listelemek mümkün değil; yanlış bir script-src reklam takibini sessizce bozar.
# Script kısıtlaması istenirse: önce satır içi betikleri nonce'a taşıyıp Google'ın CSP rehberini uygulayın.
CONTENT_SECURITY_POLICY = "base-uri 'self'; object-src 'none'; frame-ancestors 'none'"
# Kullanılmayan tarayıcı özelliklerini kapat. 360° turun ihtiyaç duyduğu jiroskop/ivmeölçer ve
# tam ekran izinlerine dokunulmuyor.
PERMISSIONS_POLICY = 'camera=(), microphone=(), geolocation=(), payment=(), usb=()'


class CanonicalHostMiddleware:
    """www.patinacappadocia.com -> patinacappadocia.com (301). Aynı içeriğin iki adreste olmasını önler."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.canonical_host = urlparse(settings.SITE_URL).hostname

    def __call__(self, request):
        host = request.META.get('HTTP_HOST', '').split(':')[0].lower()
        if host == f'www.{self.canonical_host}':
            return HttpResponsePermanentRedirect(settings.SITE_URL.rstrip('/') + request.get_full_path())
        return self.get_response(request)


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        csp = CONTENT_SECURITY_POLICY
        if request.is_secure():  # yerel http geliştirme sunucusunu bozmasın
            csp += '; upgrade-insecure-requests'
        response.headers.setdefault('Content-Security-Policy', csp)
        response.headers.setdefault('Permissions-Policy', PERMISSIONS_POLICY)
        return response
