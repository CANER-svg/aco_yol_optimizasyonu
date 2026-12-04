"""
main.py
=======
Senaryo 4 — Antalya / Muratpaşa Kargo Rota Optimizasyonu (Streamlit Arayüzü)

Çalıştırmak için:
    streamlit run main.py
"""

from __future__ import annotations

import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from config import (
    ACO_PARAM_BOUNDS,
    CONVERGENCE_FIGURE_PATH,
    DEFAULT_ACO_PARAMS,
    ROTA_FIGURE_PATH,
    SCENARIO_DESCRIPTION,
    SCENARIO_TITLE,
)
from core.ant_algorithm import AntColonyOptimizer, tur_uzunlugu_hesapla
from core.matrix_utils import (
    geocode_locations_with_google_maps,
    get_distance_matrix,
    get_google_maps_api_key,
)
from data.coordinates import get_locations
from visual.plotting import (
    create_folium_route_map,
    create_plotly_convergence_chart,
    save_static_convergence_plot,
    save_static_route_plot,
)

# ---------------------------------------------------------------------------
# Sayfa Yapılandırması ve Estetik Stil
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Muratpaşa Kargo Rota Optimizasyonu | ACO",
    page_icon="🚚",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .main-header {
            background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 60%, #2563eb 100%);
            padding: 1.4rem 1.8rem;
            border-radius: 14px;
            color: #ffffff;
            margin-bottom: 1.2rem;
            box-shadow: 0 6px 20px rgba(15, 23, 42, 0.14);
        }
        .main-header h1 {
            margin: 0;
            font-size: 1.65rem;
            font-weight: 700;
            color: #ffffff;
        }
        .main-header p {
            margin: 0.45rem 0 0 0;
            font-size: 0.95rem;
            color: #dbeafe;
            line-height: 1.45;
        }
        .status-badge {
            display: inline-block;
            padding: 0.25rem 0.65rem;
            border-radius: 999px;
            font-size: 0.8rem;
            font-weight: 600;
            margin-top: 0.55rem;
            background: rgba(255, 255, 255, 0.16);
            color: #ffffff;
        }
        div[data-testid="stMetric"] {
            background-color: var(--secondary-background-color);
            border: 1px solid rgba(128, 128, 128, 0.25);
            padding: 0.9rem 1rem;
            border-radius: 12px;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


def _format_duration(total_minutes: float) -> str:
    """Toplam dakikayı okunabilir 'X sa Y dk' veya 'Y dk' biçimine çevirir."""
    dakika = int(round(total_minutes))
    if dakika < 60:
        return f"{dakika} dk"
    saat, kalan = divmod(dakika, 60)
    return f"{saat} sa {kalan} dk"


def _build_route_dataframe(locations, route_indices, dist_matrix, dur_matrix) -> pd.DataFrame:
    """Adım adım teslimat rotası tablosu oluşturur."""
    rows = []
    kumulatif_km = 0.0
    kumulatif_dk = 0.0

    for step in range(len(route_indices) - 1):
        u = route_indices[step]
        v = route_indices[step + 1]
        adim_km = float(dist_matrix[u, v])
        adim_dk = float(dur_matrix[u, v])
        kumulatif_km += adim_km
        kumulatif_dk += adim_dk

        rows.append(
            {
                "Adım": step + 1,
                "Çıkış Noktası": locations[u]["ad"],
                "Varış Noktası": locations[v]["ad"],
                "Varış Mahallesi": locations[v]["mahalle"],
                "Adım Mesafesi (km)": round(adim_km, 2),
                "Tahmini Süre (dk)": round(adim_dk, 1),
                "Kümülatif Mesafe (km)": round(kumulatif_km, 2),
                "Kümülatif Süre (dk)": round(kumulatif_dk, 1),
            }
        )

    return pd.DataFrame(rows)


def main() -> None:
    api_key = get_google_maps_api_key()
    api_mevcut = api_key is not None

    # -----------------------------------------------------------------------
    # Üst Başlık (Hero Banner)
    # -----------------------------------------------------------------------
    st.markdown(
        f"""
        <div class="main-header">
            <h1>🚚 {SCENARIO_TITLE}</h1>
            <p>{SCENARIO_DESCRIPTION}</p>
            <span class="status-badge">
                {'🟢 Google Maps API Anahtarı Algılandı' if api_mevcut else '🟡 Google Maps API Anahtarı Girilmedi (Haversine Yedek Modu Aktif)'}
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # -----------------------------------------------------------------------
    # Yan Menü (Sidebar) — Dinamik ACO ve Veri Parametreleri
    # -----------------------------------------------------------------------
    with st.sidebar:
        st.header("⚙️ Algoritma ve Veri Ayarları")

        st.subheader("📍 Senaryo & Mesafe Kaynağı")
        depo_dahil = st.checkbox(
            "Kargo Dağıtım Merkezi Dahil (1 Depo + 20 Mağaza)",
            value=True,
            help=(
                "İşaretliyse rota Yenigün Kargo Merkezi'nden başlar, 20 mağazayı gezer "
                "ve tekrar merkeze döner. İşaret kaldırılırsa yalnızca 20 mağaza arasında tur atılır."
            ),
        )

        mesafe_kaynagi = st.radio(
            "Mesafe Hesaplama Yöntemi",
            options=["Google Maps API (Driving Distance)", "Haversine (Kuş Uçuşu)"],
            index=0 if api_mevcut else 1,
            help=(
                "Google Maps API seçeneği gerçek karayolu sürüş mesafelerini kullanır. "
                "API anahtarı yoksa sistem otomatik olarak Haversine yedeğine geçer."
            ),
        )
        prefer_google_maps = mesafe_kaynagi.startswith("Google Maps")

        if api_mevcut:
            st.success("API anahtarı güvenli dosyadan (.env / secrets.toml) okundu.")
            geocode_guncelle = st.checkbox(
                "Koordinatları Google Geocoding API ile Doğrula",
                value=False,
                help="İşaretlenirse mağaza adresleri Google Maps Geocoding API ile canlı sorgulanır.",
            )
        else:
            geocode_guncelle = False
            st.info(
                "Gerçek karayolu (Driving Distance) verisi için `.env` veya "
                "`.streamlit/secrets.toml` dosyasına `GOOGLE_MAPS_API_KEY` ekleyebilirsiniz."
            )

        st.divider()
        st.subheader("🐜 ACO Parametreleri")

        karinca_sayisi = st.slider(
            "Karınca Sayısı (m)",
            min_value=ACO_PARAM_BOUNDS["karinca_sayisi"]["min"],
            max_value=ACO_PARAM_BOUNDS["karinca_sayisi"]["max"],
            value=DEFAULT_ACO_PARAMS["karinca_sayisi"],
            step=ACO_PARAM_BOUNDS["karinca_sayisi"]["step"],
            help="Her iterasyonda çözüm üreten karınca sayısı.",
        )

        iterasyon_sayisi = st.slider(
            "İterasyon Sayısı",
            min_value=ACO_PARAM_BOUNDS["iterasyon_sayisi"]["min"],
            max_value=ACO_PARAM_BOUNDS["iterasyon_sayisi"]["max"],
            value=DEFAULT_ACO_PARAMS["iterasyon_sayisi"],
            step=ACO_PARAM_BOUNDS["iterasyon_sayisi"]["step"],
            help="Algoritmanın kaç döngü boyunca en iyi rotayı arayacağı.",
        )

        alpha = st.slider(
            "Alpha (α) — Feromon Önemi",
            min_value=ACO_PARAM_BOUNDS["alpha"]["min"],
            max_value=ACO_PARAM_BOUNDS["alpha"]["max"],
            value=DEFAULT_ACO_PARAMS["alpha"],
            step=ACO_PARAM_BOUNDS["alpha"]["step"],
            help="Yüksek α, karıncaların mevcut feromon izlerini daha çok takip etmesini sağlar.",
        )

        beta = st.slider(
            "Beta (β) — Mesafe (Sezgisel) Önemi",
            min_value=ACO_PARAM_BOUNDS["beta"]["min"],
            max_value=ACO_PARAM_BOUNDS["beta"]["max"],
            value=DEFAULT_ACO_PARAMS["beta"],
            step=ACO_PARAM_BOUNDS["beta"]["step"],
            help="Yüksek β, karıncaların daha yakın mağazaları seçme eğilimini artırır.",
        )

        buharlasma_orani = st.slider(
            "Buharlaşma Oranı (ρ)",
            min_value=ACO_PARAM_BOUNDS["buharlasma_orani"]["min"],
            max_value=ACO_PARAM_BOUNDS["buharlasma_orani"]["max"],
            value=DEFAULT_ACO_PARAMS["buharlasma_orani"],
            step=ACO_PARAM_BOUNDS["buharlasma_orani"]["step"],
            help="Her iterasyon sonunda eski feromon izlerinin ne kadarının buharlaşacağı.",
        )

        with st.expander("Gelişmiş Ayarlar (Q, Elitist, Seed)"):
            q_sabiti = st.slider(
                "Feromon Sabiti (Q)",
                min_value=ACO_PARAM_BOUNDS["q_sabiti"]["min"],
                max_value=ACO_PARAM_BOUNDS["q_sabiti"]["max"],
                value=DEFAULT_ACO_PARAMS["q_sabiti"],
                step=ACO_PARAM_BOUNDS["q_sabiti"]["step"],
            )
            elitist_agirlik = st.slider(
                "Elitist Takviye Katsayısı",
                min_value=0.0,
                max_value=5.0,
                value=DEFAULT_ACO_PARAMS["elitist_agirlik"],
                step=0.5,
            )
            seed = st.number_input(
                "Rastgelelik Tohumu (Seed)",
                min_value=0,
                max_value=99999,
                value=DEFAULT_ACO_PARAMS["seed"],
                step=1,
            )

        calistir_butonu = st.button(
            "🚀 Rotayı Optimize Et (ACO Başlat)",
            type="primary",
            width="stretch",
        )

    # -----------------------------------------------------------------------
    # Lokasyonları Yükle
    # -----------------------------------------------------------------------
    locations = get_locations(depo_dahil=depo_dahil)

    # İlk açılışta veya butona basıldığında algoritmayı çalıştır
    ilk_calistirma = "aco_state" not in st.session_state
    if calistir_butonu or ilk_calistirma:
        with st.spinner("Mesafe matrisi hazırlanıyor ve Karınca Kolonisi algoritması çalışıyor..."):
            geocode_status = None
            if geocode_guncelle and api_mevcut:
                locations, geocode_status = geocode_locations_with_google_maps(
                    locations, api_key=api_key, use_cache=True
                )

            matrix_bundle = get_distance_matrix(
                locations=locations,
                prefer_google_maps=prefer_google_maps,
                api_key=api_key,
                use_cache=True,
            )

            aco = AntColonyOptimizer(
                mesafe_matrisi=matrix_bundle.distance_matrix_km,
                karinca_sayisi=karinca_sayisi,
                iterasyon_sayisi=iterasyon_sayisi,
                alpha=alpha,
                beta=beta,
                buharlasma_orani=buharlasma_orani,
                q_sabiti=q_sabiti,
                elitist_agirlik=elitist_agirlik,
                baslangic_indeksi=0,
                seed=int(seed),
            )
            aco_result = aco.calistir()

            toplam_sure_dk = tur_uzunlugu_hesapla(
                aco_result.en_iyi_rota, matrix_bundle.duration_matrix_min
            )

            # figure/rota.png ve figure/convergence.png dosyalarını güncelle
            save_static_route_plot(
                locations=locations,
                route_indices=aco_result.en_iyi_rota,
                total_distance_km=aco_result.en_iyi_mesafe,
                source_label=matrix_bundle.source_label,
                output_path=ROTA_FIGURE_PATH,
            )
            save_static_convergence_plot(
                aco_result=aco_result,
                output_path=CONVERGENCE_FIGURE_PATH,
            )

            st.session_state["aco_state"] = {
                "locations": locations,
                "matrix_bundle": matrix_bundle,
                "aco_result": aco_result,
                "toplam_sure_dk": toplam_sure_dk,
                "geocode_status": geocode_status,
                "params": {
                    "karinca_sayisi": karinca_sayisi,
                    "iterasyon_sayisi": iterasyon_sayisi,
                    "alpha": alpha,
                    "beta": beta,
                    "buharlasma_orani": buharlasma_orani,
                },
            }

    state = st.session_state["aco_state"]
    active_locations = state["locations"]
    matrix_bundle = state["matrix_bundle"]
    aco_result = state["aco_result"]
    toplam_sure_dk = state["toplam_sure_dk"]

    if state.get("geocode_status"):
        st.info(state["geocode_status"])
    if matrix_bundle.warning_message:
        st.warning(matrix_bundle.warning_message)

    # -----------------------------------------------------------------------
    # Özet Performans Kartları (KPI Metrikleri)
    # -----------------------------------------------------------------------
    col1, col2, col3, col4 = st.columns(4)
    col1.metric(
        label="📏 En Kısa Toplam Mesafe",
        value=f"{aco_result.en_iyi_mesafe:.2f} km",
        delta=f"-{aco_result.iyilesme_yuzdesi:.1f}% (1. iterasyona göre)",
        delta_color="normal",
    )
    col2.metric(
        label="⏱️ Tahmini Sürüş Süresi",
        value=_format_duration(toplam_sure_dk),
        delta=f"{len(active_locations)} nokta (kapalı tur)",
        delta_color="off",
    )
    col3.metric(
        label="🏆 En İyi İterasyon",
        value=f"#{aco_result.en_iyi_iterasyon} / {len(aco_result.en_iyi_mesafe_gecmisi)}",
        delta=f"Başlangıç: {aco_result.ilk_iterasyon_mesafe:.2f} km",
        delta_color="off",
    )
    col4.metric(
        label="⚡ Çalışma Süresi",
        value=f"{aco_result.calisma_suresi_sn:.3f} sn",
        delta=matrix_bundle.source_label.split("(")[0].strip(),
        delta_color="off",
    )

    st.caption(
        f"**Veri Kaynağı:** {matrix_bundle.source_label}  |  "
        f"**Parametreler:** m={state['params']['karinca_sayisi']}, "
        f"iter={state['params']['iterasyon_sayisi']}, "
        f"α={state['params']['alpha']}, β={state['params']['beta']}, "
        f"ρ={state['params']['buharlasma_orani']}"
    )

    # -----------------------------------------------------------------------
    # Ana Sekmeler
    # -----------------------------------------------------------------------
    tab_harita, tab_grafik, tab_rota, tab_matris = st.tabs(
        [
            "🗺️ En Kısa Rota Haritası",
            "📈 İterasyon Yakınsama Grafiği",
            "📋 Mağazalar & Teslimat Sırası",
            "🧮 Mesafe Matrisi",
        ]
    )

    # Sekme 1: Harita Üzerinde En Kısa Yol
    with tab_harita:
        st.subheader("Antalya / Muratpaşa Optimize Kargo Rotası")
        st.caption(
            "Kırmızı 'D' işareti başlangıç/bitiş kargo dağıtım merkezini, mavi numaralı işaretler "
            "20 mağazanın ziyaret sırasını gösterir. Detaylar için duraklara tıklayabilirsiniz."
        )
        folium_map = create_folium_route_map(
            locations=active_locations,
            route_indices=aco_result.en_iyi_rota,
            distance_matrix_km=matrix_bundle.distance_matrix_km,
            duration_matrix_min=matrix_bundle.duration_matrix_min,
        )
        st_folium(folium_map, width=None, height=540, returned_objects=[])

        with st.expander("🖼️ Statik Rota Grafiğini Görüntüle / İndir (figure/rota.png)"):
            if ROTA_FIGURE_PATH.exists():
                st.image(str(ROTA_FIGURE_PATH), width="stretch")
                st.download_button(
                    label="⬇️ rota.png İndir",
                    data=ROTA_FIGURE_PATH.read_bytes(),
                    file_name="rota.png",
                    mime="image/png",
                )

    # Sekme 2: İterasyonlara Göre Mesafe Yakınsama Grafiği
    with tab_grafik:
        st.subheader("İterasyonlara Göre En Kısa Mesafe Değişimi")
        fig_conv = create_plotly_convergence_chart(aco_result)
        st.plotly_chart(fig_conv, width="stretch")

        c_left, c_right = st.columns(2)
        with c_left:
            st.markdown(
                f"""
                **Yakınsama Özeti:**
                - **1. İterasyon En İyi Mesafe:** `{aco_result.ilk_iterasyon_mesafe:.2f} km`
                - **Nihai En Kısa Mesafe:** `{aco_result.en_iyi_mesafe:.2f} km`
                - **Sağlanan İyileşme:** `%{aco_result.iyilesme_yuzdesi:.2f}`
                - **En İyi Çözüm İterasyonu:** `{aco_result.en_iyi_iterasyon}`
                """
            )
        with c_right:
            if CONVERGENCE_FIGURE_PATH.exists():
                st.download_button(
                    label="⬇️ convergence.png İndir",
                    data=CONVERGENCE_FIGURE_PATH.read_bytes(),
                    file_name="convergence.png",
                    mime="image/png",
                )

    # Sekme 3: Mağaza Listesi ve Adım Adım Teslimat Sırası
    with tab_rota:
        st.subheader("📦 Adım Adım Kargo Teslimat Sırası")
        route_df = _build_route_dataframe(
            active_locations,
            aco_result.en_iyi_rota,
            matrix_bundle.distance_matrix_km,
            matrix_bundle.duration_matrix_min,
        )
        st.dataframe(route_df, width="stretch", hide_index=True)

        csv_bytes = route_df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="⬇️ Rota Planını CSV Olarak İndir",
            data=csv_bytes,
            file_name="muratpasa_kargo_rotasi.csv",
            mime="text/csv",
        )

        st.divider()
        st.subheader("🏪 Muratpaşa Lokasyon ve Mağaza Listesi")
        loc_df = pd.DataFrame(
            [
                {
                    "No": i,
                    "Lokasyon Adı": loc["ad"],
                    "Mahalle": loc["mahalle"],
                    "Kategori": loc["kategori"],
                    "Adres": loc.get("google_adres", loc["adres"]),
                    "Enlem (Lat)": round(float(loc["lat"]), 6),
                    "Boylam (Lon)": round(float(loc["lon"]), 6),
                }
                for i, loc in enumerate(active_locations)
            ]
        )
        st.dataframe(loc_df, width="stretch", hide_index=True)

    # Sekme 4: Mesafe Matrisi İnceleme
    with tab_matris:
        st.subheader("🧮 Lokasyonlar Arası Mesafe Matrisi (km)")
        st.caption(
            f"Aşağıdaki {len(active_locations)}×{len(active_locations)} matris, "
            f"**{matrix_bundle.source_label}** kaynağından üretilmiştir."
        )
        kisa_adlar = [loc.get("kisa_ad", loc["ad"]) for loc in active_locations]
        matris_df = pd.DataFrame(
            matrix_bundle.distance_matrix_km.round(2),
            index=kisa_adlar,
            columns=kisa_adlar,
        )
        st.dataframe(matris_df, width="stretch")


if __name__ == "__main__":
    main()
