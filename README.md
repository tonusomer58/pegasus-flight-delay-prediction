# Pegasus - Ortalama Rötar Tespiti

Bu proje, uçuş verilerini kullanarak ortalama gecikme ve rötar tahmin analizleri gerçekleştirmek amacıyla geliştirilmektedir.

## 📁 Proje Yapısı

```text
OrtalamaRötarTespiti/
├── data/
│   └── raw/                       # İndirilen ham uçuş verileri (.csv) - Git'te yoksayılır
├── scripts/
│   └── download_data.py           # Kaggle API ile otomatik veri indirme ve CSV analiz betiği
├── .env.example                   # Kaggle API anahtarı şablonu (opsiyonel)
├── requirements.txt               # Gerekli Python paketleri
├── .gitignore                     # Git yoksayma kuralları
└── README.md
```

## 🚀 Veri İndirme ve CSV Analizi (scripts/download_data.py)

Kaggle üzerinden uçuş gecikme verilerini `data/raw/` klasörüne indirmek ve otomatik satır/boyut taraması gerçekleştirmek için:

```bash
python scripts/download_data.py
```

### Parametreler ve Seçenekler:
* `--dataset`: Belirli bir Kaggle veri seti belirtmek için (örn. `usdot/flight-delays` veya `robikscube/flight-delay-dataset-20182022`).
* `--output-dir`: Verilerin kaydedileceği hedef klasör (varsayılan: `data/raw`).
* `--scan-only`: İndirme yapmadan sadece `data/raw/` içerisindeki tüm CSV dosyalarını tarar, toplam satır ve dosya boyutlarını raporlar.
* `--force`: Mevcut dosyalar olsa bile yeniden üzerine yazdırarak indirme.
* `--method`: İndirme kütüphanesi (`kagglehub` veya `kaggle`).

### 📊 Mevcut Ham Veri İstatistikleri (data/raw/)

| Dosya Adı | Boyut (MB) | Satır Sayısı | Sütun Sayısı | Açıklama |
| :--- | :---: | :---: | :---: | :--- |
| `flights.csv` | 564.96 MB | 5,819,080 | 31 | 2015 Tüm Yıl US DOT Uçuş ve Gecikme Verisi |
| `Jan_2020_ontime.csv` | 75.59 MB | 607,347 | 22 | 2020 Ocak Uçuş Rötar Verisi |
| `Jan_2019_ontime.csv` | 72.51 MB | 583,986 | 22 | 2019 Ocak Uçuş Rötar Verisi |
| `airports.csv` | 0.02 MB | 323 | 7 | Havalimanı Kodları ve Koordinatları |
| `airlines.csv` | 0.00 MB | 15 | 2 | Havayolu Şirket Kodları ve İsimleri |
| **Toplam** | **713.08 MB** | **7,010,751 satır** | - | **5 CSV Dosyası (~0.70 GB)** |

---

## 📈 2. Aşama: Keşifsel Veri Analizi (scripts/eda.py)

DuckDB motoru destekli `scripts/eda.py` betiği, 7 milyondan fazla uçuş kaydı üzerinde saniyeler içinde istatistiksel analizler üretir ve `reports/eda_report.md` raporunu oluşturur:

```bash
python scripts/eda.py
```

---

## ⚙️ 3. Aşama: Veri Ön İşleme & Özellik Mühendisliği (scripts/preprocess.py)

Tüm ham uçuş verilerini temizleyen, şemalarını hizalayan, havacılık alanına özgü öznitelikler (cyclic time, airport congestion index, leakage-free Bayesian target encoding, peak hour slots) türeten ve disk/RAM optimizasyonlu Parquet formatında kaydeden betik:

```bash
python scripts/preprocess.py
```

### Parametreler:
* `--output`: Çıktı Parquet dosyasının konumu (varsayılan: `data/processed/clean_flights.parquet`).
* `--threads`: DuckDB paralel çalışan iş parçacığı sayısı (varsayılan: 4).
* `--memory-limit`: DuckDB maksimum bellek limiti (varsayılan: `6GB`).

### 📊 Üretilen Veri Seti Özeti (data/processed/clean_flights.parquet):
* **Toplam Satır Sayısı:** 6,879,239 uçuş (iptal ve yönlendirmeler filtrelenmiş)
* **Toplam Sütun Sayısı:** 22 öznitelik
* **Dosya Boyutu:** 64.26 MB (ZSTD sıkıştırmalı Parquet, ~%91 disk tasarrufu)
* **İşlem Süresi:** ~7.8 saniye (DuckDB optimize motoru)
* **Hedef Değişken (`is_delayed`):** %17.88 gecikmeli (>=15 dk), %82.12 zamanında/erken (1:4.59 sınıf dengesizliği)

---

## 🤖 4. Aşama: Model Eğitimi ve Değerlendirme (scripts/train.py)

Temizlenmiş 6.88 milyon uçuş kaydı üzerinde sınıf dengesizliği optimizasyonlu (`scale_pos_weight=4.59`) LightGBM veya XGBoost modelini eğiten, kapsamlı metrikleri değerlendiren ve modeli serileştiren betik:

```bash
python scripts/train.py
```

### Parametreler:
* `--model-type`: Kullanılacak algoritma (`lgbm` veya `xgboost`, varsayılan: `lgbm`).
* `--n-estimators`: Ağaç sayısı (varsayılan: 150).
* `--scale-pos-weight`: Dengesizlik ağırlığı (varsayılan: 4.59).
* `--output-model`: Modelin kaydedileceği yol (varsayılan: `saved_models/lgbm_delay_model.joblib`).
* `--output-report`: Değerlendirme raporu çıktısı (varsayılan: `reports/model_evaluation.md`).

### 📊 Model Performans Metrikleri:
* **ROC-AUC:** `0.7458`
* **PR-AUC (Average Precision):** `0.4506` (Taban çizgi 0.1788'e göre ~2.5x kazanç)
* **Recall (Rötar Yakalama Oranı):** `%72.01` (Gerçek rötarların %72'si başarıyla yakalandı)
* **Precision:** `%29.26`
* **F1-Score:** `0.4161`
* **Eğitim Süresi:** ~35 saniye (5.5M train / 1.37M test, n_jobs=-1)

---

## ⚡ 5. Aşama: FastAPI Model Servisi ve Çıkarım Motoru (src/api/)

Eğitilen modeli bellek içi çıkarım için sunan, Pydantic girdi/çıktı doğrulama şemalarına sahip ve otomatik öznitelik dönüşümü (cyclic sin/cos & slot indicators) uygulayan modern REST API servisi:

```bash
# API Servisini Başlatma (Uvicorn ile)
uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload
```

* **Swagger UI Dokümantasyonu:** `http://127.0.0.1:8000/docs`
* **ReDoc Dokümantasyonu:** `http://127.0.0.1:8000/redoc`

### 📡 API Uç Noktaları (Endpoints):
* `GET /`: Servis karşılama ve temel durum bilgisi.
* `GET /health`: Modelin bellekteki durumu ve servis çalışma süresi (uptime).
* `POST /predict`: Tekil uçuş için rötar olasılığı, risk derecesi (`LOW`, `MEDIUM`, `HIGH`) ve operasyonel aksiyon tavsiyesi.
* `POST /predict/batch`: Çoklu uçuşlar için toplu tahmin ve özet risk istatistikleri.

### 🧪 Otomatik Test ve Doğrulama (scripts/test_api.py):

Tüm uç noktaları, düşük/yüksek riskli uçuş senaryolarını ve geçersiz girdi kontrollerini otomatik test etmek için:

```bash
python scripts/test_api.py
```
*(Canlı bir sunucu test etmek için: `python scripts/test_api.py --url http://127.0.0.1:8000`)*

---

## 🌐 6. Aşama: 1:1 FlyPGS Klonlama & Varlık İndirme (scripts/clone_pegasus.py)

Playwright kütüphanesi kullanarak resmi `https://www.flypgs.com/` sitesini Chromium ile açan, stilleri (.css), ikonları ve fontları `src/ui/static/assets/` dizinine kaydeden ve OCC AI Rötar Tahmin bileşenini flypgs.com DOM yapısına enjekte eden betik:

```bash
python scripts/clone_pegasus.py
```
