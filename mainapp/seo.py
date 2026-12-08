"""Sayfa başlıkları, açıklamalar ve SEO bağlantıları (canonical, hreflang, Open Graph).

Her sayfanın başlığı ve açıklaması burada; şablonlarda dil koşulları yerine çeviri dosyaları kullanılıyor.
Başlık: ~60 karakteri geçmesin (Google keser). Açıklama: 120-160 karakter.
"""
from django.conf import settings
from django.templatetags.static import static
from django.urls import translate_url
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _

BRAND = 'Patina Cappadocia'

# url adı -> (sayfa adı, açıklama). Ana sayfada başlık "Patina Cappadocia | <slogan>" olur.
PAGES = {
    'index': (
        _("Uçhisar'da Butik Mağara Otel"),
        _("Uçhisar Kalesi'nin eteğinde butik mağara otel: jakuzili ve Türk hamamlı odalar, "
          "balon manzaralı teras ve 360° sanal tur."),
    ),
    'rooms': (
        _('Mağara Odalar ve Jakuzili Süitler'),
        _('Superior, jakuzili ve Türk hamamlı mağara odalarımızı keşfedin. Balon ve vadi manzaralı '
          '7 oda tipini fotoğraflar ve 360° turla inceleyin.'),
    ),
    'virtual_tour': (
        _('360° Sanal Tur'),
        _("Patina Cappadocia'yı gelmeden gezin: kuşbakışı görünüm, giriş, resepsiyon, teras ve "
          "7 oda tipi 360° sanal turda. Sürükleyin, keşfedin."),
    ),
    'about': (
        _('Hakkımızda'),
        _("Uçhisar'da tarihi taş dokuyu modern konforla buluşturan butik mağara otelimizi ve "
          "misafirperverliğimizi tanıyın."),
    ),
    'reviews': (
        _('Misafir Yorumları'),
        _('Misafirlerimizin Patina Cappadocia deneyimleri ve Google yorumları: odalar, hizmet ve '
          "Uçhisar'da konaklama hakkında gerçek görüşler."),
    ),
    'contact': (
        _('İletişim ve Konum'),
        _("Patina Cappadocia iletişim bilgileri: telefon, WhatsApp, e-posta ve Uçhisar'daki "
          'konumumuz. Rezervasyon ve sorularınız için bize ulaşın.'),
    ),
    'blog': (
        _('Kapadokya Otel ve Gezi Rehberi'),
        _('Kapadokya gezi rehberi: balon turu, vadi yürüyüşleri, peri bacaları ve Uçhisar, Göreme '
          'çevresinde konaklama önerileri ile yerel ipuçları.'),
    ),
    'privacy': (
        _('Gizlilik ve Çerez Politikası'),
        _('Patina Cappadocia web sitesinde hangi kişisel verilerin ve çerezlerin hangi amaçla kullanıldığı, '
          'KVKK kapsamındaki haklarınız ve çerez tercihleriniz.'),
    ),
}
NOT_FOUND_TITLE = _('Sayfa Bulunamadı')

OG_LOCALES = {'tr': 'tr_TR', 'en': 'en_US', 'de': 'de_DE', 'fr': 'fr_FR', 'es': 'es_ES', 'ru': 'ru_RU', 'ar': 'ar_AR'}
X_DEFAULT_LANGUAGE = 'en'


def absolute(path):
    return settings.SITE_URL.rstrip('/') + path


def language_alternates(path):
    """Bu sayfanın her dildeki karşılığı (tam adres)."""
    return [
        {'code': code, 'name': name, 'url': absolute(translate_url(path, code))}
        for code, name in settings.LANGUAGES
    ]


def build(request):
    match = getattr(request, 'resolver_match', None)
    url_name = match.url_name if match else None
    page = PAGES.get(url_name)
    lang = (get_language() or settings.LANGUAGE_CODE)[:2]

    if page is None:  # 404 vb.
        title, description, noindex = f'{NOT_FOUND_TITLE} | {BRAND}', PAGES['index'][1], True
    elif url_name == 'index':
        title, description, noindex = f'{BRAND} | {page[0]}', page[1], False
    else:
        title, description, noindex = f'{page[0]} | {BRAND}', page[1], False

    canonical = absolute(request.path)
    page_no = request.GET.get('page', '')
    if page_no.isdigit() and page_no != '1':  # sayfalı listelerde her sayfa kendi canonical'ı
        canonical += f'?page={page_no}'

    alternates = language_alternates(request.path) if page is not None else []
    x_default = next((a['url'] for a in alternates if a['code'] == X_DEFAULT_LANGUAGE), None)

    breadcrumbs = []
    if page is not None and url_name != 'index':
        home = translate_url(f'/{lang}/', lang)
        breadcrumbs = [{'name': BRAND, 'url': absolute(home)}, {'name': str(page[0]), 'url': absolute(request.path)}]

    return {
        'title': title,
        'description': description,
        'hotel_description': PAGES['index'][1],
        'canonical': canonical,
        'alternates': alternates,
        'x_default': x_default,
        'noindex': noindex,
        'og_locale': OG_LOCALES.get(lang, 'tr_TR'),
        'og_image': absolute(static('img/og-cover.jpg')),
        'site_url': settings.SITE_URL.rstrip('/'),
        'breadcrumbs': breadcrumbs,
    }
