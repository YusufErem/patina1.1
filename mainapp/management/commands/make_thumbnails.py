"""Sitede kullanılan görsellerin webp küçük resimlerini üretir.

    python manage.py make_thumbnails           # eksik/eskimiş olanları üret
    python manage.py make_thumbnails --force   # hepsini yeniden üret

Yeni oda/slider görseli eklendikten sonra çalıştırın ve media/thumbs klasörünü commit'leyin
(canlıda medya dosyaları repodan sunuluyor).
"""
import glob
import os

from django.conf import settings
from django.core.management.base import BaseCommand
from PIL import Image, ImageOps

from mainapp.models import AboutSection, HomePageImage, RoomImage
from mainapp.templatetags.media_thumbs import thumb_relpath

QUALITY = 78


def wanted_thumbnails():
    """(medya göreli yolu, genişlik) çiftleri - şablonlarda kullanılan boyutlarla aynı olmalı."""
    pairs = set()
    for img in RoomImage.objects.all():
        pairs.add((img.image.name, 640))         # ana sayfa oda kartları
        pairs.add((img.image.name, 320))         # odalar sayfası galeri şeridi, tur sayfası çipleri
    for img in HomePageImage.objects.all():      # hero slider (aynı genişlik, webp'ye çevrilir)
        pairs.add((img.image.name, 1600))
    for sec in AboutSection.objects.all():       # hakkımızda galerisi
        pairs.add((sec.image.name, 640))
    for path in glob.glob(os.path.join(settings.MEDIA_ROOT, 'gallery', '*.jpg')):
        rel = os.path.relpath(path, settings.MEDIA_ROOT)
        pairs.add((rel, 640))
        pairs.add((rel, 1200))
    return sorted(p for p in pairs if p[0])


class Command(BaseCommand):
    help = 'Sitede kullanılan görsellerin webp küçük resimlerini media/thumbs altına üretir'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true', help='Var olanları da yeniden üret')

    def handle(self, *args, **options):
        made = skipped = missing = 0
        saved_bytes = 0
        for rel, width in wanted_thumbnails():
            src = os.path.join(settings.MEDIA_ROOT, rel)
            dst = os.path.join(settings.MEDIA_ROOT, thumb_relpath(rel, width))
            if not os.path.exists(src):
                missing += 1
                self.stdout.write(self.style.WARNING(f'Kaynak yok: {rel}'))
                continue
            if not options['force'] and os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
                skipped += 1
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with Image.open(src) as im:
                im = ImageOps.exif_transpose(im).convert('RGB')
                if im.width > width:
                    im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
                tmp = dst + '.tmp'
                im.save(tmp, 'WEBP', quality=QUALITY, method=6)
                os.replace(tmp, dst)
            saved_bytes += os.path.getsize(src) - os.path.getsize(dst)
            made += 1
        self.stdout.write(self.style.SUCCESS(
            f'{made} üretildi, {skipped} güncel, {missing} kaynak eksik. '
            f'Kazanç: {saved_bytes / 1024 / 1024:.1f} MB'))
