"""
visual/plotting.py
==================
Rota haritası ve ACO yakınsama (iterasyon) grafiği oluşturma araçları.

Üretilen görseller:
1. İnteraktif Folium Haritası (Streamlit arayüzü için):
   - Başlangıç/bitiş kargo deposu ve 20 mağaza için numaralı işaretçiler
   - En kısa rota çizgisi, ok yönleri ve her durak için adres/mesafe popup bilgisi
2. İnteraktif Plotly Yakınsama Grafiği (Streamlit arayüzü için):
   - Global en iyi mesafe, iterasyon en iyisi ve karınca ortalaması eğrileri
3. Yüksek Çözünürlüklü Statik PNG Çıktıları (`figure/rota.png` ve `figure/convergence.png`):
   - Raporlama, Jupyter Notebook ve proje klasör şeması uyumluluğu için
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import folium
from folium.plugins import AntPath
import matplotlib

# Sunucusuz/headless ortamlarda hatasız çizim için Agg backend
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import plotly.graph_objects as go

from config import CONVERGENCE_FIGURE_PATH, DEFAULT_MAP_ZOOM, FIGURE_DIR, ROTA_FIGURE_PATH
from core.ant_algorithm import ACOResult


def create_folium_route_map(
    locations: Sequence[Dict[str, Any]],
    route_indices: Sequence[int],
    distance_matrix_km: np.ndarray,
    duration_matrix_min: Optional[np.ndarray] = None,
) -> folium.Map:
    """
    En kısa kargo rotasını etkileşimli Folium haritası üzerinde çizer.

    - Depo / başlangıç noktası kırmızı yıldız ikonu ile,
    - 20 mağaza ziyaret sırasına göre numaralandırılmış mavi dairesel etiketlerle,
    - Rota güzergahı hareketli yön çizgisi (AntPath) ve düz rota çizgisi ile gösterilir.
    """
    lats = [float(loc["lat"]) for loc in locations]
    lons = [float(loc["lon"]) for loc in locations]
    center = [float(np.mean(lats)), float(np.mean(lons))]

    fmap = folium.Map(
        location=center,
        zoom_start=DEFAULT_MAP_ZOOM,
        tiles="OpenStreetMap",
        control_scale=True,
    )

    # Rota koordinatları listesi
    route_coords = [
        [float(locations[idx]["lat"]), float(locations[idx]["lon"])]
        for idx in route_indices
    ]

    # Ana rota çizgisi + animasyonlu akış çizgisi (yön algısı için)
    AntPath(
        locations=route_coords,
        color="#1d4ed8",
        pulse_color="#60a5fa",
        weight=4,
        opacity=0.85,
        delay=900,
        dash_array=[10, 18],
        tooltip="Optimize Edilmiş En Kısa Kargo Rotası",
    ).add_to(fmap)

    # Her durak için adım mesafesini ve kümülatif mesafeyi hesaplayıp işaretçi ekle
    kumulatif_km = 0.0
    kumulatif_dk = 0.0

    for step, node_idx in enumerate(route_indices[:-1]):
        loc = locations[node_idx]
        if step > 0:
            prev_idx = route_indices[step - 1]
            adim_km = float(distance_matrix_km[prev_idx, node_idx])
            kumulatif_km += adim_km
            adim_dk = (
                float(duration_matrix_min[prev_idx, node_idx])
                if duration_matrix_min is not None
                else 0.0
            )
            kumulatif_dk += adim_dk
        else:
            adim_km = 0.0
            adim_dk = 0.0

        is_start = step == 0
        badge_bg = "#dc2626" if is_start else "#1e40af"
        badge_text = "D" if (is_start and loc.get("depo_mu")) else str(step)

        popup_html = (
            f"<div style='font-family: sans-serif; min-width: 220px;'>"
            f"<h4 style='margin:0 0 6px 0; color:{badge_bg};'>"
            f"{'🚩 Başlangıç / Bitiş' if is_start else f'📦 {step}. Durak'}: {loc['ad']}</h4>"
            f"<p style='margin:2px 0;'><b>Mahalle:</b> {loc.get('mahalle', '-')}</p>"
            f"<p style='margin:2px 0;'><b>Kategori:</b> {loc.get('kategori', '-')}</p>"
            f"<p style='margin:2px 0;'><b>Adres:</b> {loc.get('google_adres', loc['adres'])}</p>"
            f"<p style='margin:2px 0;'><b>Koordinat:</b> {loc['lat']:.5f}, {loc['lon']:.5f}</p>"
            + (
                f"<p style='margin:4px 0 0 0;'><b>Önceki Duraktan:</b> {adim_km:.2f} km"
                + (f" ({adim_dk:.1f} dk)" if duration_matrix_min is not None else "")
                + f"<br><b>Toplam Katedilen:</b> {kumulatif_km:.2f} km</p>"
                if not is_start
                else "<p style='margin:4px 0 0 0;'><i>Kargo aracı buradan çıkış yapar ve tüm mağazaları gezip buraya döner.</i></p>"
            )
            + "</div>"
        )

        # Numaralı dairesel işaretçi
        icon_html = (
            f"<div style='"
            f"background:{badge_bg}; color:white; font-weight:700; font-size:12px;"
            f"width:26px; height:26px; border-radius:50%; border:2px solid #ffffff;"
            f"box-shadow:0 2px 6px rgba(0,0,0,0.35); display:flex; align-items:center;"
            f"justify-content:center; font-family:sans-serif;'>{badge_text}</div>"
        )

        folium.Marker(
            location=[float(loc["lat"]), float(loc["lon"])],
            popup=folium.Popup(popup_html, max_width=320),
            tooltip=f"{'Başlangıç' if is_start else f'{step}. Durak'} — {loc['ad']}",
            icon=folium.DivIcon(
                html=icon_html,
                icon_size=(26, 26),
                icon_anchor=(13, 13),
            ),
        ).add_to(fmap)

    folium.LayerControl(collapsed=True).add_to(fmap)
    fmap.fit_bounds([[min(lats), min(lons)], [max(lats), max(lons)]], padding=(25, 25))
    return fmap


def create_plotly_convergence_chart(aco_result: ACOResult) -> go.Figure:
    """
    İterasyonlara göre en kısa mesafe (yakınsama) grafiğini Plotly ile oluşturur.
    Global en iyi mesafe, iterasyon en iyisi ve karınca ortalamasını gösterir.
    """
    iterasyonlar = list(range(1, len(aco_result.en_iyi_mesafe_gecmisi) + 1))

    fig = go.Figure()

    # İterasyon ortalama mesafesi (koloninin genel öğrenme eğilimi)
    fig.add_trace(
        go.Scatter(
            x=iterasyonlar,
            y=aco_result.iterasyon_ortalama_gecmisi,
            mode="lines",
            name="İterasyon Ortalaması (km)",
            line=dict(color="#94a3b8", width=1.6, dash="dot"),
            hovertemplate="İterasyon %{x}<br>Ortalama: %{y:.2f} km<extra></extra>",
        )
    )

    # İterasyonun kendi en iyi karıncası
    fig.add_trace(
        go.Scatter(
            x=iterasyonlar,
            y=aco_result.iterasyon_en_iyi_gecmisi,
            mode="lines",
            name="İterasyon En İyisi (km)",
            line=dict(color="#60a5fa", width=1.8),
            opacity=0.65,
            hovertemplate="İterasyon %{x}<br>İterasyon En İyisi: %{y:.2f} km<extra></extra>",
        )
    )

    # Global en iyi mesafe (ana yakınsama eğrisi)
    fig.add_trace(
        go.Scatter(
            x=iterasyonlar,
            y=aco_result.en_iyi_mesafe_gecmisi,
            mode="lines+markers",
            name="Global En Kısa Mesafe (km)",
            line=dict(color="#1d4ed8", width=3),
            marker=dict(size=4),
            hovertemplate="İterasyon %{x}<br><b>En Kısa Mesafe: %{y:.2f} km</b><extra></extra>",
        )
    )

    # En iyi değerin yakalandığı noktayı işaretle
    fig.add_trace(
        go.Scatter(
            x=[aco_result.en_iyi_iterasyon],
            y=[aco_result.en_iyi_mesafe],
            mode="markers+text",
            name=f"En İyi Çözüm (İter. {aco_result.en_iyi_iterasyon})",
            marker=dict(color="#dc2626", size=11, symbol="star"),
            text=[f" {aco_result.en_iyi_mesafe:.2f} km"],
            textposition="top right",
            hovertemplate=(
                f"En İyi İterasyon: {aco_result.en_iyi_iterasyon}<br>"
                f"Mesafe: {aco_result.en_iyi_mesafe:.2f} km<extra></extra>"
            ),
        )
    )

    fig.update_layout(
        title=dict(
            text="ACO Yakınsama Grafiği — İterasyonlara Göre En Kısa Mesafe",
            font=dict(size=16),
        ),
        xaxis_title="İterasyon Sayısı",
        yaxis_title="Toplam Rota Mesafesi (km)",
        hovermode="x unified",
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=40, r=25, t=65, b=45),
        height=420,
    )
    return fig


def save_static_route_plot(
    locations: Sequence[Dict[str, Any]],
    route_indices: Sequence[int],
    total_distance_km: float,
    source_label: str,
    output_path: Path = ROTA_FIGURE_PATH,
) -> Path:
    """
    En kısa rotayı coğrafi koordinat ekseninde (Boylam x Enlem) yüksek çözünürlüklü
    PNG grafiği olarak `figure/rota.png` yoluna kaydeder.
    """
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(11, 7.5), dpi=160)
    fig.patch.set_facecolor("#ffffff")
    ax.set_facecolor("#f8fafc")

    route_lons = [float(locations[i]["lon"]) for i in route_indices]
    route_lats = [float(locations[i]["lat"]) for i in route_indices]

    # Rota çizgisi ve yön okları
    ax.plot(
        route_lons,
        route_lats,
        color="#1d4ed8",
        linewidth=2.3,
        alpha=0.85,
        zorder=2,
        label="Optimize Edilmiş Kargo Rotası",
    )

    for step in range(len(route_indices) - 1):
        x1, y1 = route_lons[step], route_lats[step]
        x2, y2 = route_lons[step + 1], route_lats[step + 1]
        ax.annotate(
            "",
            xy=(x1 + 0.58 * (x2 - x1), y1 + 0.58 * (y2 - y1)),
            xytext=(x1 + 0.42 * (x2 - x1), y1 + 0.42 * (y2 - y1)),
            arrowprops=dict(arrowstyle="->", color="#1e3a8a", lw=1.4),
            zorder=3,
        )

    # Yoğun bölgelerde etiket çakışmasını önlemek için özel kaydırma (dx, dy) tablosu
    custom_offsets = {
        "Kargo Merkezi (Depo)": (7, 6),
        "Etiler": (-10, 9),
        "Yüksekalan": (8, -11),
        "MarkAntalya": (-65, 8),
        "Kapalı Yol": (7, -11),
        "Güllük Cd.": (-35, 9),
        "Varlık": (-38, 8),
        "Bahçelievler": (-10, -14),
        "Meltem": (7, 7),
        "Kaleiçi": (8, -4),
        "Işıklar Cd.": (8, -4),
        "Yeşilbahçe": (-68, -4),
        "Kırcami": (8, -4),
        "Şirinyalı": (-55, -10),
        "Laura AVM": (8, 7),
        "Shemall": (-54, -12),
        "TerraCity": (-55, 8),
        "Çağlayan": (8, -10),
        "Güzeloba": (-28, 9),
        "Meydankavağı": (8, 4),
        "Kızıltoprak": (8, 5),
    }

    # Noktalar ve etiketler
    for step, idx in enumerate(route_indices[:-1]):
        loc = locations[idx]
        lon, lat = float(loc["lon"]), float(loc["lat"])
        kisa_ad = loc.get("kisa_ad", loc["ad"])
        dx, dy = custom_offsets.get(kisa_ad, (6, 6))

        if step == 0:
            ax.scatter(
                lon,
                lat,
                c="#dc2626",
                s=210,
                marker="*",
                edgecolors="white",
                linewidths=1.2,
                zorder=5,
                label="Başlangıç / Bitiş (Kargo Merkezi)",
            )
            label_text = f"0. {kisa_ad}"
        else:
            ax.scatter(
                lon,
                lat,
                c="#2563eb",
                s=95,
                edgecolors="white",
                linewidths=1.2,
                zorder=4,
            )
            label_text = f"{step}. {kisa_ad}"

        ax.annotate(
            label_text,
            xy=(lon, lat),
            xytext=(dx, dy),
            textcoords="offset points",
            fontsize=8.2,
            fontweight="bold" if step == 0 else "normal",
            color="#0f172a",
            bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#cbd5e1", alpha=0.9),
            zorder=6,
        )

    ax.set_title(
        f"Antalya Muratpaşa Kargo Rota Optimizasyonu (ACO)\n"
        f"Toplam En Kısa Mesafe: {total_distance_km:.2f} km  |  Kaynak: {source_label}",
        fontsize=12.5,
        fontweight="bold",
        pad=12,
        color="#0f172a",
    )
    ax.set_xlabel("Boylam (Longitude)", fontsize=10)
    ax.set_ylabel("Enlem (Latitude)", fontsize=10)
    ax.grid(True, linestyle="--", alpha=0.45, color="#94a3b8")
    ax.legend(loc="best", frameon=True, facecolor="white", edgecolor="#cbd5e1")

    plt.tight_layout()
    fig.savefig(output_path, dpi=160)
    plt.close(fig)
    return output_path


def save_static_convergence_plot(
    aco_result: ACOResult,
    output_path: Path = CONVERGENCE_FIGURE_PATH,
) -> Path:
    """
    İterasyonlara göre mesafe yakınsama grafiğini `figure/convergence.png` olarak kaydeder.
    """
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)

    iterasyonlar = list(range(1, len(aco_result.en_iyi_mesafe_gecmisi) + 1))

    fig, ax = plt.subplots(figsize=(10, 5.5), dpi=160)
    fig.patch.set_facecolor("#ffffff")
    ax.set_facecolor("#f8fafc")

    ax.plot(
        iterasyonlar,
        aco_result.iterasyon_ortalama_gecmisi,
        color="#94a3b8",
        linestyle=":",
        linewidth=1.6,
        label="İterasyon Ortalaması (km)",
    )
    ax.plot(
        iterasyonlar,
        aco_result.iterasyon_en_iyi_gecmisi,
        color="#60a5fa",
        linewidth=1.5,
        alpha=0.7,
        label="İterasyon En İyisi (km)",
    )
    ax.plot(
        iterasyonlar,
        aco_result.en_iyi_mesafe_gecmisi,
        color="#1d4ed8",
        linewidth=2.6,
        label="Global En Kısa Mesafe (km)",
    )
    ax.scatter(
        [aco_result.en_iyi_iterasyon],
        [aco_result.en_iyi_mesafe],
        color="#dc2626",
        s=120,
        marker="*",
        zorder=5,
        label=f"En İyi Çözüm ({aco_result.en_iyi_mesafe:.2f} km @ İter. {aco_result.en_iyi_iterasyon})",
    )

    ax.set_title(
        "Karınca Kolonisi Algoritması (ACO) Yakınsama Grafiği",
        fontsize=13,
        fontweight="bold",
        pad=12,
        color="#0f172a",
    )
    ax.set_xlabel("İterasyon Sayısı", fontsize=10.5)
    ax.set_ylabel("Toplam Mesafe (km)", fontsize=10.5)
    ax.grid(True, linestyle="--", alpha=0.45, color="#94a3b8")
    ax.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#cbd5e1")

    plt.tight_layout()
    fig.savefig(output_path, dpi=160)
    plt.close(fig)
    return output_path
