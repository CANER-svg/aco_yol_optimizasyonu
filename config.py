"""
config.py
=========
Karınca Kolonisi Algoritması (ACO) ve uygulama için merkezi yapılandırma ayarları.

Bu dosya, Senaryo 4 (Antalya / Muratpaşa Kargo Dağıtım Rotası Optimizasyonu)
için varsayılan algoritma parametrelerini, sınır değerlerini ve dosya yollarını içerir.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Proje Dizin Yolları
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
FIGURE_DIR = BASE_DIR / "figure"
CACHE_DIR = DATA_DIR / "cache"

ROTA_FIGURE_PATH = FIGURE_DIR / "rota.png"
CONVERGENCE_FIGURE_PATH = FIGURE_DIR / "convergence.png"
DISTANCE_CACHE_PATH = CACHE_DIR / "distance_matrix_cache.json"
GEOCODE_CACHE_PATH = CACHE_DIR / "geocode_cache.json"

# ---------------------------------------------------------------------------
# Senaryo Bilgileri (Öğrenci No Son Hane: 4 -> Senaryo 4)
# ---------------------------------------------------------------------------
SCENARIO_TITLE = "Antalya Muratpaşa Kargo Rota Optimizasyonu (Senaryo 4)"
SCENARIO_DESCRIPTION = (
    "Antalya'nın Muratpaşa ilçesindeki bir kargo firmasının, 20 farklı mağazaya "
    "günde 1 kez uğrayarak başlangıç noktasına döneceği en kısa rotanın "
    "Google Maps API (Driving Distance) ve Karınca Kolonisi Algoritması (ACO) "
    "ile optimize edilmesi."
)

# ---------------------------------------------------------------------------
# ACO Varsayılan Parametreleri
# ---------------------------------------------------------------------------
DEFAULT_ACO_PARAMS = {
    "karinca_sayisi": 35,        # Her iterasyonda tur oluşturan karınca sayısı (m)
    "iterasyon_sayisi": 100,     # Toplam iterasyon (döngü) sayısı
    "alpha": 1.0,                # Feromon izinin önem katsayısı (α)
    "beta": 2.5,                 # Mesafe/sezgisel bilginin önem katsayısı (β)
    "buharlasma_orani": 0.4,     # Feromon buharlaşma oranı (ρ, 0 < ρ < 1)
    "q_sabiti": 100.0,           # Feromon bırakma sabiti (Q)
    "baslangic_feromon": 1.0,    # Tüm kenarlar için başlangıç feromon miktarı (τ₀)
    "elitist_agirlik": 1.0,      # En iyi rotaya ek feromon takviye katsayısı
    "seed": 42,                  # Tekrarlanabilirlik için rastgelelik tohumu
}

# Streamlit arayüzündeki kaydırıcılar (slider) için güvenli aralıklar
ACO_PARAM_BOUNDS = {
    "karinca_sayisi": {"min": 5, "max": 100, "step": 5},
    "iterasyon_sayisi": {"min": 10, "max": 300, "step": 10},
    "alpha": {"min": 0.1, "max": 5.0, "step": 0.1},
    "beta": {"min": 0.5, "max": 8.0, "step": 0.1},
    "buharlasma_orani": {"min": 0.05, "max": 0.95, "step": 0.05},
    "q_sabiti": {"min": 10.0, "max": 500.0, "step": 10.0},
}

# ---------------------------------------------------------------------------
# Google Maps API Ayarları
# ---------------------------------------------------------------------------
# Google Maps Distance Matrix API tek istekte en fazla 100 eleman (origin x destination)
# kabul eder. 21x21 = 441 eleman olduğu için matris 10x10'luk bloklar halinde sorgulanır.
GOOGLE_MAPS_BATCH_SIZE = 10
GOOGLE_MAPS_TRAVEL_MODE = "driving"  # Gerçek karayolu sürüş mesafesi
GOOGLE_MAPS_LANGUAGE = "tr"

# Harita başlangıç merkezi (Antalya / Muratpaşa)
MURATPASA_CENTER = (36.8780, 30.7280)
DEFAULT_MAP_ZOOM = 13
