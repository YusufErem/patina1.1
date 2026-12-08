"""Tarayıcı testleri (Playwright + sistemdeki Chrome).

Kurulum (bir kez):  pip install -r requirements-dev.txt
Çalıştırma:         DEBUG=True python manage.py test mainapp
Playwright kurulu değilse bu testler atlanır, diğer testler yine çalışır.

Gerçek 360° tur başka bir sunucuda olduğu için testlerde sahte bir tur sayfası kullanılıyor:
sayfa, adresindeki #nodeX değişimlerini window.__h listesine yazıyor. Böylece kendi JS kodumuzun
(static/js/virtual-tour.js) turu doğru sahneyle açıp açmadığını ağa bağımlı olmadan ölçüyoruz.
"""
import os
import unittest

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from django.utils import timezone

from . import tour
from .models import GoogleReview, HomePageImage
from .tests import make_room

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None

FAKE_TOUR = 'data:text/html,<body><script>window.__h=[location.hash];onhashchange=function(){__h.push(location.hash)}</script>'
# Testi yavaşlatan/dalgalandıran üçüncü taraf istekleri (analitik, harita, fontlar)
BLOCKED_HOSTS = ('googletagmanager.com', 'google-analytics.com', 'maps.google.com', 'www.google.com',
                 'fonts.googleapis.com', 'fonts.gstatic.com', 'googleusercontent.com')


@unittest.skipUnless(sync_playwright, 'playwright kurulu değil (pip install -r requirements-dev.txt)')
@override_settings(VIRTUAL_TOUR_URL=FAKE_TOUR, SECURE_SSL_REDIRECT=False,
                   SESSION_COOKIE_SECURE=False, CSRF_COOKIE_SECURE=False)
class BrowserTests(StaticLiveServerTestCase):

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('DJANGO_ALLOW_ASYNC_UNSAFE', 'true')
        super().setUpClass()
        cls.pw = sync_playwright().start()
        try:
            cls.browser = cls.pw.chromium.launch(channel='chrome')
        except Exception:
            try:
                cls.browser = cls.pw.chromium.launch()
            except Exception as exc:
                cls.pw.stop()
                super().tearDownClass()
                raise unittest.SkipTest(f'Tarayıcı başlatılamadı: {exc}')

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        super().tearDownClass()

    def setUp(self):
        for order, name in enumerate(tour.ROOM_TOUR_NODES, start=1):
            make_room(name, order, images=3)
        GoogleReview.objects.create(google_id='a', author_name='Ayşe', rating=5, text='Harika', published_at=timezone.now())
        HomePageImage.objects.create(section='slider', title='Hero', image='homepage/hero-test.jpg')
        self.errors = []
        self.page = self.browser.new_page(viewport={'width': 1280, 'height': 800})
        # Sayfalar jQuery vb. CDN dosyalarını internetten yüklüyor; yavaş bir bağlantı testi düşürmesin
        self.page.set_default_navigation_timeout(60000)
        self.page.on('pageerror', lambda exc: self.errors.append(str(exc)))
        self.page.on('console', self._console)
        self.page.route('**/*', self._route)

    def tearDown(self):
        self.page.close()

    def _console(self, msg):
        # CSP'nin engellediği ya da SRI hash'i tutmayan dosyalar konsola hata olarak düşer
        text = msg.text
        if msg.type == 'error' and any(k in text for k in ('Content Security Policy', 'Refused to', 'integrity')):
            self.errors.append(text[:200])

    @staticmethod
    def _route(route):
        if any(host in route.request.url for host in BLOCKED_HOSTS):
            return route.abort()
        return route.continue_()

    def open(self, path):
        self.page.goto(self.live_server_url + path, wait_until='load')

    def tour_frame(self):
        self.page.wait_for_selector('iframe.vt-frame', state='attached')
        for _ in range(50):
            frame = next((f for f in self.page.frames if f.url.startswith('data:')), None)
            if frame:
                self.wait_in_frame(frame, 'window.__h !== undefined')
                return frame
            self.page.wait_for_timeout(100)
        self.fail('Tur iframe\'i yüklenmedi')

    def wait_in_frame(self, frame, expression, timeout_ms=5000):
        """frame.wait_for_function yerine: o yöntem eval kullanıyor ve sitenin CSP'si (doğru olarak) eval'i engelliyor."""
        for _ in range(timeout_ms // 100):
            if frame.evaluate(expression):
                return
            self.page.wait_for_timeout(100)
        self.fail(f'Beklenen durum oluşmadı: {expression}')

    def active_nodes(self):
        return self.page.eval_on_selector_all('[data-tour-node].is-active', 'els => els.map(e => e.dataset.tourNode)')

    # --- 360° tur ---------------------------------------------------------------

    def test_home_tour_starts_and_switches_scene_without_reload(self):
        self.open('/tr/')
        self.assertEqual(self.page.locator('iframe.vt-frame').count(), 0, 'Tur tıklanmadan yüklenmemeli')
        self.page.click('.vt-poster')
        frame = self.tour_frame()
        self.page.click('.vt-scene[data-tour-node="node8"]')
        self.wait_in_frame(frame, 'window.__h.includes("#node8")')
        self.assertEqual(frame.evaluate('window.__h')[0], '#node1', 'Sahne değişirken tur yeniden yüklenmemeli')
        self.assertEqual(self.active_nodes(), ['node8'])
        self.assertTrue(self.page.get_attribute('[data-tour-full]', 'href').endswith('/tr/virtual-tour/#node8'))
        self.assertEqual(self.errors, [])

    def test_tour_page_deep_link_and_shareable_hash(self):
        self.open('/en/virtual-tour/#node20')
        frame = self.tour_frame()
        self.assertEqual(frame.evaluate('window.__h')[0], '#node20')
        self.assertEqual(self.active_nodes(), ['node20'])
        self.page.click('.vt-chip[data-tour-node="node1"]')
        self.wait_in_frame(frame, 'window.__h.includes("#node1")')
        self.assertTrue(self.page.url.endswith('#node1'))
        self.assertEqual(self.errors, [])

    def test_room_card_badge_opens_that_room(self):
        self.open('/tr/')
        self.page.click('.room-360[href$="#node20"]')
        self.page.wait_for_url('**/tr/virtual-tour/#node20')
        self.assertEqual(self.tour_frame().evaluate('window.__h')[0], '#node20')

    # --- Çerez onayı ve tıklama ölçümü ----------------------------------------

    def data_layer(self):
        return self.page.evaluate(
            'window.dataLayer.filter(x => x && x.length !== undefined).map(x => Array.prototype.slice.call(x).map(String))')

    def consent_updates(self):
        return [e for e in self.data_layer() if e[:2] == ['consent', 'update']]

    def test_cookie_consent_reject_accept_and_remember(self):
        self.open('/tr/')
        self.assertTrue(self.page.is_visible('#cookie-banner'))
        self.page.click('[data-consent="denied"]')
        self.assertFalse(self.page.is_visible('#cookie-banner'))
        self.assertEqual(self.consent_updates()[-1:], [['consent', 'update', '[object Object]']])
        self.assertEqual(self.page.evaluate("JSON.parse(localStorage.patina_consent).choice"), 'denied')
        self.assertEqual(self.page.evaluate("dataLayer.filter(x => x[0]==='consent' && x[1]==='update').pop()[2].analytics_storage"), 'denied')
        self.open('/tr/rooms/')
        self.assertFalse(self.page.is_visible('#cookie-banner'), 'Karar hatırlanmalı')
        self.assertEqual(self.consent_updates(), [], 'Ret sonrası onay güncellemesi gönderilmemeli')
        self.page.click('footer [data-cookie-settings]')
        self.assertTrue(self.page.is_visible('#cookie-banner'))
        self.page.click('[data-consent="granted"]')
        self.open('/tr/')
        granted = self.page.evaluate("dataLayer.filter(x => x[0]==='consent' && x[1]==='update').map(x => x[2].analytics_storage)")
        self.assertEqual(granted, ['granted'], 'Kabul sonrası her sayfada onay, config öncesi güncellenmeli')
        self.assertFalse(self.page.is_visible('#cookie-banner'))
        self.assertEqual(self.errors, [])

    def test_key_clicks_are_tracked(self):
        self.open('/tr/')
        self.page.evaluate("document.addEventListener('click', e => e.preventDefault())")  # yeni sekme açılmasın
        self.page.click('.hero .vt-btn--gold')           # Rezervasyon (hero)
        self.page.click('.badges-container .whatsapp-badge')
        self.page.click('.vt-poster')                      # 360° tur
        self.page.click('.vt-scene[data-tour-node="node4"]')
        events = {e[1]: e[2] for e in self.data_layer() if e[0] == 'event'}
        for name in ('booking_click', 'whatsapp_click', 'tour_start', 'tour_scene'):
            self.assertIn(name, events)
        loc = self.page.evaluate("dataLayer.find(x => x[0]==='event' && x[1]==='booking_click')[2].link_location")
        self.assertEqual(loc, 'hero')
        scene = self.page.evaluate("dataLayer.find(x => x[0]==='event' && x[1]==='tour_scene')[2].scene")
        self.assertEqual(scene, 'node4')

    # --- Sayfalar, menü, mobil -------------------------------------------------

    def test_no_js_errors_on_any_page(self):
        for path in ('/tr/', '/tr/rooms/', '/tr/reviews/', '/tr/about/', '/tr/contact/', '/tr/blog/', '/tr/virtual-tour/', '/tr/privacy/'):
            with self.subTest(path=path):
                self.errors.clear()
                self.open(path)
                self.page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
                self.page.wait_for_timeout(300)
                self.assertEqual(self.errors, [])

    def test_mobile_layout_and_menu(self):
        self.page.set_viewport_size({'width': 390, 'height': 844})
        for path in ('/tr/', '/tr/rooms/', '/tr/reviews/', '/tr/virtual-tour/'):
            with self.subTest(path=path):
                self.open(path)
                overflow = self.page.evaluate('document.documentElement.scrollWidth - window.innerWidth')
                self.assertLessEqual(overflow, 1, 'Yatay kaydırma olmamalı')
        self.open('/tr/')
        self.page.click('.mobile-menu-btn')
        self.page.click('.mobile-menu a.nav-360')
        self.page.wait_for_url('**/tr/virtual-tour/**')
        self.assertEqual(self.errors, [])

    def test_header_fits_every_width(self):
        cases = {1024: 'burger', 1200: 'nav', 1440: 'nav'}
        for width, mode in cases.items():
            with self.subTest(width=width):
                self.page.set_viewport_size({'width': width, 'height': 800})
                self.open('/de/')  # en uzun menü metinleri Almancada
                nav_visible = self.page.is_visible('.main-nav')
                self.assertEqual(nav_visible, mode == 'nav')
                self.assertEqual(self.page.is_visible('.mobile-menu-btn'), mode == 'burger')
                book = self.page.locator('.header-right .book-btn').bounding_box()
                self.assertLessEqual(book['x'] + book['width'], width, 'Rezervasyon butonu ekrana sığmalı')
                if nav_visible:
                    wrapped = self.page.eval_on_selector_all('.main-nav a', 'els => els.filter(e => e.getBoundingClientRect().height > 30).length')
                    self.assertEqual(wrapped, 0, 'Menü öğeleri iki satıra bölünmemeli')

    def test_rooms_gallery_click_shows_full_size_image(self):
        self.open('/tr/rooms/')
        thumb = self.page.locator('.image_gallery img').nth(1)
        thumb.click()
        main_src = self.page.locator('.room_image .main_image').first.get_attribute('src')
        self.assertEqual(main_src, thumb.get_attribute('data-full'))
        self.assertNotIn('/thumbs/', main_src)
