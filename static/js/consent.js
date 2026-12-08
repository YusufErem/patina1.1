/*
 * Patina Cappadocia - çerez onayı (KVKK/GDPR, Google Consent Mode v2) ve tıklama ölçümü
 *
 * Varsayılan onay base.html'de, Google etiketinden önce "reddedildi" olarak ayarlanır ve
 * kayıtlı bir "kabul" varsa hemen güncellenir. Bu dosya bandı gösterir, seçimi kaydeder ve
 * önemli tıklamaları Google Analytics olayı olarak gönderir.
 *
 * Olaylar: booking_click, whatsapp_click, phone_click, email_click, review_click
 *          (link_location: tıklamanın yapıldığı alan), tour_start / tour_scene (virtual-tour.js)
 */
(function () {
    'use strict';

    var KEY = 'patina_consent';
    var VERSION = 1;  // metin/kapsam değişirse artırın: herkese bant yeniden gösterilir

    function read() {
        try {
            var saved = JSON.parse(localStorage.getItem(KEY) || 'null');
            return saved && saved.v === VERSION ? saved : null;
        } catch (e) { return null; }
    }

    function save(choice) {
        try { localStorage.setItem(KEY, JSON.stringify({ v: VERSION, choice: choice, at: new Date().toISOString() })); } catch (e) {}
    }

    function apply(choice) {
        var state = choice === 'granted' ? 'granted' : 'denied';
        if (typeof window.gtag === 'function') {
            window.gtag('consent', 'update', {
                ad_storage: state, ad_user_data: state, ad_personalization: state, analytics_storage: state
            });
        }
    }

    var banner = document.getElementById('cookie-banner');

    function show() {
        if (!banner) { return; }
        banner.hidden = false;
        document.body.classList.add('has-cookie-banner');
    }

    function hide() {
        if (!banner) { return; }
        banner.hidden = true;
        document.body.classList.remove('has-cookie-banner');
    }

    if (banner) {
        if (!read()) { show(); }
        banner.addEventListener('click', function (event) {
            var button = event.target.closest('[data-consent]');
            if (!button) { return; }
            var choice = button.getAttribute('data-consent') === 'granted' ? 'granted' : 'denied';
            save(choice);
            apply(choice);
            hide();
        });
    }

    // Footer'daki "Çerez Tercihleri": seçimi değiştirmek için bandı yeniden aç
    document.addEventListener('click', function (event) {
        if (event.target.closest('[data-cookie-settings]')) {
            event.preventDefault();
            show();
        }
    });

    // --- Tıklama ölçümü ---------------------------------------------------------

    window.patinaTrack = function (name, params) {
        if (typeof window.gtag === 'function') { window.gtag('event', name, params || {}); }
    };

    var LINK_EVENTS = [
        [/reseliva\.com/, 'booking_click'],
        [/wa\.me\//, 'whatsapp_click'],
        [/^tel:/, 'phone_click'],
        [/^mailto:/, 'email_click'],
        [/g\.page\/r\/[^/]+\/review/, 'review_click']
    ];
    // Tıklamanın yapıldığı alan (ilk eşleşen kazanır)
    var AREAS = [
        ['.hero', 'hero'], ['.vt-rail', 'tour_page'], ['.vt-about', 'tour_page'], ['.room_booking', 'rooms_page'],
        ['.rv-home', 'home_reviews'], ['.g-live', 'reviews_page'], ['.badges-container', 'floating_badge'],
        ['.mobile-menu', 'mobile_menu'], ['header', 'header'], ['footer', 'footer']
    ];

    function areaOf(element) {
        for (var i = 0; i < AREAS.length; i++) {
            if (element.closest(AREAS[i][0])) { return AREAS[i][1]; }
        }
        return 'content';
    }

    document.addEventListener('click', function (event) {
        var link = event.target.closest('a[href]');
        if (!link) { return; }
        var href = link.getAttribute('href');
        for (var i = 0; i < LINK_EVENTS.length; i++) {
            if (LINK_EVENTS[i][0].test(href)) {
                window.patinaTrack(LINK_EVENTS[i][1], {
                    link_location: areaOf(link),
                    link_text: (link.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 60)
                });
                return;
            }
        }
    }, true);
})();
