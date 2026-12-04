"""
core/matrix_utils.py
====================
Google Maps API (Routes API v2, Geocoding API & Distance Matrix API) entegrasyonu ve
mesafe/süre matrisi yönetimi.

Özellikler:
- API anahtarını güvenli şekilde önce Streamlit secrets (.streamlit/secrets.toml),
  ardından .env dosyasından (python-dotenv) okur.
- Google Maps Geocoding API ile adreslerden gerçek koordinat ve doğrulanmış adres çeker.
- Öncelikli olarak yeni Google Maps Routes API (`computeRouteMatrix`, DRIVE modu) ile
  gerçek karayolu sürüş mesafesi ve sürüş süresi matrisi oluşturur; eski projeler için
  Distance Matrix API (Legacy) yedeğini de destekler.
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
import requests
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
    first_error: Optional[str] = None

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
        except Exception as exc:
            # Tek bir adreste hata olursa yerleşik koordinat bozulmaz
            if first_error is None:
                first_error = str(exc)
            continue

    if use_cache and api_hits > 0:
        _save_json_cache(GEOCODE_CACHE_PATH, cache)

    if api_hits == 0 and cache_hits == 0 and first_error:
        status = (
            f"Google Maps Geocoding API yanıt vermedi ({first_error}); "
            "yerleşik doğrulanmış koordinatlar kullanılıyor."
        )
    else:
        status = (
            f"Google Maps Geocoding API tamamlandı "
            f"(API sorgusu: {api_hits}, önbellek: {cache_hits})."
        )
    return updated_locations, status


ROUTES_MATRIX_URL = "https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix"
ROUTES_MAX_BATCH_SIZE = 25  # 25 x 25 = 625 eleman (Routes API üst sınırı)


def _parse_duration_seconds(duration_str: Optional[str]) -> float:
    """Google Routes API süre metnini (örn. '412s' veya '412.5s') saniyeye çevirir."""
    if not duration_str:
        return 0.0
    cleaned = str(duration_str).strip().rstrip("s")
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def _extract_routes_error(resp: requests.Response) -> str:
    """Routes API hata yanıtından okunabilir mesaj çıkarır."""
    try:
        payload = resp.json()
        if isinstance(payload, list) and payload:
            payload = payload[0]
        if isinstance(payload, dict) and "error" in payload:
            err = payload["error"]
            msg = err.get("message") or str(err)
            status = err.get("status", "")
            return f"{status}: {msg}" if status else msg
    except Exception:
        pass
    return (resp.text or "").strip()[:240] or f"HTTP {resp.status_code}"


def _fetch_routes_api_matrix(
    coords_tuple: Sequence[Tuple[float, float]],
    api_key: str,
) -> Tuple[np.ndarray, np.ndarray, int]:
    """
    Yeni Google Maps Routes API (`computeRouteMatrix`) ile gerçek karayolu
    sürüş mesafesi (km) ve süresi (dakika) matrisini oluşturur.
    """
    n = len(coords_tuple)
    dist_km = np.zeros((n, n), dtype=float)
    dur_min = np.zeros((n, n), dtype=float)
    seen = np.zeros((n, n), dtype=bool)
    fallback_cells = 0

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": (
            "originIndex,destinationIndex,status,condition,distanceMeters,duration"
        ),
    }

    def _to_waypoint(lat: float, lon: float) -> Dict[str, Any]:
        return {
            "waypoint": {
                "location": {
                    "latLng": {
                        "latitude": lat,
                        "longitude": lon,
                    }
                }
            }
        }

    for i_start in range(0, n, ROUTES_MAX_BATCH_SIZE):
        i_end = min(i_start + ROUTES_MAX_BATCH_SIZE, n)
        origins_payload = [
            _to_waypoint(lat, lon) for lat, lon in coords_tuple[i_start:i_end]
        ]

        for j_start in range(0, n, ROUTES_MAX_BATCH_SIZE):
            j_end = min(j_start + ROUTES_MAX_BATCH_SIZE, n)
            dests_payload = [
                _to_waypoint(lat, lon) for lat, lon in coords_tuple[j_start:j_end]
            ]

            body = {
                "origins": origins_payload,
                "destinations": dests_payload,
                "travelMode": "DRIVE",
                "routingPreference": "TRAFFIC_UNAWARE",
                "languageCode": GOOGLE_MAPS_LANGUAGE,
                "units": "METRIC",
            }

            resp = requests.post(
                ROUTES_MATRIX_URL,
                headers=headers,
                json=body,
                timeout=30,
            )
            if resp.status_code != 200:
                raise RuntimeError(
                    f"Google Routes API hatası (HTTP {resp.status_code}): "
                    f"{_extract_routes_error(resp)}"
                )

            elements = resp.json()
            if isinstance(elements, dict) and "error" in elements:
                err = elements["error"]
                raise RuntimeError(
                    f"Google Routes API hatası: {err.get('message', err)}"
                )
            if not isinstance(elements, list):
                raise RuntimeError("Google Routes API beklenmeyen yanıt biçimi döndürdü.")

            for elem in elements:
                if isinstance(elem, dict) and "error" in elem:
                    err = elem["error"]
                    raise RuntimeError(
                        f"Google Routes API hatası: {err.get('message', err)}"
                    )

                local_i = int(elem.get("originIndex", 0))
                local_j = int(elem.get("destinationIndex", 0))
                global_i = i_start + local_i
                global_j = j_start + local_j
                seen[global_i, global_j] = True

                if global_i == global_j:
                    dist_km[global_i, global_j] = 0.0
                    dur_min[global_i, global_j] = 0.0
                    continue

                status = elem.get("status") or {}
                status_ok = not status or status.get("code", 0) == 0
                condition = elem.get("condition", "")

                if status_ok and condition == "ROUTE_EXISTS" and (
                    "distanceMeters" in elem or "duration" in elem
                ):
                    dist_km[global_i, global_j] = (
                        float(elem.get("distanceMeters", 0.0)) / 1000.0
                    )
                    dur_min[global_i, global_j] = (
                        _parse_duration_seconds(elem.get("duration")) / 60.0
                    )
                else:
                    fallback_dist = haversine_distance(
                        coords_tuple[global_i], coords_tuple[global_j]
                    )
                    dist_km[global_i, global_j] = fallback_dist
                    dur_min[global_i, global_j] = (
                        fallback_dist / ESTIMATED_URBAN_SPEED_KMH
                    ) * 60.0
                    fallback_cells += 1

    # Yanıtta hiç dönmeyen hücre varsa Haversine ile doldur
    for i in range(n):
        for j in range(n):
            if i != j and not seen[i, j]:
                fallback_dist = haversine_distance(coords_tuple[i], coords_tuple[j])
                dist_km[i, j] = fallback_dist
                dur_min[i, j] = (fallback_dist / ESTIMATED_URBAN_SPEED_KMH) * 60.0
                fallback_cells += 1

    if n > 1 and fallback_cells >= n * (n - 1):
        raise RuntimeError(
            "Google Routes API hiçbir rota çifti için geçerli sürüş mesafesi döndürmedi."
        )

    return dist_km, dur_min, fallback_cells


def _fetch_legacy_distance_matrix(
    locations: Sequence[Dict[str, Any]],
    coords_tuple: Sequence[Tuple[float, float]],
    api_key: str,
    batch_size: int = GOOGLE_MAPS_BATCH_SIZE,
) -> Tuple[np.ndarray, np.ndarray, int]:
    """
    Eski (Legacy) Google Maps Distance Matrix API'yi etkinleştirmiş projeler için
    geriye dönük uyumlu 10x10 parçalı sorgulama.
    """
    import googlemaps

    n = len(locations)
    gmaps = googlemaps.Client(key=api_key)
    coords_str = [f"{loc['lat']},{loc['lon']}" for loc in locations]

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
                        fallback_dist = haversine_distance(
                            coords_tuple[global_i], coords_tuple[global_j]
                        )
                        dist_km[global_i, global_j] = fallback_dist
                        dur_min[global_i, global_j] = (
                            fallback_dist / ESTIMATED_URBAN_SPEED_KMH
                        ) * 60.0
                        fallback_cells += 1

    return dist_km, dur_min, fallback_cells


def build_google_maps_distance_matrix(
    locations: Sequence[Dict[str, Any]],
    api_key: str,
    use_cache: bool = True,
    batch_size: int = GOOGLE_MAPS_BATCH_SIZE,
) -> DistanceMatrixBundle:
    """
    Google Maps Routes API v2 (`computeRouteMatrix`, DRIVE modu) kullanarak N x N
    gerçek karayolu mesafe matrisi (km) ve sürüş süresi matrisi (dakika) oluşturur.

    Eğer proje yalnızca eski Distance Matrix API (Legacy) etkinse otomatik olarak
    eski uç noktaya düşerek geriye dönük uyumluluk sağlar.
    """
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

    # 2) Önce yeni Routes API v2, başarısız olursa Legacy Distance Matrix API dene
    coords_tuple = [(float(loc["lat"]), float(loc["lon"])) for loc in locations]
    source_label = "Google Maps Routes API (Gerçek Karayolu / Driving Distance)"

    try:
        dist_km, dur_min, fallback_cells = _fetch_routes_api_matrix(
            coords_tuple=coords_tuple,
            api_key=api_key,
        )
    except Exception as routes_exc:
        try:
            dist_km, dur_min, fallback_cells = _fetch_legacy_distance_matrix(
                locations=locations,
                coords_tuple=coords_tuple,
                api_key=api_key,
                batch_size=batch_size,
            )
            source_label = "Google Maps Distance Matrix API (Gerçek Karayolu)"
        except Exception:
            # Yeni projelerde asıl çözüm Routes API olduğundan onun hata mesajını yükselt
            raise routes_exc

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
        source_label=source_label,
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
