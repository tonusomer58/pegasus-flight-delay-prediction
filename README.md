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
