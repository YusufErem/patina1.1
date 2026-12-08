"""Site testleri.

Çalıştırma:  DEBUG=True python manage.py test mainapp
Tarayıcı testleri (360° tur, menü, mobil görünüm) ayrı dosyada: mainapp/tests_e2e.py
"""
import filecmp
import html as htmllib
import json
import os
import re
import sqlite3
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.template.loader import get_template
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.translation import gettext

from . import tour
from .models import GoogleReview, HomePageImage, RoomCategory, RoomImage
from .templatetags.media_thumbs import thumb, thumb_relpath

BASE_DIR = Path(settings.BASE_DIR)
LANGS = [code for code, _name in settings.LANGUAGES]
PAGES = ['index', 'rooms', 'about', 'contact', 'blog', 'reviews', 'virtual_tour', 'privacy']
NODE_RE = re.compile(r'^node\d+$')
SHIPPED_DB = BASE_DIR / 'db.sqlite3'

# 360° tur ve yorum çalışmasıyla eklenen, her dilde çevrilmiş olması gereken metinler
NEW_STRINGS = [
    '360° Tur', '360° Sanal Tur', "Patina'yı Gelmeden Keşfedin", 'Turu Başlat', 'Tam Ekran',
    'Kuşbakışı', 'Giriş', 'Resepsiyon', 'Teras', 'Otopark', 'Genel Alanlar', '360° Gez',
    'Odalarımızı 360° Gezin', 'Keşfet', 'Uçhisar · Kapadokya', 'Mağara Otel',
    'Peri Bacaları Manzarası', 'Türk Hamamı', 'Google Yorumu', 'Google Yorumları',
    'Misafirlerimiz Ne Diyor?', 'Yorum Yaz', "Google'da Tüm Yorumlar", 'Tüm Yorumlar',
    '%(name)s Detayları', "Uçhisar'da Butik Mağara Otel", 'Mağara Odalar ve Jakuzili Süitler', 'İletişim ve Konum',
    'Kapadokya Otel ve Gezi Rehberi', 'Sayfa Bulunamadı', 'Dil seçin', 'İçeriğe geç', 'Otelimizi 360° Gezin',
    'Odaları İncele', 'Reddet', 'Kabul Et', 'Çerez Tercihleri', 'Gizlilik ve Çerez Politikası', 'Ayrıntılar',
]


def make_room(name_en, order, active=True, images=1):
    fields = {f'{kind}_{lang}': '' for kind in ('name', 'description') for lang in LANGS}
    fields.update(name_tr=name_en, name_en=name_en, description_tr='Açıklama', description_en='Description')
    room = RoomCategory.objects.create(display_order=order, is_active=active, **fields)
    for i in range(images):
        RoomImage.objects.create(room_category=room, image=f'rooms/test-{order}-{i}.jpg',
                                 title='t', alt_text='a', is_featured=(i == 0), display_order=i)
    return room


@override_settings(SECURE_SSL_REDIRECT=False, SESSION_COOKIE_SECURE=False, CSRF_COOKIE_SECURE=False)
class SiteTestCase(TestCase):
    """Turdaki 7 odanın 6'sı aktif + turda olmayan 1 oda + pasif 1 tur odası."""

    INACTIVE_ROOM = 'Valley and Balloon View'
    UNMAPPED_ROOM = 'Test Suite'

    @classmethod
    def setUpTestData(cls):
        for order, name in enumerate(tour.ROOM_TOUR_NODES, start=1):
            make_room(name, order, active=(name != cls.INACTIVE_ROOM))
        make_room(cls.UNMAPPED_ROOM, 99)
        now = timezone.now()
        GoogleReview.objects.create(google_id='a', author_name='Ayşe', rating=5, text='Harika bir otel', published_at=now)
        GoogleReview.objects.create(google_id='b', author_name='John', rating=4, text='Great stay', published_at=now)
        GoogleReview.objects.create(google_id='c', author_name='Boş', rating=5, text='', published_at=now)
        HomePageImage.objects.create(section='slider', title='Hero', image='homepage/hero-test.jpg')

    def get(self, name, lang='tr', **kwargs):
        with translation.override(lang):
            url = reverse(name)
        response = self.client.get(url, **kwargs)
        self.assertEqual(response.status_code, 200, url)
        return response.content.decode()

    @property
    def active_mapped(self):
        return [n for n in tour.ROOM_TOUR_NODES if n != self.INACTIVE_ROOM]


class PageTests(SiteTestCase):
    def test_every_page_in_every_language(self):
        for lang in LANGS:
            for page in PAGES:
                with self.subTest(lang=lang, page=page):
                    html = self.get(page, lang)
                    self.assertIn(f'lang="{lang}"', html)

    def test_home_has_single_h1_and_preloads_hero(self):
        html = self.get('index')
        self.assertEqual(html.count('<h1'), 1)
        self.assertIn('rel="preload" as="image"', html)

    def test_sitemap_lists_tour_page_for_every_language(self):
        xml = self.client.get('/sitemap.xml').content.decode()
        for lang in LANGS:
            self.assertIn(f'/{lang}/virtual-tour/</loc>', xml)

    def test_robots(self):
        self.assertEqual(self.client.get('/robots.txt').status_code, 200)

    def test_room_detail_heading_translated(self):
        self.assertIn('Superior Room Details', self.get('rooms', 'en'))
        self.assertIn('Superior Room Detayları', self.get('rooms', 'tr'))


class VirtualTourTests(SiteTestCase):
    def test_home_tour_section(self):
        html = self.get('index')
        self.assertIn('id="virtual-tour"', html)
        self.assertIn(f'data-tour-url="{settings.VIRTUAL_TOUR_URL}"', html)
        nodes = re.findall(r'class="vt-scene" data-tour-node="(node\d+)"', html)
        self.assertEqual(nodes, [s['node'] for s in tour.TOUR_SCENES])
        self.assertIn('js/virtual-tour.js', html)

    def test_room_cards_link_to_their_own_scene(self):
        html = self.get('index')
        self.assertEqual(html.count('class="room-360"'), len(self.active_mapped))
        self.assertIn('href="/tr/virtual-tour/#node15"', html)  # Superior

    def test_rooms_page_buttons_and_banner(self):
        html = self.get('rooms', 'de')
        self.assertEqual(html.count('vt-btn--outline'), len(self.active_mapped))
        self.assertIn('href="/de/virtual-tour/#node15"', html)
        self.assertIn('class="vt-banner"', html)

    def test_tour_page_lists_only_active_mapped_rooms(self):
        html = self.get('virtual_tour')
        chips = re.findall(r'class="vt-chip" data-tour-node="(node\d+)"', html)
        general = [s['node'] for s in tour.TOUR_SCENES if s['key'] != 'rooms']
        rooms = [tour.ROOM_TOUR_NODES[n] for n in self.active_mapped]
        self.assertEqual(chips, general + rooms)
        self.assertNotIn(self.UNMAPPED_ROOM, html)
        for marker in ('page-virtual-tour', 'data-autoload="1"', 'reseliva.com', 'wa.me/'):
            self.assertIn(marker, html)

    @override_settings(VIRTUAL_TOUR_URL='https://example.com/tour/')
    def test_tour_url_comes_from_settings(self):
        for page in ('index', 'virtual_tour'):
            self.assertIn('data-tour-url="https://example.com/tour/"', self.get(page))

    def test_menu_link_in_every_language(self):
        for lang in LANGS:
            with self.subTest(lang=lang), translation.override(lang):
                html = self.get('index', lang)
                self.assertIn(f'href="/{lang}/virtual-tour/" class="nav-360">{gettext("360° Tur")}<', html)


class ReviewTests(SiteTestCase):
    def test_badge_shows_floor_not_stale_rating(self):
        html = self.get('index')
        self.assertIn('class="rating-score">180+<', html)
        self.assertNotIn('rating-score">5', html)

    @override_settings(GOOGLE_REVIEWS_FLOOR=0)
    def test_badge_label_for_small_counts(self):
        self.assertIn('class="rating-score">3<', self.get('index'))

    def test_review_links_go_to_google(self):
        html = self.get('index')
        self.assertGreaterEqual(html.count(f'href="{settings.GOOGLE_REVIEW_URL}"'), 2)  # rozet + bölüm

    def test_home_reviews_skip_empty_text(self):
        self.assertEqual(self.get('index').count('class="rv-card"'), 2)

    def test_live_google_card_follows_language(self):
        self.assertIn('output=embed', self.get('reviews', 'en'))
        self.assertIn('hl=en&amp;output=embed', self.get('reviews', 'en'))
        self.assertIn('hl=de&amp;output=embed', self.get('index', 'de'))  # footer haritası


class SeoTests(SiteTestCase):
    SITE = 'https://patinacappadocia.com'

    def parts(self, page, lang):
        html = self.get(page, lang)
        return html, html[:html.index('</head>')]

    def test_head_on_every_page_and_language(self):
        for lang in LANGS:
            for page in PAGES:
                with self.subTest(lang=lang, page=page):
                    html, head = self.parts(page, lang)
                    self.assertNotIn('<input', head, '<input> <head>i erken kapatır, SEO etiketleri gövdeye düşer')
                    self.assertEqual(head.count('<title>'), 1)
                    self.assertEqual(head.count('name="description"'), 1)
                    self.assertNotIn('name="keywords"', head)
                    title = htmllib.unescape(re.search(r'<title>(.*?)</title>', head).group(1))
                    desc = htmllib.unescape(re.search(r'name="description" content="([^"]*)"', head).group(1))
                    self.assertLessEqual(len(title), 70, title)
                    self.assertTrue(80 <= len(desc) <= 170, f'{len(desc)}: {desc}')
                    canonical = re.search(r'rel="canonical" href="([^"]+)"', head).group(1)
                    self.assertTrue(canonical.startswith(f'{self.SITE}/{lang}/'), canonical)
                    self.assertIn(f'property="og:url" content="{canonical}"', head)
                    self.assertIn(f'property="og:image" content="{self.SITE}/static/img/og-cover.jpg"', head)
                    codes = dict(re.findall(r'hreflang="([^"]+)" href="([^"]+)"', head))
                    self.assertEqual(set(codes), set(LANGS) | {'x-default'})
                    self.assertTrue(all(url.startswith(self.SITE + '/') for url in codes.values()))
                    self.assertEqual(codes[lang], canonical)
                    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
                        json.loads(block)

    def test_titles_and_descriptions_unique(self):
        for lang in LANGS:
            heads = [self.parts(page, lang)[1] for page in PAGES]
            titles = {re.search(r'<title>(.*?)</title>', h).group(1) for h in heads}
            descs = {re.search(r'name="description" content="([^"]*)"', h).group(1) for h in heads}
            self.assertEqual((len(titles), len(descs)), (len(PAGES), len(PAGES)), lang)

    def test_breadcrumbs_only_on_inner_pages(self):
        self.assertNotIn('BreadcrumbList', self.get('index'))
        self.assertIn('BreadcrumbList', self.get('rooms'))

    def test_footer_links_every_language_version(self):
        html = self.get('rooms', 'fr')
        for lang in LANGS:
            self.assertIn(f'href="{self.SITE}/{lang}/rooms/" hreflang="{lang}"', html)

    def test_sitemap_has_every_page_with_alternates(self):
        xml = self.client.get('/sitemap.xml').content.decode()
        self.assertEqual(xml.count('<loc>'), len(PAGES) * len(LANGS))
        self.assertEqual(xml.count('<xhtml:link'), len(PAGES) * len(LANGS) * (len(LANGS) + 1))
        self.assertNotIn('<lastmod>', xml)

    def test_robots(self):
        txt = self.client.get('/robots.txt').content.decode()
        self.assertIn('Disallow: /i18n/', txt)
        self.assertIn(f'Sitemap: {self.SITE}/sitemap.xml', txt)
        self.assertNotIn('Crawl-delay', txt)
        self.assertNotIn('Disallow: /*?*', txt)

    def test_llms_txt(self):
        response = self.client.get('/llms.txt')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response['Content-Type'].startswith('text/plain'))
        body = response.content.decode()
        self.assertIn("- Lover's Cave with Jacuzzi", body)  # HTML kaçışı olmamalı
        self.assertIn('Uçhisar', body)

    def test_www_redirects_permanently(self):
        response = self.client.get('/tr/rooms/?a=1', HTTP_HOST='www.patinacappadocia.com')
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response['Location'], f'{self.SITE}/tr/rooms/?a=1')

    def test_security_headers(self):
        response = self.client.get('/tr/')
        csp = response['Content-Security-Policy']
        for part in ("frame-ancestors 'none'", "object-src 'none'", "base-uri 'self'"):
            self.assertIn(part, csp)
        # script-src eklenirse Google Ads betikleri engellenmemeli (reklam takibi bozulur)
        if 'script-src' in csp:
            self.assertIn('googleads.g.doubleclick.net', csp)
        self.assertNotIn('upgrade-insecure-requests', csp)  # http'de eklenmez
        self.assertIn('upgrade-insecure-requests', self.client.get('/tr/', secure=True)['Content-Security-Policy'])
        self.assertIn('camera=()', response['Permissions-Policy'])

    def test_404_is_noindex(self):
        response = self.client.get('/tr/olmayan-bir-sayfa/')
        self.assertEqual(response.status_code, 404)
        self.assertIn('content="noindex, follow"', response.content.decode())

    def test_no_third_party_cdn_assets(self):
        """jQuery, Bootstrap, Swiper, Owl ve Font Awesome kendi sunucumuzdan gelmeli (CDN takılmaları sayfayı bekletiyordu)."""
        html = re.sub(r'<!--.*?-->', '', self.get('index'), flags=re.S)
        for host in ('cdn.jsdelivr.net', 'cdnjs.cloudflare.com', 'code.jquery.com', 'fonts.googleapis.com'):
            self.assertNotIn(host, html)
        for asset in ('vendor/jquery/jquery-3.6.0.min.js', 'vendor/bootstrap/bootstrap.min.css',
                      'vendor/bootstrap/bootstrap.bundle.min.js', 'vendor/swiper/swiper-bundle.min.js',
                      'vendor/owl.carousel/owl.carousel.min.js', 'vendor/fontawesome/css/all.min.css',
                      'vendor/fontawesome/webfonts/fa-solid-900.woff2', 'vendor/fontawesome/webfonts/fa-brands-400.woff2'):
            self.assertIn(asset.split('/webfonts/')[0] if 'webfonts' in asset else asset, html if 'webfonts' not in asset else asset)
            self.assertTrue(finders.find(asset), asset)


class ConsentTests(SiteTestCase):
    def test_consent_defaults_to_denied_before_google_tag(self):
        html = self.get('index')
        default = html.index("gtag('consent', 'default'")
        self.assertLess(default, html.index("gtag('config'"))
        self.assertLess(default, html.index('googletagmanager.com/gtag/js'))
        block = html[default:html.index("gtag('config'")]
        for key in ('ad_storage', 'ad_user_data', 'ad_personalization', 'analytics_storage'):
            self.assertIn(f"{key}: 'denied'", block)

    def test_banner_and_footer_links(self):
        for lang in LANGS:
            with self.subTest(lang=lang):
                html = self.get('rooms', lang)
                self.assertIn('id="cookie-banner"', html)
                self.assertIn('data-consent="denied"', html)
                self.assertIn('data-consent="granted"', html)
                self.assertIn(f'href="/{lang}/privacy/"', html)
                self.assertIn('data-cookie-settings', html)
                self.assertIn('js/consent.js', html)

    def test_privacy_page_content(self):
        self.assertIn('KVKK', self.get('privacy', 'tr'))
        self.assertIn('Kişisel Verilerin Korunması Kanunu', self.get('privacy', 'tr'))
        en = self.get('privacy', 'de')  # Türkçe dışındaki dillerde İngilizce metin, doğru dil etiketiyle
        self.assertIn('class="legal-page" lang="en"', en)
        self.assertIn('GDPR', en)


class TranslationTests(TestCase):
    def test_new_strings_translated_in_every_language(self):
        for lang in LANGS:
            if lang == 'tr':
                continue
            with translation.override(lang):
                for msgid in NEW_STRINGS:
                    with self.subTest(lang=lang, msgid=msgid):
                        self.assertNotEqual(gettext(msgid), msgid)

    def test_no_untranslated_or_draft_entries(self):
        """Türkçe dışındaki dillerde boş ya da taslak (fuzzy) çeviri kalmasın; kalırsa sitede Türkçe/İngilizce görünür."""
        for lang in LANGS:
            if lang == 'tr':
                continue
            po = (BASE_DIR / 'locale' / lang / 'LC_MESSAGES' / 'django.po').read_text(encoding='utf-8')
            bad = []
            for block in po.split('\n\n')[1:]:  # ilk blok dosya başlığı
                lines = block.strip().splitlines()
                if not any(line.startswith('msgid ') for line in lines) or any(l.startswith('#~') for l in lines):
                    continue
                fuzzy = any(line.startswith('#,') and 'fuzzy' in line for line in lines)
                msgstr = ''.join(re.findall(r'"(.*)"', '\n'.join(lines[[i for i, l in enumerate(lines) if l.startswith('msgstr')][0]:])))
                if fuzzy or not msgstr:
                    bad.append(re.search(r'msgid "(.*)"', block).group(1)[:50])
            with self.subTest(lang=lang):
                self.assertEqual(bad, [])

    def test_compiled_mo_matches_po(self):
        """.po düzenlenip msgfmt/compilemessages unutulursa yakalar."""
        for lang in LANGS:
            po = BASE_DIR / 'locale' / lang / 'LC_MESSAGES' / 'django.po'
            if not po.exists():
                continue
            with translation.override(lang):
                for msgid, msgstr in parse_po(po):
                    with self.subTest(lang=lang, msgid=msgid[:40]):
                        self.assertEqual(gettext(msgid), msgstr)


def parse_po(path):
    """Basit .po okuyucu: bulanık (fuzzy), bağlamlı ve çoğul girdileri atlar."""
    def unescape(text):
        return text.replace('\\"', '"').replace('\\n', '\n').replace('\\t', '\t').replace('\\\\', '\\')

    entries, cur, key, fuzzy = [], {}, None, False

    def flush():
        if cur.get('msgid') and cur.get('msgstr') and not fuzzy and 'msgctxt' not in cur and 'msgid_plural' not in cur:
            entries.append((cur['msgid'], cur['msgstr']))

    for line in path.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            # msgfmt gibi: boş satırdan önce girdi yoksa "#, fuzzy" bir sonraki girdiye bağlanır
            if cur:
                flush(); cur, key, fuzzy = {}, None, False
            continue
        if line.startswith('#,') and 'fuzzy' in line:
            fuzzy = True
            continue
        if line.startswith('#'):
            continue
        m = re.match(r'^(msgctxt|msgid_plural|msgid|msgstr(?:\[\d+\])?)\s+"(.*)"$', line)
        if m:
            if m.group(1) == 'msgid' and 'msgid' in cur:
                flush(); cur, fuzzy = {}, False
            key = m.group(1)
            cur[key] = unescape(m.group(2))
        elif key and re.match(r'^"(.*)"$', line):
            cur[key] += unescape(line[1:-1])
    flush()
    return entries


class TourConfigTests(TestCase):
    def test_scenes_valid_and_thumbnails_exist(self):
        nodes = [s['node'] for s in tour.scenes()]
        self.assertEqual(len(nodes), len(set(nodes)))
        for scene in tour.scenes():
            self.assertRegex(scene['node'], NODE_RE)
            self.assertTrue(finders.find(scene['thumb']), scene['thumb'])

    def test_room_nodes_unique_and_valid(self):
        nodes = list(tour.ROOM_TOUR_NODES.values())
        self.assertEqual(len(nodes), len(set(nodes)))
        for node in nodes:
            self.assertRegex(node, NODE_RE)

    def test_display_name_language_and_fallback(self):
        room = make_room('Superior Room', 1)
        room.name_de = 'Superior Zimmer'
        room.save()
        [de] = tour.attach_tour_info([room], 'de')
        self.assertEqual((de.display_name, de.tour_node), ('Superior Zimmer', 'node15'))
        [ar] = tour.attach_tour_info([room], 'ar')  # name_ar boş -> İngilizce
        self.assertEqual(ar.display_name, 'Superior Room')


class ShippedDataTests(TestCase):
    """Repodaki gerçek veritabanı ve medya dosyaları (canlı site bunlarla çalışıyor)."""

    def setUp(self):
        if not SHIPPED_DB.exists():
            self.skipTest('db.sqlite3 yok')
        self.db = sqlite3.connect(f'file:{SHIPPED_DB}?mode=ro', uri=True)

    def tearDown(self):
        if hasattr(self, 'db'):
            self.db.close()

    def rows(self, sql):
        return [r[0] for r in self.db.execute(sql)]

    def test_every_active_room_is_in_the_tour_and_vice_versa(self):
        names = set(self.rows('SELECT name_en FROM mainapp_roomcategory WHERE is_active = 1'))
        self.assertEqual(names, set(tour.ROOM_TOUR_NODES), 'Oda adı değişti mi? mainapp/tour.py güncellenmeli')

    def test_every_site_image_has_thumbnails(self):
        """Yeni görsel eklenip `manage.py make_thumbnails` unutulursa yakalar."""
        wanted = [(p, w) for p in self.rows('SELECT image FROM mainapp_roomimage') for w in (320, 640)]
        wanted += [(p, 1600) for p in self.rows('SELECT image FROM mainapp_homepageimage WHERE is_active = 1')]
        wanted += [(p, 640) for p in self.rows('SELECT image FROM mainapp_aboutsection WHERE is_active = 1')]
        wanted += [(f'gallery/patina-{n}.jpg', 640) for n in range(2, 9)] + [('gallery/patina-1.jpg', 1200)]
        missing = [f'{p}@{w}' for p, w in wanted
                   if not os.path.exists(os.path.join(settings.MEDIA_ROOT, thumb_relpath(p, w)))]
        self.assertEqual(missing, [])


class ThumbnailFilterTests(TestCase):
    def test_existing_thumbnail(self):
        self.assertEqual(thumb('/media/gallery/patina-2.jpg', 640), '/media/thumbs/640/gallery/patina-2.webp')

    def test_falls_back_to_original(self):
        self.assertEqual(thumb('rooms/olmayan.jpg', 640), '/media/rooms/olmayan.jpg')
        self.assertEqual(thumb('', 640), '')


class StaticAndTemplateTests(TestCase):
    def test_collected_static_matches_source(self):
        """static/ değişip `collectstatic` unutulursa yakalar (staticfiles/ repoda ve canlıda sunuluyor)."""
        src_root, dst_root = Path(settings.STATICFILES_DIRS[0]), Path(settings.STATIC_ROOT)
        stale = []
        for path in src_root.rglob('*'):
            rel = path.relative_to(src_root)
            if path.is_file() and not any(part.startswith('.') for part in rel.parts):
                dst = dst_root / rel
                if not dst.exists() or not filecmp.cmp(path, dst, shallow=False):
                    stale.append(str(rel))
        self.assertEqual(stale, [])

    def test_all_templates_compile(self):
        root = BASE_DIR / 'mainapp' / 'templates'
        for path in root.rglob('*.html'):
            with self.subTest(template=path.name):
                get_template(str(path.relative_to(root)))

    def test_fonts_are_self_hosted(self):
        """Google Fonts sunucusuna bağlanılmamalı (takılma + KVKK/GDPR); yerel font dosyaları mevcut olmalı."""
        html = self.client.get('/tr/').content.decode()
        self.assertNotIn('fonts.googleapis.com', html)
        self.assertNotIn('fonts.gstatic.com', html)
        self.assertIn('css/fonts.css', html)
        css_path = finders.find('css/fonts.css')
        css = Path(css_path).read_text(encoding='utf-8')
        self.assertNotIn('fonts.gstatic.com', css)
        fonts = re.findall(r'url\(\.\./(fonts/google/[\w.-]+\.woff2)\)', css)
        self.assertGreaterEqual(len(fonts), 8)
        for font in fonts:
            self.assertTrue(finders.find(font), font)

    def test_static_references_exist(self):
        """Şablonlardaki {% static %} yolları gerçekten var mı (yorum satırları hariç)."""
        missing = set()
        for path in (BASE_DIR / 'mainapp' / 'templates').rglob('*'):
            if path.suffix not in ('.html', '.xml', '.txt'):
                continue
            text = re.sub(r'<!--.*?-->|/\*.*?\*/', '', path.read_text(encoding='utf-8'), flags=re.S)
            for ref in re.findall(r"""\{%\s*static\s+['"]([^'"]+)['"]\s*%\}""", text):
                if not finders.find(ref):
                    missing.add(f'{path.name}: {ref}')
        self.assertEqual(sorted(missing), [])
