# 🚚 Karınca Kolonisi Algoritması (ACO) ile Yol Optimizasyonu — Senaryo 4

> **Öğrenci:** Caner Dağcı  
> **Okul Numarası:** 2412729014 (Son Hane: `4` → **Senaryo 4**)  
> **GitHub Deposu:** https://github.com/CANER-svg/aco_yol_optimizasyonu

---

## 1. Proje Amacı ve Senaryo Tanımı

**Senaryo 4:**  
*"Antalya’nın Muratpaşa ilçesindeki bir kargo firması 20 farklı mağazaya günde 1 kez uğramak zorundadır. En kısa rotayı seçiniz."*

Bu projede, Antalya'nın **Muratpaşa** ilçesinde yer alan **1 Kargo Dağıtım Merkezi (Yenigün)** ve **20 farklı gerçek mağaza** için en kısa dağıtım turu (Gezgin Satıcı Problemi — TSP), **Google Maps API** (Geocoding + Driving Distance Matrix) ve Python ile sıfırdan geliştirilen **Karınca Kolonisi Algoritması (Ant Colony Optimization — ACO)** kullanılarak optimize edilmekte ve **Streamlit** tabanlı etkileşimli bir web arayüzü ile görselleştirilmektedir.

---

## 2. Proje Klasör Yapısı

```text
aco_yol_optimizasyonu/
├── main.py                      # Streamlit ana uygulama arayüzü
├── config.py                    # ACO varsayılan parametreleri ve proje sabitleri
├── requirements.txt             # Gerekli Python kütüphaneleri
├── aco_yol_optimizasyonu.ipynb  # Adım adım açıklamalı teslim Jupyter Notebook'u
├── README.md                    # Proje tanıtımı, kurulum ve kullanım rehberi
├── .gitignore                   # .env, .streamlit/secrets.toml ve figure/ koruması
├── .env.example                 # Ortam değişkeni örnek şablonu
├── data/
│   └── coordinates.py           # Muratpaşa Kargo Merkezi + 20 gerçek mağaza verisi
├── core/
│   ├── haversine.py             # Kuş uçuşu (Haversine) mesafe hesaplayıcısı
│   ├── matrix_utils.py          # Google Maps API (Geocoding & Driving Distance) yönetimi
│   └── ant_algorithm.py         # Karınca Kolonisi Algoritması (ACO) implementasyonu
├── visual/
│   └── plotting.py              # Folium harita, Plotly yakınsama ve statik PNG çıktıları
├── .streamlit/
│   └── secrets.toml.example     # Streamlit gizli anahtar örnek şablonu
└── figure/                      # (.gitignore içinde — yerelde otomatik üretilir)
    ├── rota.png                 # En kısa rota grafiği
    └── convergence.png          # İterasyonlara göre mesafe yakınsama grafiği
```

---

## 3. Karınca Kolonisi Algoritması (ACO) Çalışma Mantığı

Algoritma `core/ant_algorithm.py` dosyasında sıfırdan ve modüler olarak kodlanmıştır:

1. **Sezgisel Bilgi (Görünürlük):** Her iki nokta arasındaki çekicilik mesafenin tersi olarak tanımlanır:
   $$\eta_{ij} = \frac{1}{d_{ij}}$$
2. **Olasılıksal Geçiş Kuralı:** $i$ noktasındaki bir $k$ karıncasının henüz ziyaret etmediği $j$ mağazasına gitme olasılığı:
   $$P_{ij}^{k} = \frac{[\tau_{ij}]^{\alpha} \cdot [\eta_{ij}]^{\beta}}{\sum_{l \in N_i^k} [\tau_{il}]^{\alpha} \cdot [\eta_{il}]^{\beta}}$$
3. **Feromon Buharlaşması ve Güncellemesi:** Her iterasyon sonunda eski izler $\rho$ oranında buharlaşır, karıncalar tur uzunluklarıyla ters orantılı feromon bırakır ve en iyi rota elitist takviye ile güçlendirilir:
   $$\tau_{ij} \leftarrow (1 - \rho)\,\tau_{ij} + \sum_{k=1}^{m} \Delta \tau_{ij}^{k}, \qquad \Delta \tau_{ij}^{k} = \frac{Q}{L_k}$$

### Ayarlanabilir Parametreler (`config.py` ve Streamlit Arayüzü)
| Parametre | Sembol | Varsayılan | Açıklama |
| :--- | :---: | :---: | :--- |
| Karınca Sayısı | $m$ | `35` | Her iterasyonda rota üreten karınca sayısı |
| İterasyon Sayısı | $T$ | `100` | Optimizasyon döngüsü sayısı |
| Feromon Önemi | $\alpha$ | `1.0` | Geçmiş feromon izlerine verilen ağırlık |
| Mesafe Önemi | $\beta$ | `2.5` | Yakın mağazaları tercih etme ağırlığı |
| Buharlaşma Oranı | $\rho$ | `0.4` | Eski feromonların silinme hızı ($0 < \rho < 1$) |
| Feromon Sabiti | $Q$ | `100.0` | Bırakılan feromon ölçekleme sabiti |

---

## 4. Kurulum

### 4.1. Repoyu Klonlayın veya Proje Klasörüne Geçin
```bash
git clone https://github.com/CANER-svg/aco_yol_optimizasyonu.git
cd aco_yol_optimizasyonu
```

### 4.2. Sanal Ortam Oluşturun ve Bağımlılıkları Yükleyin
```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

---

## 5. Google Maps API Anahtarı Ayarlama ve Güvenlik

Projede gerçek karayolu sürüş mesafelerini (`mode="driving"`) çekmek için **Google Maps API** kullanılır.

1. [Google Cloud Console](https://console.cloud.google.com/) üzerinden bir proje oluşturun.
2. **APIs & Services → Library** bölümünden şu iki API'yi etkinleştirin:
   - **Routes API** (gerçek sürüş mesafesi ve süresi matrisi — `computeRouteMatrix`)
   - **Geocoding API** (adreslerden koordinat doğrulama — isteğe bağlı)
3. Oluşturduğunuz API anahtarını aşağıdaki iki yöntemden **birine** kaydedin:

**Yöntem 1 — `.env` dosyası:**
```bash
cp .env.example .env
# .env içine kendi anahtarınızı yazın:
# GOOGLE_MAPS_API_KEY=AIzaSy...
```

**Yöntem 2 — `.streamlit/secrets.toml` dosyası:**
```bash
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# .streamlit/secrets.toml içine kendi anahtarınızı yazın:
# GOOGLE_MAPS_API_KEY = "AIzaSy..."
```

> **Güvenlik Uyarısı:** `.env`, `.streamlit/secrets.toml` ve `figure/` klasörü `.gitignore` dosyasında tanımlıdır. Gerçek API anahtarınızı **kesinlikle** GitHub'a push etmeyiniz.  
> **Yedek Mod:** API anahtarı girilmediğinde uygulama çökmeden otomatik olarak Haversine (kuş uçuşu) mesafe matrisi ile çalışmaya devam eder.

---

## 6. Çalıştırma

### Streamlit Web Uygulaması
```bash
streamlit run main.py
```
Açılan arayüzden:
- Muratpaşa'daki 20 mağazayı ve adres/koordinat bilgilerini inceleyebilir,
- Sol menüden $\alpha$, $\beta$, $\rho$, karınca sayısı ve iterasyon sayısını değiştirebilir,
- **Google Maps API (Driving Distance)** veya **Haversine** yöntemini seçebilir,
- En kısa rotayı interaktif harita üzerinde ve iterasyon yakınsama grafiğinde görüntüleyebilir,
- Rota planını CSV, grafikleri PNG (`figure/rota.png`, `figure/convergence.png`) olarak indirebilirsiniz.

### Jupyter Notebook
```bash
jupyter notebook aco_yol_optimizasyonu.ipynb
```

---

## 7. Özellik Özeti (Değerlendirme Kriterleri Eşleşmesi)

- **Veri Hazırlığı ve API (20 Puan):** Muratpaşa'da 1 Kargo Merkezi + 20 gerçek mağaza; Google Maps Geocoding & Distance Matrix (`driving`, 10×10 parçalı/batch sorgulama + önbellekleme); `.env` / `secrets.toml` + `.gitignore` güvenliği.
- **ACO Algoritması (40 Puan):** Sıfırdan modüler Python sınıfı (`AntColonyOptimizer`), feromon/buharlaşma/elitist güncelleme, rota doğrulama, asimetrik yol mesafesi desteği ve Türkçe yorumlar.
- **Streamlit Arayüzü (25 Puan):** Dinamik parametre kontrolü, interaktif Folium haritası, Plotly yakınsama grafiği, adım adım teslimat tablosu ve mesafe matrisi inceleme.
- **Dokümantasyon ve Teslim (15 Puan):** Eksiksiz `README.md`, kurallara uygun `.gitignore`, düzenli klasör yapısı ve üst bilgileri içeren `aco_yol_optimizasyonu.ipynb`.
