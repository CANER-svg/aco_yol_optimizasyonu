"""
core/ant_algorithm.py
=====================
Gezgin Satıcı Problemi (TSP) için Karınca Kolonisi Algoritması (Ant Colony Optimization - ACO).

Algoritmanın Temel Adımları:
1. Başlatma:
   - Tüm şehir/mağaza çiftleri arasındaki başlangıç feromon düzeyi τ₀ olarak atanır.
   - Sezgisel bilgi (görünürlük) matrisi η_ij = 1 / d_ij olarak hesaplanır.
2. Çözüm Oluşturma (Karınca Döngüsü):
   - Her iterasyonda m adet karınca tüm mağazaları tam 1 kez ziyaret ederek
     kapalı bir tur (başlangıç noktasına dönüş dahil) oluşturur.
   - Bir karıncanın i düğümünden henüz ziyaret etmediği j düğümüne geçiş olasılığı:
       P_ij = [τ_ij^α * η_ij^β] / Σ_{l ∈ ziyaret_edilmemiş} [τ_il^α * η_il^β]
3. Feromon Güncelleme:
   - Buharlaşma: τ_ij ← (1 - ρ) * τ_ij  (eski/kötü izlerin zamanla silinmesi)
   - Bırakma: Her karınca geçtiği kenarlara Δτ = Q / L_k kadar feromon ekler.
   - Elitist Takviye: O ana kadar bulunan en iyi rotaya ek feromon bırakılarak
     yakınsama hızı ve kararlılığı artırılır.
4. Durma Koşulu:
   - Belirlenen iterasyon sayısı tamamlandığında en kısa tur ve yakınsama
     geçmişi döndürülür.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np


@dataclass
class ACOResult:
    """ACO çalıştırması sonucunda dönen tüm çıktı ve metrikleri tutar."""

    en_iyi_rota: List[int]                    # Başlangıç noktasından başlayıp orada biten indeks listesi
    en_iyi_mesafe: float                      # En kısa turun toplam mesafesi (km)
    ilk_iterasyon_mesafe: float               # İlk iterasyondaki en iyi mesafe (km)
    iyilesme_yuzdesi: float                   # İlk iterasyona göre sağlanan mesafe azalışı (%)
    en_iyi_mesafe_gecmisi: List[float]        # Her iterasyon sonunda global en iyi mesafe
    iterasyon_en_iyi_gecmisi: List[float]     # Her iterasyonun kendi en iyi karıncasının mesafesi
    iterasyon_ortalama_gecmisi: List[float]   # Her iterasyondaki karıncaların ortalama mesafesi
    en_iyi_iterasyon: int                     # Global en iyi rotanın bulunduğu iterasyon (1-tabanlı)
    calisma_suresi_sn: float                  # Toplam çalışma süresi (saniye)
    feromon_matrisi: np.ndarray               # Son iterasyon sonrası feromon matrisi


def rotayi_dogrula(rota: List[int], dugum_sayisi: int, baslangic_indeksi: int = 0) -> bool:
    """
    Üretilen turun geçerli bir kapalı TSP turu olup olmadığını kontrol eder:
    - Başlangıç ve bitiş noktası `baslangic_indeksi` olmalı,
    - 0..(dugum_sayisi-1) arasındaki her düğüm tam olarak 1 kez ziyaret edilmeli.
    """
    if len(rota) != dugum_sayisi + 1:
        return False
    if rota[0] != baslangic_indeksi or rota[-1] != baslangic_indeksi:
        return False
    ziyaret_edilenler = rota[:-1]
    return len(set(ziyaret_edilenler)) == dugum_sayisi and set(ziyaret_edilenler) == set(
        range(dugum_sayisi)
    )


def tur_uzunlugu_hesapla(rota: List[int], mesafe_matrisi: np.ndarray) -> float:
    """Verilen kapalı tur indeks listesinin toplam mesafesini (km) hesaplar."""
    toplam = 0.0
    for adim in range(len(rota) - 1):
        toplam += float(mesafe_matrisi[rota[adim], rota[adim + 1]])
    return toplam


class AntColonyOptimizer:
    """
    Karınca Kolonisi Optimizasyonu (ACO) ile En Kısa Tur (TSP) Çözücüsü.

    Simetrik (Haversine) ve asimetrik (Google Maps tek yönlü sürüş mesafeleri)
    mesafe matrislerinin her ikisiyle de doğru çalışır.
    """

    def __init__(
        self,
        mesafe_matrisi: np.ndarray,
        karinca_sayisi: int = 30,
        iterasyon_sayisi: int = 100,
        alpha: float = 1.0,
        beta: float = 3.0,
        buharlasma_orani: float = 0.5,
        q_sabiti: float = 100.0,
        baslangic_feromon: float = 1.0,
        elitist_agirlik: float = 2.0,
        baslangic_indeksi: int = 0,
        seed: Optional[int] = 42,
    ) -> None:
        # Girdi doğrulamaları
        mesafe_matrisi = np.asarray(mesafe_matrisi, dtype=float)
        if mesafe_matrisi.ndim != 2 or mesafe_matrisi.shape[0] != mesafe_matrisi.shape[1]:
            raise ValueError("Mesafe matrisi kare (N x N) olmalıdır.")
        if mesafe_matrisi.shape[0] < 2:
            raise ValueError("Optimizasyon için en az 2 lokasyon gereklidir.")
        if not (0.0 < buharlasma_orani < 1.0):
            raise ValueError("Buharlaşma oranı (ρ) 0 ile 1 arasında olmalıdır.")
        if karinca_sayisi < 1 or iterasyon_sayisi < 1:
            raise ValueError("Karınca sayısı ve iterasyon sayısı en az 1 olmalıdır.")

        self.mesafe_matrisi = mesafe_matrisi
        self.dugum_sayisi = mesafe_matrisi.shape[0]
        self.karinca_sayisi = int(karinca_sayisi)
        self.iterasyon_sayisi = int(iterasyon_sayisi)
        self.alpha = float(alpha)
        self.beta = float(beta)
        self.buharlasma_orani = float(buharlasma_orani)
        self.q_sabiti = float(q_sabiti)
        self.baslangic_feromon = float(baslangic_feromon)
        self.elitist_agirlik = float(elitist_agirlik)
        self.baslangic_indeksi = int(baslangic_indeksi)
        self.rng = np.random.default_rng(seed)

        # Sezgisel bilgi matrisi (η_ij = 1 / d_ij)
        # Sıfıra bölme hatasını engellemek için çok küçük bir epsilon kullanılır.
        with np.errstate(divide="ignore", invalid="ignore"):
            guvenli_mesafe = np.where(self.mesafe_matrisi > 1e-6, self.mesafe_matrisi, 1e-6)
            self.sezgisel_matris = 1.0 / guvenli_mesafe
        np.fill_diagonal(self.sezgisel_matris, 0.0)

        # Başlangıç feromon matrisi (τ_ij = τ₀)
        self.feromon_matrisi = np.full(
            (self.dugum_sayisi, self.dugum_sayisi),
            fill_value=self.baslangic_feromon,
            dtype=float,
        )
        np.fill_diagonal(self.feromon_matrisi, 0.0)

    def _rotayi_baslangica_hizala(self, tur: List[int]) -> List[int]:
        """
        Kapalı bir turun kenar yönünü bozmadan `baslangic_indeksi` düğümünden
        başlayıp yine o düğümde bitecek şekilde döndürür.

        Not: Yönlü (asimetrik) karayolu mesafelerinde dahi döngüsel kaydırma
        toplam mesafeyi birebir korur; böylece karıncalar farklı düğümlerden
        keşfe başlayıp her zaman kargo merkezinden başlayan standart rota üretir.
        """
        dugumler = tur[:-1]  # Son eleman ilk elemanla aynıdır
        pos = dugumler.index(self.baslangic_indeksi)
        hizali = dugumler[pos:] + dugumler[:pos]
        hizali.append(self.baslangic_indeksi)
        return hizali

    def _sonraki_dugum_sec(
        self,
        mevcut_dugum: int,
        ziyaret_edilmemis: List[int],
    ) -> int:
        """
        Olasılıksal geçiş kuralına (rulet tekerleği) göre bir sonraki mağazayı seçer:
            çekicilik(i, j) = (τ_ij ^ α) * (η_ij ^ β)
        """
        adaylar = np.array(ziyaret_edilmemis, dtype=int)
        feromon_degerleri = self.feromon_matrisi[mevcut_dugum, adaylar] ** self.alpha
        sezgisel_degerleri = self.sezgisel_matris[mevcut_dugum, adaylar] ** self.beta
        cekicilik = feromon_degerleri * sezgisel_degerleri

        toplam_cekicilik = float(np.sum(cekicilik))
        if toplam_cekicilik <= 0.0 or not np.isfinite(toplam_cekicilik):
            # Sayısal taşma veya sıfır çekicilik durumunda eşit olasılıkla seç
            secilen_idx = int(self.rng.integers(0, len(adaylar)))
            return int(adaylar[secilen_idx])

        olasiliklar = cekicilik / toplam_cekicilik
        return int(self.rng.choice(adaylar, p=olasiliklar))

    def _karinca_turu_olustur(self, baslangic: int) -> Tuple[List[int], float]:
        """Tek bir karınca için tüm mağazaları kapsayan kapalı tur ve mesafesini üretir."""
        tur = [baslangic]
        ziyaret_edilmemis = [i for i in range(self.dugum_sayisi) if i != baslangic]

        mevcut = baslangic
        while ziyaret_edilmemis:
            sonraki = self._sonraki_dugum_sec(mevcut, ziyaret_edilmemis)
            tur.append(sonraki)
            ziyaret_edilmemis.remove(sonraki)
            mevcut = sonraki

        # Başlangıç noktasına dönüş (kapalı tur)
        tur.append(baslangic)

        # Kargo dağıtım merkezinden (baslangic_indeksi) başlayacak şekilde hizala
        tur = self._rotayi_baslangica_hizala(tur)
        uzunluk = tur_uzunlugu_hesapla(tur, self.mesafe_matrisi)
        return tur, uzunluk

    def _feromon_guncelle(
        self,
        karinca_turlari: List[Tuple[List[int], float]],
        global_en_iyi_rota: List[int],
        global_en_iyi_mesafe: float,
    ) -> None:
        """
        1. Buharlaşma: Tüm kenarlardaki feromon (1 - ρ) ile çarpılır.
        2. Bırakma: Her karınca geçtiği kenarlara Q / L_k kadar feromon ekler.
        3. Elitist Takviye: O ana kadarki en iyi rotaya ek feromon uygulanır.
        """
        # 1) Feromon buharlaşması
        self.feromon_matrisi *= 1.0 - self.buharlasma_orani

        # 2) Karıncaların bıraktığı yeni feromonlar
        for rota, mesafe in karinca_turlari:
            if mesafe <= 0.0:
                continue
            katki = self.q_sabiti / mesafe
            for adim in range(len(rota) - 1):
                u, v = rota[adim], rota[adim + 1]
                self.feromon_matrisi[u, v] += katki

        # 3) Elitist (en iyi tur) feromon takviyesi
        if self.elitist_agirlik > 0.0 and global_en_iyi_mesafe > 0.0:
            elit_katki = self.elitist_agirlik * (self.q_sabiti / global_en_iyi_mesafe)
            for adim in range(len(global_en_iyi_rota) - 1):
                u, v = global_en_iyi_rota[adim], global_en_iyi_rota[adim + 1]
                self.feromon_matrisi[u, v] += elit_katki

        # Sayısal kararlılık için alt sınır (feromonların tamamen sıfırlanmasını önler)
        np.clip(self.feromon_matrisi, 1e-6, None, out=self.feromon_matrisi)
        np.fill_diagonal(self.feromon_matrisi, 0.0)

    def calistir(self) -> ACOResult:
        """
        ACO algoritmasını belirlenen iterasyon sayısı boyunca çalıştırır
        ve en kısa rota ile yakınsama istatistiklerini döndürür.
        """
        baslangic_zamani = time.perf_counter()

        global_en_iyi_rota: List[int] = []
        global_en_iyi_mesafe = float("inf")
        en_iyi_iterasyon = 1

        en_iyi_mesafe_gecmisi: List[float] = []
        iterasyon_en_iyi_gecmisi: List[float] = []
        iterasyon_ortalama_gecmisi: List[float] = []

        for iterasyon in range(1, self.iterasyon_sayisi + 1):
            karinca_turlari: List[Tuple[List[int], float]] = []
            iterasyon_mesafeleri: List[float] = []

            for k in range(self.karinca_sayisi):
                # Çeşitliliği artırmak için karıncaları farklı düğümlerden başlatıyoruz
                # (kapalı tur hizalaması sayesinde çıktı her zaman kargo merkezinden başlar)
                baslangic_dugumu = (
                    self.baslangic_indeksi
                    if k == 0
                    else int(self.rng.integers(0, self.dugum_sayisi))
                )
                rota, mesafe = self._karinca_turu_olustur(baslangic_dugumu)
                karinca_turlari.append((rota, mesafe))
                iterasyon_mesafeleri.append(mesafe)

                if mesafe < global_en_iyi_mesafe:
                    global_en_iyi_mesafe = mesafe
                    global_en_iyi_rota = rota
                    en_iyi_iterasyon = iterasyon

            # İterasyon istatistiklerini kaydet
            iterasyon_en_iyi = float(np.min(iterasyon_mesafeleri))
            iterasyon_ortalama = float(np.mean(iterasyon_mesafeleri))

            en_iyi_mesafe_gecmisi.append(global_en_iyi_mesafe)
            iterasyon_en_iyi_gecmisi.append(iterasyon_en_iyi)
            iterasyon_ortalama_gecmisi.append(iterasyon_ortalama)

            # Feromon matrisini güncelle
            self._feromon_guncelle(
                karinca_turlari, global_en_iyi_rota, global_en_iyi_mesafe
            )

        calisma_suresi = time.perf_counter() - baslangic_zamani

        # Üretilen en iyi rotanın tüm mağazaları tam 1 kez ziyaret ettiğini doğrula
        if not rotayi_dogrula(
            global_en_iyi_rota, self.dugum_sayisi, self.baslangic_indeksi
        ):
            raise RuntimeError("ACO geçersiz bir tur üretti! Lütfen mesafe matrisini kontrol edin.")

        ilk_mesafe = iterasyon_en_iyi_gecmisi[0]
        iyilesme_yuzdesi = (
            ((ilk_mesafe - global_en_iyi_mesafe) / ilk_mesafe) * 100.0
            if ilk_mesafe > 0.0
            else 0.0
        )

        return ACOResult(
            en_iyi_rota=global_en_iyi_rota,
            en_iyi_mesafe=global_en_iyi_mesafe,
            ilk_iterasyon_mesafe=ilk_mesafe,
            iyilesme_yuzdesi=iyilesme_yuzdesi,
            en_iyi_mesafe_gecmisi=en_iyi_mesafe_gecmisi,
            iterasyon_en_iyi_gecmisi=iterasyon_en_iyi_gecmisi,
            iterasyon_ortalama_gecmisi=iterasyon_ortalama_gecmisi,
            en_iyi_iterasyon=en_iyi_iterasyon,
            calisma_suresi_sn=calisma_suresi,
            feromon_matrisi=self.feromon_matrisi.copy(),
        )
