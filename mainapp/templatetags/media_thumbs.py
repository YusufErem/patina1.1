"""Medya görselleri için küçük resim (webp) filtresi.

Kullanım:  {% load media_thumbs %}  <img src="{{ room_image.image|thumb:640 }}">
           {{ "/media/gallery/patina-2.jpg"|thumb:640 }}

Küçük resimler `python manage.py make_thumbnails` ile media/thumbs/<genişlik>/ altına üretilir.
Küçük resim yoksa (ör. yeni yüklenmiş bir görsel) orijinal görselin adresi döner; sayfa asla kırılmaz.
"""
import os
from functools import lru_cache

from django import template
from django.conf import settings

register = template.Library()

THUMB_DIR = 'thumbs'


def media_relpath(value):
    """ImageFieldFile, '/media/x.jpg' ya da 'x.jpg' -> MEDIA_ROOT'a göre göreli yol."""
    name = getattr(value, 'name', None)
    if name is None:
        name = str(value or '')
        if name.startswith(settings.MEDIA_URL):
            name = name[len(settings.MEDIA_URL):]
    return name.lstrip('/')


def thumb_relpath(relpath, width):
    base, _ext = os.path.splitext(relpath)
    return f'{THUMB_DIR}/{int(width)}/{base}.webp'


@lru_cache(maxsize=4096)
def _thumb_exists(relpath, width):
    return os.path.exists(os.path.join(settings.MEDIA_ROOT, thumb_relpath(relpath, width)))


@register.filter
def thumb(value, width):
    relpath = media_relpath(value)
    if not relpath:
        return ''
    if _thumb_exists(relpath, int(width)):
        return settings.MEDIA_URL + thumb_relpath(relpath, width)
    return settings.MEDIA_URL + relpath
