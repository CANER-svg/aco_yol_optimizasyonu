"""
core/matrix_utils.py
====================
Google Maps API (Geocoding API & Distance Matrix API) entegrasyonu ve
mesafe/süre matrisi yönetimi.

Özellikler:
- API anahtarını güvenli şekilde önce Streamlit secrets (.streamlit/secrets.toml),
  ardından .env dosyasından (python-dotenv) okur.
- Google Maps Geocoding API ile adreslerden gerçek koordinat ve doğrulanmış adres çeker.
- Google Maps Distance Matrix API (mode="driving") ile gerçek karayolu sürüş mesafesi
  ve sürüş süresi matrisi oluşturur.
- Google'ın tek istekteki 100 eleman sınırını (origin x destination <= 100) aşmamak
  için 10x10 parçalı (batch) sorgulama yapar.
- API kotasını korumak için sonuçları yerel JSON önbelleğine (data/cache/) kaydeder.
- API anahtarı girilmediğinde veya offline kullanımda Haversine yedek modunu sunar.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from dotenv import load_dotenv

from config import (
    CACHE_DIR,
    DISTANCE_CACHE_PATH,
    GEOCODE_CACHE_PATH,
    GOOGLE_MAPS_BATCH_SIZE,
    GOOGLE_MAPS_LANGUAGE,
    GOOGLE_MAPS_TRAVEL_MODE,
)
from core.haversine import build_haversine_distance_matrix, haversine_distance

# Şehir içi ortalama hız tahmini (Haversine modunda yaklaşık süre hesabı için: 30 km/saat)
ESTIMATED_URBAN_SPEED_KMH = 30.0


@dataclass
class DistanceMatrixBundle:
    """Mesafe matrisi, süre matrisi ve veri kaynağı meta bilgisini bir arada tutar."""

    distance_matrix_km: np.ndarray        # (N, N) kilometre cinsinden mesafe matrisi
    duration_matrix_min: np.ndarray       # (N, N) dakika cinsinden tahmini sürüş süresi
    source: str                           # "google_maps" veya "haversine"
    source_label: str                     # Arayüzde gösterilecek açıklayıcı etiket
    from_cache: bool = False              # Verinin önbellekten gelip gelmediği
    warning_message: Optional[str] = None # API hatası veya yedek mod uyarısı


def _is_valid_api_key(key: Optional[str]) -> bool:
    """Anahtarın boş veya şablon metin olmadığını doğrular."""
    if not key:
        return False
    cleaned = key.strip()
    if not cleaned:
        return False
    placeholders = (
        "BURAYA_",
        "YOUR_API_KEY",
        "API_KEY_HERE",
        "REPLACE_ME",
    )
    return not any(cleaned.upper().startswith(p) for p in placeholders)


def get_google_maps_api_key() -> Optional[str]:
    """
    Google Maps API anahtarını güvenli biçimde okur.

    Okuma sırası:
    1. Streamlit secrets (.streamlit/secrets.toml) -> GOOGLE_MAPS_API_KEY
    2. Ortam değişkeni / .env dosyası -> GOOGLE_MAPS_API_KEY
    """
    # 1) Streamlit secrets kontrolü (Streamlit dışında çalışırken hata vermemesi için korumalı)
    try:
        import streamlit as st

        if "GOOGLE_MAPS_API_KEY" in st.secrets:
            secret_key = str(st.secrets["GOOGLE_MAPS_API_KEY"]).strip()
            if _is_valid_api_key(secret_key):
                return secret_key
    except Exception:
        pass

    # 2) .env ve ortam değişkeni kontrolü
    load_dotenv(override=False)
    env_key = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()
    if _is_valid_api_key(env_key):
        return env_key

    return None


def _compute_locations_hash(locations: Sequence[Dict[str, Any]]) -> str:
    """Önbellek anahtarı için lokasyon koordinat ve adreslerinden benzersiz özet üretir."""
    payload = [
        (loc["ad"], loc["adres"], round(float(loc["lat"]), 6), round(float(loc["lon"]), 6))
        for loc in locations
    ]
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:16]


def _load_json_cache(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_json_cache(path: Path, data: Dict[str, Any]) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def geocode_locations_with_google_maps(
    locations: Sequence[Dict[str, Any]],
    api_key: Optional[str] = None,
    use_cache: bool = True,
) -> Tuple[List[Dict[str, Any]], str]:
    """
    Verilen lokasyon adreslerini Google Maps Geocoding API ile sorgulayarak
    en güncel (enlem, boylam) koordinatlarını ve resmi Google adreslerini döndürür.

    API anahtarı yoksa veya bir adres çözümlenemezse yerleşik doğrulanmış
    koordinatlar korunur.
    """
    resolved_key = api_key or get_google_maps_api_key()
    updated_locations = [dict(loc) for loc in locations]

    if not _is_valid_api_key(resolved_key):
        return (
            updated_locations,
            "Google Maps API anahtarı bulunamadı; önceden doğrulanmış Muratpaşa koordinatları kullanılıyor.",
        )

    try:
        import googlemaps
    except ImportError:
        return (
            updated_locations,
            "googlemaps paketi kurulu değil; yerleşik koordinatlar kullanılıyor.",
        )

    cache = _load_json_cache(GEOCODE_CACHE_PATH) if use_cache else {}
    gmaps = googlemaps.Client(key=resolved_key)
    api_hits = 0
    cache_hits = 0

    for loc in updated_locations:
        address = loc["adres"]
        if use_cache and address in cache:
            loc["lat"] = float(cache[address]["lat"])
            loc["lon"] = float(cache[address]["lon"])
            loc["google_adres"] = cache[address].get("google_adres", address)
            cache_hits += 1
            continue

        try:
            response = gmaps.geocode(
                address,
                language=GOOGLE_MAPS_LANGUAGE,
                region="tr",
            )
            if response:
                geo = response[0]["geometry"]["location"]
                formatted = response[0].get("formatted_address", address)
                loc["lat"] = round(float(geo["lat"]), 6)
                loc["lon"] = round(float(geo["lng"]), 6)
                loc["google_adres"] = formatted
                cache[address] = {
                    "lat": loc["lat"],
                    "lon": loc["lon"],
                    "google_adres": formatted,
                }
                api_hits += 1
        except Exception:
            # Tek bir adreste hata olursa yerleşik koordinat bozulmaz
            continue

    if use_cache and api_hits > 0:
        _save_json_cache(GEOCODE_CACHE_PATH, cache)

    status = (
        f"Google Maps Geocoding API tamamlandı "
        f"(API sorgusu: {api_hits}, önbellek: {cache_hits})."
    )
    return updated_locations, status


def build_google_maps_distance_matrix(
    locations: Sequence[Dict[str, Any]],
    api_key: str,
    use_cache: bool = True,
    batch_size: int = GOOGLE_MAPS_BATCH_SIZE,
) -> DistanceMatrixBundle:
    """
    Google Maps Distance Matrix API (driving) kullanarak N x N gerçek karayolu
    mesafe matrisi (km) ve sürüş süresi matrisi (dakika) oluşturur.

    Google Maps API'nin istek başı 100 eleman sınırına uymak için lokasyonları
    `batch_size x batch_size` (varsayılan 10x10 = 100) bloklar halinde sorgular.
    """
    import googlemaps

    n = len(locations)
    loc_hash = _compute_locations_hash(locations)
    cache_key = f"gmaps_{GOOGLE_MAPS_TRAVEL_MODE}_{loc_hash}"

    # 1) Önbellek kontrolü
    if use_cache:
        cache = _load_json_cache(DISTANCE_CACHE_PATH)
        if cache_key in cache:
            entry = cache[cache_key]
            return DistanceMatrixBundle(
                distance_matrix_km=np.array(entry["distance_matrix_km"], dtype=float),
                duration_matrix_min=np.array(entry["duration_matrix_min"], dtype=float),
                source="google_maps",
                source_label="Google Maps API (Driving Distance - Önbellek)",
                from_cache=True,
            )

    # 2) Canlı Google Maps Distance Matrix API sorgulaması (parçalı / batch)
    gmaps = googlemaps.Client(key=api_key)
    coords_str = [f"{loc['lat']},{loc['lon']}" for loc in locations]
    coords_tuple = [(float(loc["lat"]), float(loc["lon"])) for loc in locations]

    dist_km = np.zeros((n, n), dtype=float)
    dur_min = np.zeros((n, n), dtype=float)
    fallback_cells = 0

    for i_start in range(0, n, batch_size):
        i_end = min(i_start + batch_size, n)
        origins_batch = coords_str[i_start:i_end]

        for j_start in range(0, n, batch_size):
            j_end = min(j_start + batch_size, n)
            dests_batch = coords_str[j_start:j_end]

            response = gmaps.distance_matrix(
                origins=origins_batch,
                destinations=dests_batch,
                mode=GOOGLE_MAPS_TRAVEL_MODE,
                language=GOOGLE_MAPS_LANGUAGE,
                units="metric",
            )

            rows = response.get("rows", [])
            for local_i, row in enumerate(rows):
                global_i = i_start + local_i
                elements = row.get("elements", [])
                for local_j, elem in enumerate(elements):
                    global_j = j_start + local_j
                    if global_i == global_j:
                        dist_km[global_i, global_j] = 0.0
                        dur_min[global_i, global_j] = 0.0
                        continue

                    if elem.get("status") == "OK":
                        dist_km[global_i, global_j] = elem["distance"]["value"] / 1000.0
                        dur_min[global_i, global_j] = elem["duration"]["value"] / 60.0
                    else:
                        # Rota bulunamayan tekil hücre için Haversine yedeği
                        fallback_dist = haversine_distance(
                            coords_tuple[global_i], coords_tuple[global_j]
                        )
                        dist_km[global_i, global_j] = fallback_dist
                        dur_min[global_i, global_j] = (
                            fallback_dist / ESTIMATED_URBAN_SPEED_KMH
                        ) * 60.0
                        fallback_cells += 1

    # 3) Önbelleğe kaydet
    if use_cache:
        cache = _load_json_cache(DISTANCE_CACHE_PATH)
        cache[cache_key] = {
            "distance_matrix_km": dist_km.tolist(),
            "duration_matrix_min": dur_min.tolist(),
        }
        _save_json_cache(DISTANCE_CACHE_PATH, cache)

    warning = None
    if fallback_cells > 0:
        warning = (
            f"{fallback_cells} rota hücresinde Google Maps yanıt vermediği için "
            f"Haversine mesafesi kullanıldı."
        )

    return DistanceMatrixBundle(
        distance_matrix_km=dist_km,
        duration_matrix_min=dur_min,
        source="google_maps",
        source_label="Google Maps API (Gerçek Karayolu / Driving Distance)",
        from_cache=False,
        warning_message=warning,
    )


def build_haversine_bundle(
    locations: Sequence[Dict[str, Any]],
    warning_message: Optional[str] = None,
) -> DistanceMatrixBundle:
    """Haversine (kuş uçuşu) mesafe matrisi ve tahmini sürüş süresi paketi oluşturur."""
    coords = [(float(loc["lat"]), float(loc["lon"])) for loc in locations]
    dist_km = build_haversine_distance_matrix(coords)
    dur_min = (dist_km / ESTIMATED_URBAN_SPEED_KMH) * 60.0
    np.fill_diagonal(dur_min, 0.0)

    return DistanceMatrixBundle(
        distance_matrix_km=dist_km,
        duration_matrix_min=dur_min,
        source="haversine",
        source_label="Haversine (Kuş Uçuşu Mesafe)",
        from_cache=False,
        warning_message=warning_message,
    )


def get_distance_matrix(
    locations: Sequence[Dict[str, Any]],
    prefer_google_maps: bool = True,
    api_key: Optional[str] = None,
    use_cache: bool = True,
) -> DistanceMatrixBundle:
    """
    Mesafe matrisini oluşturmak için ana giriş noktası.

    - `prefer_google_maps=True` ve geçerli bir Google Maps API anahtarı varsa
      Google Maps Distance Matrix API (driving) kullanılır.
    - Anahtar tanımlı değilse veya API hatası oluşursa uygulama çökmeden
      Haversine yedek moduna düşer ve kullanıcıya açıklayıcı uyarı mesajı döndürür.
    """
    if not prefer_google_maps:
        return build_haversine_bundle(locations)

    resolved_key = api_key or get_google_maps_api_key()
    if not _is_valid_api_key(resolved_key):
        return build_haversine_bundle(
            locations,
            warning_message=(
                "Google Maps API anahtarı (.env veya .streamlit/secrets.toml içinde) "
                "tanımlı değil. Şu an Haversine (kuş uçuşu) yedek mesafe matrisi "
                "kullanılıyor. Gerçek sürüş mesafesi için GOOGLE_MAPS_API_KEY ekleyin."
            ),
        )

    try:
        return build_google_maps_distance_matrix(
            locations=locations,
            api_key=resolved_key,
            use_cache=use_cache,
        )
    except Exception as exc:
        return build_haversine_bundle(
            locations,
            warning_message=(
                f"Google Maps API çağrısı başarısız oldu ({exc}). "
                "Haversine (kuş uçuşu) yedek mesafe matrisi kullanılıyor."
            ),
        )
