/*
 * Patina Cappadocia - 360° sanal tur gömme yardımcısı
 *
 * [data-virtual-tour] kapsayıcısı:
 *   data-tour-url      Pano2VR turunun adresi (sonu / ile biter)
 *   data-start-node    İlk açılacak sahne (ör. node1)
 *   data-autoload="1"  Sayfa açılınca turu hemen yükle (tur sayfası)
 *   data-sync-hash="1" Seçilen sahneyi adres çubuğuna yaz (#node15 paylaşılabilir olsun)
 * İçindeki öğeler:
 *   [data-tour-stage]  iframe'in ekleneceği alan
 *   [data-tour-start]  Turu başlatan buton (poster)
 *   [data-tour-node]   Sahne seçici butonlar
 *   [data-tour-full]   Tam ekran sayfa linki (data-base = sayfa adresi)
 *
 * Tur, adresteki #nodeX değişince ilgili sahneye geçiyor; bu yüzden sahne değiştirmek
 * için iframe'i yeniden yüklemek yerine sadece adresin # kısmını değiştiriyoruz.
 */
(function () {
    'use strict';

    var NODE_RE = /^node\d+$/;

    function initTour(root) {
        var base = root.getAttribute('data-tour-url');
        var stage = root.querySelector('[data-tour-stage]');
        if (!base || !stage) { return; }

        var startButtons = root.querySelectorAll('[data-tour-start]');
        var sceneButtons = root.querySelectorAll('[data-tour-node]');
        var fullLinks = root.querySelectorAll('[data-tour-full]');
        var syncHash = root.getAttribute('data-sync-hash') === '1';
        var current = root.getAttribute('data-start-node') || 'node1';
        var iframe = null;

        function setActive(node) {
            for (var i = 0; i < sceneButtons.length; i++) {
                var on = sceneButtons[i].getAttribute('data-tour-node') === node;
                sceneButtons[i].classList.toggle('is-active', on);
                sceneButtons[i].setAttribute('aria-pressed', on ? 'true' : 'false');
            }
            for (var j = 0; j < fullLinks.length; j++) {
                fullLinks[j].href = fullLinks[j].getAttribute('data-base') + '#' + node;
            }
        }

        function revealActive() {
            var active = root.querySelector('[data-tour-node].is-active');
            var rail = active && active.closest('[data-tour-rail]');
            if (!rail) { return; }
            var left = active.offsetLeft - (rail.clientWidth - active.offsetWidth) / 2;
            rail.scrollTo({ left: Math.max(0, left), behavior: 'smooth' });
        }

        var trackArea = root.classList.contains('vt-page') ? 'tour_page' : 'home';

        function track(name) {
            if (typeof window.patinaTrack === 'function') {
                window.patinaTrack(name, { tour_location: trackArea, scene: current });
            }
        }

        function load(node) {
            var changed = node && NODE_RE.test(node) && node !== current;
            if (node && NODE_RE.test(node)) { current = node; }
            var src = base + '#' + current;

            if (!iframe) {
                track('tour_start');
                iframe = document.createElement('iframe');
                iframe.className = 'vt-frame';
                iframe.title = root.getAttribute('data-iframe-title') || '360°';
                iframe.setAttribute('allow', 'fullscreen; accelerometer; gyroscope; magnetometer; xr-spatial-tracking');
                iframe.setAttribute('allowfullscreen', '');
                iframe.addEventListener('load', function () { root.classList.add('is-ready'); });
                iframe.src = src;
                stage.appendChild(iframe);
                root.classList.add('is-active');
            } else {
                iframe.src = src;
                if (changed) { track('tour_scene'); }
            }

            setActive(current);
            if (syncHash && window.history && history.replaceState) {
                history.replaceState(null, '', '#' + current);
            }
        }

        Array.prototype.forEach.call(startButtons, function (btn) {
            btn.addEventListener('click', function () { load(); });
        });

        Array.prototype.forEach.call(sceneButtons, function (btn) {
            btn.addEventListener('click', function () {
                load(btn.getAttribute('data-tour-node'));
                revealActive();
                var rect = stage.getBoundingClientRect();
                if (rect.top < 0 || rect.bottom > window.innerHeight) {
                    stage.scrollIntoView({ behavior: 'smooth', block: 'center' });
                }
            });
        });

        if (root.getAttribute('data-autoload') === '1') {
            var hash = window.location.hash.replace('#', '');
            load(NODE_RE.test(hash) ? hash : current);
            revealActive();
        } else {
            setActive(current);
        }
    }

    function boot() {
        var roots = document.querySelectorAll('[data-virtual-tour]');
        for (var i = 0; i < roots.length; i++) { initTour(roots[i]); }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', boot);
    } else {
        boot();
    }
})();
