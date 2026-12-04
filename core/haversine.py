"""
core/haversine.py
=================
İki coğrafi koordinat (enlem, boylam) arasındaki kuş uçuşu mesafeyi
Haversine formülü ile kilometre (km) cinsinden hesaplar.

Not: Ödev kapsamında ana mesafe kaynağı Google Maps Distance Matrix API'dir
(gerçek karayolu sürüş mesafesi). Bu modül ise:
  1. API anahtarı henüz tanımlanmadığında uygulamanın kesintisiz çalışması,
  2. Gerçek sürüş mesafesi ile kuş uçuşu mesafe arasındaki farkın
     karşılaştırılabilmesi
amacıyla yedek/karşılaştırma hesaplayıcısı olarak kullanılır.
"""

from __future__ import annotations

import math
from typing import Sequence, Tuple

import numpy as np

# Dünya'nın ortalama yarıçapı (kilometre cinsinden)
EARTH_RADIUS_KM = 6371.0088


def haversine_distance(
    coord1: Tuple[float, float],
    coord2: Tuple[float, float],
) -> float:
    """
    İki (enlem, boylam) noktası arasındaki kuş uçuşu mesafeyi km cinsinden döndürür.

    Parametreler
    ------------
    coord1 : Tuple[float, float]
        İlk noktanın (enlem, boylam) koordinatı (derece).
    coord2 : Tuple[float, float]
        İkinci noktanın (enlem, boylam) koordinatı (derece).

    Dönüş
    -----
    float
        İki nokta arasındaki büyük daire (kuş uçuşu) mesafesi (km).
    """
    lat1, lon1 = coord1
    lat2, lon2 = coord2

    # Dereceden radyana dönüşüm
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    # Haversine formülü:
    # a = sin²(Δφ/2) + cos(φ₁) * cos(φ₂) * sin²(Δλ/2)
    # c = 2 * atan2(√a, √(1-a))
    # d = R * c
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))

    return EARTH_RADIUS_KM * c


def build_haversine_distance_matrix(
    coordinates: Sequence[Tuple[float, float]],
) -> np.ndarray:
    """
    Verilen koordinat listesi için simetrik N x N kuş uçuşu mesafe matrisi (km) oluşturur.

    Parametreler
    ------------
    coordinates : Sequence[Tuple[float, float]]
        [(lat_0, lon_0), (lat_1, lon_1), ...] biçiminde koordinat dizisi.

    Dönüş
    -----
    np.ndarray
        (N, N) boyutlu, kilometre cinsinden mesafe matrisi. Köşegen 0.0'dır.
    """
    n = len(coordinates)
    matrix = np.zeros((n, n), dtype=float)

    for i in range(n):
        for j in range(i + 1, n):
            dist = haversine_distance(coordinates[i], coordinates[j])
            matrix[i, j] = dist
            matrix[j, i] = dist

    return matrix
