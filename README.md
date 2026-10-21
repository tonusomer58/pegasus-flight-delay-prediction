# Pegasus - Ortalama Rötar Tespiti

Bu proje, uçuş verilerini kullanarak ortalama gecikme ve rötar tahmin analizleri gerçekleştirmek amacıyla geliştirilmektedir.

## 📁 Proje Yapısı

```text
OrtalamaRötarTespiti/
├── data/
│   └── raw/                       # İndirilen ham uçuş verileri (.csv)
├── scripts/
│   └── download_data.py           # Kaggle API ile otomatik veri indirme betiği
├── .env.example                   # Kaggle API anahtarı şablonu (opsiyonel)
├── requirements.txt               # Gerekli Python paketleri
└── README.md
```

## 🚀 Veri İndirme (scripts/download_data.py)

Kaggle üzerinden uçuş gecikme verilerini `data/raw/` klasörüne indirmek için:

```bash
python scripts/download_data.py
```

### Parametreler ve Seçenekler:
* `--dataset`: Belirli bir Kaggle veri seti belirtmek için (örn. `us-dot/flight-delays`).
* `--output-dir`: Verilerin kaydedileceği hedef klasör (varsayılan: `data/raw`).
* `--force`: Mevcut dosyalar olsa bile yeniden üzerine yazdırarak indirme.
* `--method`: İndirme kütüphanesi (`kagglehub` veya `kaggle`).

### Kaggle API Anahtarı (Opsiyonel):
Özel erişim veya onay gerektiren veri setleri (`us-dot/flight-delays` vb.) için:
1. `https://www.kaggle.com/settings` adresine gidin.
2. **API** başlığı altında **Create New Token** butonuna tıklayın.
3. İndirilen `kaggle.json` dosyasını `~/.kaggle/kaggle.json` dizinine yerleştirin veya `.env` dosyasında `KAGGLE_USERNAME` ve `KAGGLE_KEY` değişkenlerini tanımlayın.
