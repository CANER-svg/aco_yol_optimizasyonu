"""
data/coordinates.py
===================
Senaryo 4: Antalya / Muratpaşa Kargo Dağıtım Rotası Lokasyon Verileri.

Muratpaşa ilçesinde yer alan 1 Kargo Dağıtım Merkezi (başlangıç/bitiş noktası)
ve 20 farklı ticari mağazanın gerçek mahalle/cadde adresleri ile doğrulanmış
coğrafi koordinatlarını (enlem, boylam) içerir.

Google Maps Geocoding API etkinleştirildiğinde bu adresler üzerinden
koordinatlar canlı olarak da güncellenebilir (bkz. `core/matrix_utils.py`).
"""

from __future__ import annotations

from typing import Any, Dict, List

# ---------------------------------------------------------------------------
# Başlangıç / Bitiş Noktası: Muratpaşa Kargo Dağıtım Merkezi
# ---------------------------------------------------------------------------
KARGO_MERKEZI: Dict[str, Any] = {
    "id": 0,
    "ad": "Muratpaşa Kargo Dağıtım Merkezi",
    "kisa_ad": "Kargo Merkezi (Depo)",
    "mahalle": "Yenigün",
    "kategori": "Dağıtım Merkezi",
    "adres": "Yenigün Mahallesi, Kızılırmak Caddesi, Muratpaşa, Antalya, Türkiye",
    "lat": 36.897568,
    "lon": 30.720596,
    "depo_mu": True,
}

# ---------------------------------------------------------------------------
# Antalya / Muratpaşa İlçesindeki 20 Farklı Mağaza
# ---------------------------------------------------------------------------
MURATPASA_MAGAZALARI: List[Dict[str, Any]] = [
    {
        "id": 1,
        "ad": "MarkAntalya AVM Mağazası",
        "kisa_ad": "MarkAntalya",
        "mahalle": "Tahılpazarı",
        "kategori": "AVM / Giyim",
        "adres": "Tahılpazarı Mahallesi, Kazım Özalp Caddesi No:84, Muratpaşa, Antalya, Türkiye",
        "lat": 36.892923,
        "lon": 30.704038,
        "depo_mu": False,
    },
    {
        "id": 2,
        "ad": "TerraCity AVM Mağazası",
        "kisa_ad": "TerraCity",
        "mahalle": "Fener",
        "kategori": "AVM / Çok Katlı",
        "adres": "Fener Mahallesi, Tekelioğlu Caddesi No:55, Muratpaşa, Antalya, Türkiye",
        "lat": 36.852484,
        "lon": 30.757174,
        "depo_mu": False,
    },
    {
        "id": 3,
        "ad": "Laura AVM Mağazası",
        "kisa_ad": "Laura AVM",
        "mahalle": "Fener",
        "kategori": "AVM / Moda",
        "adres": "Fener Mahallesi, Bülent Ecevit Bulvarı, Laura AVM, Muratpaşa, Antalya, Türkiye",
        "lat": 36.857928,
        "lon": 30.746499,
        "depo_mu": False,
    },
    {
        "id": 4,
        "ad": "Shemall AVM Mağazası",
        "kisa_ad": "Shemall",
        "mahalle": "Fener",
        "kategori": "AVM / Tasarım",
        "adres": "Fener Mahallesi, Tekelioğlu Caddesi No:3, Muratpaşa, Antalya, Türkiye",
        "lat": 36.856645,
        "lon": 30.747995,
        "depo_mu": False,
    },
    {
        "id": 5,
        "ad": "Işıklar Caddesi Giyim Mağazası",
        "kisa_ad": "Işıklar Cd.",
        "mahalle": "Gençlik",
        "kategori": "Giyim",
        "adres": "Gençlik Mahallesi, Işıklar Caddesi, Muratpaşa, Antalya, Türkiye",
        "lat": 36.876734,
        "lon": 30.711330,
        "depo_mu": False,
    },
    {
        "id": 6,
        "ad": "Güllük Caddesi Elektronik Mağazası",
        "kisa_ad": "Güllük Cd.",
        "mahalle": "Altındağ",
        "kategori": "Elektronik",
        "adres": "Altındağ Mahallesi, Güllük Caddesi, Muratpaşa, Antalya, Türkiye",
        "lat": 36.890916,
        "lon": 30.694714,
        "depo_mu": False,
    },
    {
        "id": 7,
        "ad": "Kapalı Yol (Kazım Özalp) Butik",
        "kisa_ad": "Kapalı Yol",
        "mahalle": "Tahılpazarı",
        "kategori": "Butik / Aksesuar",
        "adres": "Tahılpazarı Mahallesi, Kazım Özalp Caddesi, Muratpaşa, Antalya, Türkiye",
        "lat": 36.889256,
        "lon": 30.704658,
        "depo_mu": False,
    },
    {
        "id": 8,
        "ad": "Kaleiçi Hediyelik Eşya Mağazası",
        "kisa_ad": "Kaleiçi",
        "mahalle": "Selçuk",
        "kategori": "Hediyelik Eşya",
        "adres": "Selçuk Mahallesi, Kaleiçi, Muratpaşa, Antalya, Türkiye",
        "lat": 36.883881,
        "lon": 30.705896,
        "depo_mu": False,
    },
    {
        "id": 9,
        "ad": "Şirinyalı Eski Lara Mobilya",
        "kisa_ad": "Şirinyalı",
        "mahalle": "Şirinyalı",
        "kategori": "Mobilya / Dekorasyon",
        "adres": "Şirinyalı Mahallesi, Eski Lara Caddesi, Muratpaşa, Antalya, Türkiye",
        "lat": 36.859425,
        "lon": 30.735979,
        "depo_mu": False,
    },
    {
        "id": 10,
        "ad": "Çağlayan Barınaklar Spor Mağazası",
        "kisa_ad": "Çağlayan",
        "mahalle": "Çağlayan",
        "kategori": "Spor Giyim",
        "adres": "Çağlayan Mahallesi, Barınaklar Bulvarı, Muratpaşa, Antalya, Türkiye",
        "lat": 36.851800,
        "lon": 30.763319,
        "depo_mu": False,
    },
    {
        "id": 11,
        "ad": "Güzeloba Lara Ev Tekstili",
        "kisa_ad": "Güzeloba",
        "mahalle": "Güzeloba",
        "kategori": "Ev Tekstili",
        "adres": "Güzeloba Mahallesi, Lara Caddesi, Muratpaşa, Antalya, Türkiye",
        "lat": 36.855495,
        "lon": 30.795542,
        "depo_mu": False,
    },
    {
        "id": 12,
        "ad": "Bahçelievler Konyaaltı Cd. Optik",
        "kisa_ad": "Bahçelievler",
        "mahalle": "Bahçelievler",
        "kategori": "Optik / Saat",
        "adres": "Bahçelievler Mahallesi, Konyaaltı Caddesi No:88, Muratpaşa, Antalya, Türkiye",
        "lat": 36.885056,
        "lon": 30.680557,
        "depo_mu": False,
    },
    {
        "id": 13,
        "ad": "Meltem Bulvarı Kitap & Kırtasiye",
        "kisa_ad": "Meltem",
        "mahalle": "Meltem",
        "kategori": "Kitap / Kırtasiye",
        "adres": "Meltem Mahallesi, Meltem Bulvarı, Muratpaşa, Antalya, Türkiye",
        "lat": 36.892639,
        "lon": 30.669929,
        "depo_mu": False,
    },
    {
        "id": 14,
        "ad": "Varlık Mahallesi Ayakkabı Mağazası",
        "kisa_ad": "Varlık",
        "mahalle": "Varlık",
        "kategori": "Ayakkabı",
        "adres": "Varlık Mahallesi, Kazım Karabekir Caddesi, Muratpaşa, Antalya, Türkiye",
        "lat": 36.889690,
        "lon": 30.682405,
        "depo_mu": False,
    },
    {
        "id": 15,
        "ad": "Meydankavağı Perge Beyaz Eşya",
        "kisa_ad": "Meydankavağı",
        "mahalle": "Meydankavağı",
        "kategori": "Beyaz Eşya",
        "adres": "Meydankavağı Mahallesi, Perge Bulvarı, Muratpaşa, Antalya, Türkiye",
        "lat": 36.881233,
        "lon": 30.732121,
        "depo_mu": False,
    },
    {
        "id": 16,
        "ad": "Kızıltoprak Aspendos Yapı Market",
        "kisa_ad": "Kızıltoprak",
        "mahalle": "Kızıltoprak",
        "kategori": "Yapı Market",
        "adres": "Kızıltoprak Mahallesi, Aspendos Bulvarı, Muratpaşa, Antalya, Türkiye",
        "lat": 36.892593,
        "lon": 30.728161,
        "depo_mu": False,
    },
    {
        "id": 17,
        "ad": "Etiler Evliya Çelebi Teknoloji",
        "kisa_ad": "Etiler",
        "mahalle": "Etiler",
        "kategori": "Teknoloji",
        "adres": "Etiler Mahallesi, Evliya Çelebi Caddesi, Muratpaşa, Antalya, Türkiye",
        "lat": 36.899975,
        "lon": 30.711107,
        "depo_mu": False,
    },
    {
        "id": 18,
        "ad": "Kırcami Perge Kozmetik Mağazası",
        "kisa_ad": "Kırcami",
        "mahalle": "Kırcami",
        "kategori": "Kozmetik",
        "adres": "Kırcami Mahallesi, Perge Bulvarı, Muratpaşa, Antalya, Türkiye",
        "lat": 36.870368,
        "lon": 30.735679,
        "depo_mu": False,
    },
    {
        "id": 19,
        "ad": "Yüksekalan Mevlana Cd. Züccaciye",
        "kisa_ad": "Yüksekalan",
        "mahalle": "Yüksekalan",
        "kategori": "Züccaciye",
        "adres": "Yüksekalan Mahallesi, Mevlana Caddesi, Muratpaşa, Antalya, Türkiye",
        "lat": 36.892811,
        "lon": 30.712961,
        "depo_mu": False,
    },
    {
        "id": 20,
        "ad": "Yeşilbahçe Metin Kasapoğlu Mağazası",
        "kisa_ad": "Yeşilbahçe",
        "mahalle": "Yeşilbahçe",
        "kategori": "Ev & Yaşam",
        "adres": "Yeşilbahçe Mahallesi, Metin Kasapoğlu Caddesi, Muratpaşa, Antalya, Türkiye",
        "lat": 36.870480,
        "lon": 30.726210,
        "depo_mu": False,
    },
]


def get_locations(depo_dahil: bool = True) -> List[Dict[str, Any]]:
    """
    Optimizasyonda kullanılacak lokasyon listesini döndürür.

    Parametreler
    ------------
    depo_dahil : bool, varsayılan True
        True ise indeks 0'da Muratpaşa Kargo Dağıtım Merkezi + 20 mağaza (toplam 21 nokta),
        False ise yalnızca 20 mağaza döndürülür.
    """
    if depo_dahil:
        return [dict(KARGO_MERKEZI)] + [dict(m) for m in MURATPASA_MAGAZALARI]
    return [dict(m) for m in MURATPASA_MAGAZALARI]
