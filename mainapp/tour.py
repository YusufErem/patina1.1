"""360° sanal tur (Pano2VR) yapılandırması.

Tur şu an Boost Creative Digital'in sunucusunda duruyor; adres settings.VIRTUAL_TOUR_URL
üzerinden geliyor. Tur dosyaları kendi sunucumuza taşınırsa sadece o ayarı değiştirmek yeterli.

Sahne kimlikleri (nodeX) turun pano.xml dosyasından alındı. Tur yeniden dışa aktarılırsa
kimlikler değişebilir; bu durumda aşağıdaki eşleşmeleri güncelleyin.
"""
from django.utils.translation import gettext_lazy as _

# Ana sayfa ve tur sayfasındaki "Genel Alanlar" sahneleri
TOUR_SCENES = [
    {'key': 'drone', 'node': 'node1', 'icon': 'fa-solid fa-mountain-sun', 'label': _('Kuşbakışı')},
    {'key': 'entrance', 'node': 'node2', 'icon': 'fa-solid fa-door-open', 'label': _('Giriş')},
    {'key': 'reception', 'node': 'node4', 'icon': 'fa-solid fa-bell-concierge', 'label': _('Resepsiyon')},
    {'key': 'terrace', 'node': 'node8', 'icon': 'fa-solid fa-sun', 'label': _('Teras')},
    {'key': 'parking', 'node': 'node13', 'icon': 'fa-solid fa-square-parking', 'label': _('Otopark')},
    {'key': 'rooms', 'node': 'node15', 'icon': 'fa-solid fa-bed', 'label': _('Odalar')},
]

# Oda tipi (RoomCategory.name_en) -> turdaki oda sahnesi.
# Turdaki oda numarası ile görsel karşılaştırma yapılarak eşleştirildi:
# 101 Superior, 102 Lover's Cave, 103 Princess, 104 Türk hamamlı, 105 King,
# 201 Valley & Balloon View, 202 Balloon View Cave Room.
ROOM_TOUR_NODES = {
    'Superior Room': 'node15',
    "Lover's Cave with Jacuzzi": 'node27',
    'Princess Cave Suite with Jacuzzi': 'node18',
    'Cave Room with Turkish Bath': 'node20',
    'King Cave Suite with Jacuzzi and View': 'node22',
    'Valley and Balloon View': 'node24',
    'Balloon View Cave Room': 'node29',
}


def scenes():
    """Sahneleri, statik önizleme görselinin yoluyla birlikte döndür."""
    return [dict(scene, thumb=f"img/tour/scene-{scene['key']}.webp") for scene in TOUR_SCENES]


def attach_tour_info(rooms, language='tr'):
    """Oda nesnelerine tur sahnesini ve dile göre görünen adını ekle."""
    rooms = list(rooms)
    for room in rooms:
        room.tour_node = ROOM_TOUR_NODES.get(room.name_en)
        room.display_name = getattr(room, f'name_{language}', '') or room.name_en
    return rooms
