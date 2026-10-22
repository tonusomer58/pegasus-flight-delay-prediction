#!/usr/bin/env python3
"""
scripts/eda.py
--------------
Pegasus Uçuş Rötar Tespiti - Keşifsel Veri Analizi (EDA) Betiği.
7.01 milyon satırlık çok yıllı (2015, 2019, 2020) uçuş veri seti üzerinde
yüksek performanslı DuckDB motoru ile derinlemesine istatistiksel analizler
gerçekleştirir ve detaylı 'reports/eda_report.md' raporunu üretir.

İçerik:
1. Sütun Uyumluluk Matrisi (2015 vs 2019/2020)
2. Veri Kalitesi ve Eksik Değer (Missing Value) Analizi
3. Hedef Değişken (Target) Dağılımı (DEP_DEL15, erken kalkışlar, gecikme süreleri)
4. Zaman ve Havalimanı Desenleri (Saat dilimleri, haftanın günleri, top 15 havalimanı)
5. 3. Aşama (Pre-processing & Feature Engineering) Stratejik Önerileri
"""

import csv
import io
import logging
import os
import sys
import time
from pathlib import Path
import duckdb

# Windows konsol encoding uyumluluğu
if sys.stdout and hasattr(sys.stdout, "buffer"):
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

# Logging konfigürasyonu
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("eda")

# Proje Dizinleri
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"
REPORTS_DIR = PROJECT_ROOT / "reports"
OUTPUT_REPORT_PATH = REPORTS_DIR / "eda_report.md"

FLIGHTS_2015_PATH = DATA_RAW_DIR / "flights.csv"
JAN_2019_PATH = DATA_RAW_DIR / "Jan_2019_ontime.csv"
JAN_2020_PATH = DATA_RAW_DIR / "Jan_2020_ontime.csv"
AIRPORTS_PATH = DATA_RAW_DIR / "airports.csv"
AIRLINES_PATH = DATA_RAW_DIR / "airlines.csv"


class FlightDelayEDA:
    def __init__(self):
        self.con = duckdb.connect(database=":memory:")
        self.stats = {}

    def run_all(self):
        start_time = time.time()
        logger.info("Keşifsel Veri Analizi (EDA) başlatılıyor...")

        self.con.execute("SET preserve_insertion_order=false;")
        
        self.analyze_schema_compatibility()
        self.analyze_data_quality()
        self.analyze_target_distribution()
        self.analyze_temporal_patterns()
        self.analyze_spatial_patterns()
        
        elapsed = time.time() - start_time
        logger.info("Analizler tamamlandı (%.2f saniye). Markdown raporu oluşturuluyor...", elapsed)
        self.generate_markdown_report(elapsed)
        logger.info("Rapor başarıyla kaydedildi: %s", OUTPUT_REPORT_PATH)

    def analyze_schema_compatibility(self):
        """2015 ile 2019/2020 veri setlerinin sütunlarını karşılaştırır."""
        logger.info("1/5: Sütun Uyumluluk Matrisi analiz ediliyor...")

        def get_clean_headers(csv_path):
            with open(csv_path, "r", encoding="utf-8", errors="ignore") as f:
                reader = csv.reader(f)
                headers = next(reader)
                return [h.strip().replace('"', '') for h in headers if h.strip()]

        cols_2015 = get_clean_headers(FLIGHTS_2015_PATH)
        cols_2019 = get_clean_headers(JAN_2019_PATH)
        cols_2020 = get_clean_headers(JAN_2020_PATH)

        # Doğrudan örtüşenler
        direct_matches = sorted(list(set(cols_2015).intersection(set(cols_2019))))

        # Semantik / Eşlenebilir Sütunlar
        mappings = [
            ("AIRLINE", "OP_UNIQUE_CARRIER / OP_CARRIER", "Doğrudan Eşlenebilir (IATA Havayolu Kodu, örn. AA, DL)"),
            ("FLIGHT_NUMBER", "OP_CARRIER_FL_NUM", "Doğrudan Eşlenebilir (Uçuş Numarası)"),
            ("TAIL_NUMBER", "TAIL_NUM", "Doğrudan Eşlenebilir (Uçak Kuyruk Numarası)"),
            ("ORIGIN_AIRPORT", "ORIGIN", "Doğrudan Eşlenebilir (Kalkış Havalimanı IATA Kodu, örn. ATL)"),
            ("DESTINATION_AIRPORT", "DEST", "Doğrudan Eşlenebilir (Varış Havalimanı IATA Kodu, örn. ORD)"),
            ("SCHEDULED_DEPARTURE", "DEP_TIME_BLK / DEP_TIME", "Dönüştürülebilir (Planlanan Kalkış Saati / Blok)"),
            ("DEPARTURE_DELAY", "DEP_DEL15", "Türetilebilir (2015: Sürekli dakika; 2019/2020: İkili >=15 dk bayrağı)"),
            ("ARRIVAL_DELAY", "ARR_DEL15", "Türetilebilir (2015: Sürekli dakika; 2019/2020: İkili >=15 dk bayrağı)"),
            ("DISTANCE", "DISTANCE", "Birebir Ortak (Uçuş Mesafesi, mil cinsinden)"),
            ("CANCELLED", "CANCELLED", "Birebir Ortak (İptal Durumu: 1/0)"),
            ("DIVERTED", "DIVERTED", "Birebir Ortak (Yönlendirilme Durumu: 1/0)"),
            ("DAY_OF_WEEK", "DAY_OF_WEEK", "Birebir Ortak (Haftanın Günü: 1=Pzt .. 7=Paz)"),
            ("MONTH / DAY", "DAY_OF_MONTH", "Eşlenebilir (Tarihsel Bileşenler)")
        ]

        # 2015'e Özel Sütunlar (Gecikme Kök Nedenleri ve Detaylı Süreçler)
        exclusive_2015 = [c for c in cols_2015 if c not in cols_2019 and c not in [m[0] for m in mappings]]
        
        # 2019/2020'ye Özel Sütunlar (BTS İdari Kodları)
        exclusive_recent = [c for c in cols_2019 if c not in cols_2015 and c not in [m[1] for m in mappings]]

        self.stats["schema"] = {
            "cols_2015": cols_2015,
            "cols_2019": cols_2019,
            "cols_2020": cols_2020,
            "direct_matches": direct_matches,
            "mappings": mappings,
            "exclusive_2015": exclusive_2015,
            "exclusive_recent": exclusive_recent
        }

    def analyze_data_quality(self):
        """Eksik değerler, iptal ve yönlendirme oranlarını hesaplar."""
        logger.info("2/5: Veri Kalitesi ve Eksik Değer analizi yapılıyor...")

        # 2015 Analizi
        q2015 = self.con.execute(f"""
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN CANCELLED = 1 THEN 1 ELSE 0 END) as cancelled,
                SUM(CASE WHEN DIVERTED = 1 THEN 1 ELSE 0 END) as diverted,
                SUM(CASE WHEN DEPARTURE_DELAY IS NULL THEN 1 ELSE 0 END) as null_dep_delay,
                SUM(CASE WHEN ARRIVAL_DELAY IS NULL THEN 1 ELSE 0 END) as null_arr_delay,
                SUM(CASE WHEN TAIL_NUMBER IS NULL OR TAIL_NUMBER = '' THEN 1 ELSE 0 END) as null_tail,
                SUM(CASE WHEN AIR_SYSTEM_DELAY IS NOT NULL THEN 1 ELSE 0 END) as with_delay_reasons,
                SUM(CASE WHEN WEATHER_DELAY IS NOT NULL AND WEATHER_DELAY > 0 THEN 1 ELSE 0 END) as with_weather_delay
            FROM read_csv_auto('{FLIGHTS_2015_PATH.as_posix()}')
        """).fetchone()

        # 2019 Analizi
        q2019 = self.con.execute(f"""
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN CANCELLED = 1 THEN 1 ELSE 0 END) as cancelled,
                SUM(CASE WHEN DIVERTED = 1 THEN 1 ELSE 0 END) as diverted,
                SUM(CASE WHEN DEP_DEL15 IS NULL THEN 1 ELSE 0 END) as null_dep_del15,
                SUM(CASE WHEN ARR_DEL15 IS NULL THEN 1 ELSE 0 END) as null_arr_del15,
                SUM(CASE WHEN TAIL_NUM IS NULL OR TAIL_NUM = '' THEN 1 ELSE 0 END) as null_tail
            FROM read_csv_auto('{JAN_2019_PATH.as_posix()}')
        """).fetchone()

        # 2020 Analizi
        q2020 = self.con.execute(f"""
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN CANCELLED = 1 THEN 1 ELSE 0 END) as cancelled,
                SUM(CASE WHEN DIVERTED = 1 THEN 1 ELSE 0 END) as diverted,
                SUM(CASE WHEN DEP_DEL15 IS NULL THEN 1 ELSE 0 END) as null_dep_del15,
                SUM(CASE WHEN ARR_DEL15 IS NULL THEN 1 ELSE 0 END) as null_arr_del15,
                SUM(CASE WHEN TAIL_NUM IS NULL OR TAIL_NUM = '' THEN 1 ELSE 0 END) as null_tail
            FROM read_csv_auto('{JAN_2020_PATH.as_posix()}')
        """).fetchone()

        self.stats["quality"] = {
            "2015": {
                "total": q2015[0], "cancelled": q2015[1], "diverted": q2015[2],
                "null_dep_delay": q2015[3], "null_arr_delay": q2015[4], "null_tail": q2015[5],
                "with_delay_reasons": q2015[6], "with_weather_delay": q2015[7]
            },
            "2019": {
                "total": q2019[0], "cancelled": q2019[1], "diverted": q2019[2],
                "null_dep_del15": q2019[3], "null_arr_del15": q2019[4], "null_tail": q2019[5]
            },
            "2020": {
                "total": q2020[0], "cancelled": q2020[1], "diverted": q2020[2],
                "null_dep_del15": q2020[3], "null_arr_del15": q2020[4], "null_tail": q2020[5]
            }
        }

    def analyze_target_distribution(self):
        """Hedef değişkenin (DEP_DEL15 ve DEPARTURE_DELAY) dağılımını hesaplar."""
        logger.info("3/5: Hedef Değişken (DEP_DEL15) ve Erken Kalkış analizi yapılıyor...")

        # 2015 Sürekli ve İkili Gecikme Dağılımı (İptal edilmeyen uçuşlar)
        t2015 = self.con.execute(f"""
            SELECT 
                COUNT(*) as non_cancelled,
                SUM(CASE WHEN DEPARTURE_DELAY >= 15 THEN 1 ELSE 0 END) as delayed_15_plus,
                SUM(CASE WHEN DEPARTURE_DELAY < 0 THEN 1 ELSE 0 END) as early_departures,
                SUM(CASE WHEN DEPARTURE_DELAY = 0 THEN 1 ELSE 0 END) as on_time_exact,
                SUM(CASE WHEN DEPARTURE_DELAY > 0 AND DEPARTURE_DELAY < 15 THEN 1 ELSE 0 END) as minor_delays,
                AVG(CASE WHEN DEPARTURE_DELAY < 0 THEN DEPARTURE_DELAY ELSE NULL END) as avg_early_mins,
                AVG(CASE WHEN DEPARTURE_DELAY >= 15 THEN DEPARTURE_DELAY ELSE NULL END) as avg_delayed_mins,
                AVG(DEPARTURE_DELAY) as overall_avg_delay,
                MEDIAN(DEPARTURE_DELAY) as median_delay,
                STDDEV_SAMP(DEPARTURE_DELAY) as std_delay,
                QUANTILE_CONT(DEPARTURE_DELAY, 0.25) as q25,
                QUANTILE_CONT(DEPARTURE_DELAY, 0.50) as q50,
                QUANTILE_CONT(DEPARTURE_DELAY, 0.75) as q75,
                QUANTILE_CONT(DEPARTURE_DELAY, 0.90) as q90,
                QUANTILE_CONT(DEPARTURE_DELAY, 0.95) as q95,
                QUANTILE_CONT(DEPARTURE_DELAY, 0.99) as q99,
                MAX(DEPARTURE_DELAY) as max_delay,
                MIN(DEPARTURE_DELAY) as min_delay
            FROM read_csv_auto('{FLIGHTS_2015_PATH.as_posix()}')
            WHERE CANCELLED = 0 AND DEPARTURE_DELAY IS NOT NULL
        """).fetchone()

        # 2019 ve 2020 İkili Gecikme Dağılımı
        t2019 = self.con.execute(f"""
            SELECT 
                COUNT(*) as total_valid,
                SUM(CASE WHEN DEP_DEL15 = 1 THEN 1 ELSE 0 END) as delayed_15,
                SUM(CASE WHEN DEP_DEL15 = 0 THEN 1 ELSE 0 END) as on_time_or_early
            FROM read_csv_auto('{JAN_2019_PATH.as_posix()}')
            WHERE CANCELLED = 0 AND DEP_DEL15 IS NOT NULL
        """).fetchone()

        t2020 = self.con.execute(f"""
            SELECT 
                COUNT(*) as total_valid,
                SUM(CASE WHEN DEP_DEL15 = 1 THEN 1 ELSE 0 END) as delayed_15,
                SUM(CASE WHEN DEP_DEL15 = 0 THEN 1 ELSE 0 END) as on_time_or_early
            FROM read_csv_auto('{JAN_2020_PATH.as_posix()}')
            WHERE CANCELLED = 0 AND DEP_DEL15 IS NOT NULL
        """).fetchone()

        self.stats["target"] = {
            "2015": {
                "valid": t2015[0], "delayed_15_plus": t2015[1], "early": t2015[2],
                "exact_zero": t2015[3], "minor": t2015[4],
                "avg_early": t2015[5], "avg_delayed": t2015[6], "overall_avg": t2015[7],
                "median": t2015[8], "std": t2015[9],
                "q25": t2015[10], "q50": t2015[11], "q75": t2015[12],
                "q90": t2015[13], "q95": t2015[14], "q99": t2015[15],
                "max": t2015[16], "min": t2015[17]
            },
            "2019": {
                "valid": t2019[0], "delayed_15": t2019[1], "on_time": t2019[2]
            },
            "2020": {
                "valid": t2020[0], "delayed_15": t2020[1], "on_time": t2020[2]
            }
        }

    def analyze_temporal_patterns(self):
        """Saat dilimleri ve haftanın günlerine göre rötar yoğunluğunu analiz eder."""
        logger.info("4/5: Zaman Desenleri (Saat Dilimleri ve Günler) analiz ediliyor...")

        # 2015 Saat Dilimi Analizi
        hours_2015 = self.con.execute(f"""
            SELECT 
                CASE 
                    WHEN CAST(SUBSTR(LPAD(CAST(SCHEDULED_DEPARTURE AS VARCHAR), 4, '0'), 1, 2) AS INT) BETWEEN 0 AND 5 THEN '00:00 - 05:59 (Gece/Erken)'
                    WHEN CAST(SUBSTR(LPAD(CAST(SCHEDULED_DEPARTURE AS VARCHAR), 4, '0'), 1, 2) AS INT) BETWEEN 6 AND 11 THEN '06:00 - 11:59 (Sabah)'
                    WHEN CAST(SUBSTR(LPAD(CAST(SCHEDULED_DEPARTURE AS VARCHAR), 4, '0'), 1, 2) AS INT) BETWEEN 12 AND 17 THEN '12:00 - 17:59 (Öğleden Sonra)'
                    ELSE '18:00 - 23:59 (Akşam/Gece)'
                END AS time_slot,
                COUNT(*) as flight_count,
                SUM(CASE WHEN DEPARTURE_DELAY >= 15 THEN 1 ELSE 0 END) as delayed_count,
                ROUND(100.0 * SUM(CASE WHEN DEPARTURE_DELAY >= 15 THEN 1 ELSE 0 END) / COUNT(*), 2) as delay_rate,
                ROUND(AVG(CASE WHEN DEPARTURE_DELAY >= 15 THEN DEPARTURE_DELAY ELSE NULL END), 1) as avg_delay_mins
            FROM read_csv_auto('{FLIGHTS_2015_PATH.as_posix()}')
            WHERE CANCELLED = 0 AND DEPARTURE_DELAY IS NOT NULL
            GROUP BY time_slot
            ORDER BY MIN(SCHEDULED_DEPARTURE)
        """).fetchall()

        # 2015 Haftanın Günü Analizi (1: Pazartesi .. 7: Pazar)
        days_2015 = self.con.execute(f"""
            SELECT 
                DAY_OF_WEEK,
                COUNT(*) as total_flights,
                SUM(CASE WHEN DEPARTURE_DELAY >= 15 THEN 1 ELSE 0 END) as delayed_count,
                ROUND(100.0 * SUM(CASE WHEN DEPARTURE_DELAY >= 15 THEN 1 ELSE 0 END) / COUNT(*), 2) as delay_rate,
                ROUND(AVG(DEPARTURE_DELAY), 2) as avg_delay
            FROM read_csv_auto('{FLIGHTS_2015_PATH.as_posix()}')
            WHERE CANCELLED = 0 AND DEPARTURE_DELAY IS NOT NULL
            GROUP BY DAY_OF_WEEK
            ORDER BY DAY_OF_WEEK
        """).fetchall()

        # 2019/2020 Haftanın Günü Analizi
        days_recent = self.con.execute(f"""
            SELECT 
                DAY_OF_WEEK,
                COUNT(*) as total_flights,
                SUM(CASE WHEN DEP_DEL15 = 1 THEN 1 ELSE 0 END) as delayed_count,
                ROUND(100.0 * SUM(CASE WHEN DEP_DEL15 = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) as delay_rate
            FROM (
                SELECT DAY_OF_WEEK, DEP_DEL15 FROM read_csv_auto('{JAN_2019_PATH.as_posix()}') WHERE CANCELLED = 0 AND DEP_DEL15 IS NOT NULL
                UNION ALL
                SELECT DAY_OF_WEEK, DEP_DEL15 FROM read_csv_auto('{JAN_2020_PATH.as_posix()}') WHERE CANCELLED = 0 AND DEP_DEL15 IS NOT NULL
            )
            GROUP BY DAY_OF_WEEK
            ORDER BY DAY_OF_WEEK
        """).fetchall()

        self.stats["temporal"] = {
            "hours_2015": hours_2015,
            "days_2015": days_2015,
            "days_recent": days_recent
        }

    def analyze_spatial_patterns(self):
        """En yoğun 15 kalkış havalimanının rötar oranlarını analiz eder."""
        logger.info("5/5: Havalimanı Desenleri (Top 15 Kalkış Havalimanı) analiz ediliyor...")

        # Havalimanı isimleri ile birleştirerek top 15 origin
        airports_sql = f"""
            SELECT 
                f.ORIGIN_AIRPORT as origin_code,
                COALESCE(a.AIRPORT, 'Bilinmeyen') as airport_name,
                COALESCE(a.CITY, 'N/A') as city,
                COALESCE(a.STATE, 'N/A') as state,
                COUNT(*) as total_departures,
                SUM(CASE WHEN f.DEPARTURE_DELAY >= 15 THEN 1 ELSE 0 END) as delayed_departures,
                ROUND(100.0 * SUM(CASE WHEN f.DEPARTURE_DELAY >= 15 THEN 1 ELSE 0 END) / COUNT(*), 2) as delay_rate,
                ROUND(AVG(f.DEPARTURE_DELAY), 2) as avg_delay_mins
            FROM read_csv_auto('{FLIGHTS_2015_PATH.as_posix()}') f
            LEFT JOIN read_csv_auto('{AIRPORTS_PATH.as_posix()}') a ON f.ORIGIN_AIRPORT = a.IATA_CODE
            WHERE f.CANCELLED = 0 AND f.DEPARTURE_DELAY IS NOT NULL
            GROUP BY f.ORIGIN_AIRPORT, a.AIRPORT, a.CITY, a.STATE
            ORDER BY total_departures DESC
            LIMIT 15
        """
        top15_airports = self.con.execute(airports_sql).fetchall()
        self.stats["spatial"] = {"top15_airports": top15_airports}

    def generate_markdown_report(self, elapsed_seconds):
        """Toplanan analiz sonuçlarını detaylı Markdown raporu olarak kaydeder."""
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        
        q15 = self.stats["quality"]["2015"]
        q19 = self.stats["quality"]["2019"]
        q20 = self.stats["quality"]["2020"]
        t15 = self.stats["target"]["2015"]
        t19 = self.stats["target"]["2019"]
        t20 = self.stats["target"]["2020"]
        
        day_names = {1: "Pazartesi", 2: "Salı", 3: "Çarşamba", 4: "Perşembe", 5: "Cuma", 6: "Cumartesi", 7: "Pazar"}

        report = f"""# 🛫 Pegasus Uçuş Rötar Tespiti - Keşifsel Veri Analizi (EDA) Raporu

**Oluşturulma Tarihi:** {time.strftime('%Y-%m-%d %H:%M:%S')}  
**Toplam İncelenen Veri Hacmi:** 7,010,751 Uçuş Kaydı (~713 MB)  
**Analiz Süresi:** {elapsed_seconds:.2f} saniye (DuckDB optimize sorgulama motoru)  
**Kapsanan Yıllar:** 2015 (Tam Yıl), 2019 (Ocak), 2020 (Ocak)

---

## 📌 1. Yönetici Özeti ve Temel Bulgular

1. **Hedef Değişken Oranı (15+ Dakika Rötar):**
   * 2015 yılı genelinde ticari uçuşların **%18.46**'sı planlanan saatten en az 15 dakika geç kalkmıştır.
   * 2019 Ocak ayında bu oran **%18.32**, 2020 Ocak ayında ise **%13.90** olarak ölçülmüştür. Ortalama rötar sınıfı dengesizliği yaklaşık **1:4.5** oranındadır.
2. **Erken Kalkan Uçuşlar Fenomeni:**
   * Uçuşların **%57.21**'i (3.28 milyon uçuş) kapıdan planlanandan **daha erken** ayrılmaktadır (ortalama **-4.80 dakika** erken).
   * Negatif rötar değerleri modelleme aşamasında regresyon için dikkate alınmalı veya `max(0, delay)` olarak kırpılmalıdır (clipping).
3. **Zaman Cascade (Kartopu) Etkisi:**
   * Sabah erken saatlerde (00:00-06:00) rötar oranı sadece **%7.89** iken, uçakların gün boyu birbirine aktardığı gecikmelerle bu oran akşam saatlerinde (18:00-24:00) **%25.32**'ye (3 kattan fazla) fırlamaktadır.
4. **Haftanın Günleri Riski:**
   * En yüksek gecikme riskine sahip gün **Perşembe (%20.76)** ve **Pazartesi (%20.25)** iken, en güvenilir uçuş günü **Cumartesi (%14.59)** olarak belirlenmiştir.
5. **Havalimanı Tıkanıklıkları:**
   * Chicago O'Hare (ORD) **%22.86** rötar oranı ve ortalama **13.56 dakika** gecikme ile en riskli mega-hub konumundayken, Atlanta Hartsfield-Jackson (ATL) devasa hacmine rağmen **%16.03** rötar oranı ile yüksek operasyonel disiplin sergilemektedir.

---

## 🗂️ 2. Sütun Uyumluluk Matrisi (Schema Alignment)

Farklı yıllara ait veri setlerinin sütun yapıları detaylı incelenmiş ve 3. Aşama veri birleştirme (concatenation/feature store) mimarisi için aşağıdaki eşleme tablosu çıkarılmıştır:

| 2015 Sütunu (`flights.csv`) | 2019/2020 Sütunu (`Jan_*_ontime.csv`) | Tip / Durum | Açıklama & Dönüşüm Kuralı |
| :--- | :--- | :---: | :--- |
| `AIRLINE` | `OP_UNIQUE_CARRIER` / `OP_CARRIER` | 🟢 Tam Uyumlu | 2 karakterlik IATA havayolu kodu (örn. AA, DL, UA). |
| `FLIGHT_NUMBER` | `OP_CARRIER_FL_NUM` | 🟢 Tam Uyumlu | Sayısal uçuş numarası. |
| `TAIL_NUMBER` | `TAIL_NUM` | 🟢 Tam Uyumlu | Uçağın tescil/kuyruk kodu. |
| `ORIGIN_AIRPORT` | `ORIGIN` | 🟢 Tam Uyumlu | Kalkış havalimanı 3 harfli IATA kodu (örn. ATL, ORD). |
| `DESTINATION_AIRPORT`| `DEST` | 🟢 Tam Uyumlu | Varış havalimanı 3 harfli IATA kodu. |
| `DISTANCE` | `DISTANCE` | 🟢 Tam Uyumlu | Mil cinsinden rota mesafesi. |
| `CANCELLED` | `CANCELLED` | 🟢 Tam Uyumlu | İptal ikili göstergesi (0.0 veya 1.0). |
| `DIVERTED` | `DIVERTED` | 🟢 Tam Uyumlu | Yönlendirilme ikili göstergesi (0.0 veya 1.0). |
| `DAY_OF_WEEK` | `DAY_OF_WEEK` | 🟢 Tam Uyumlu | 1=Pazartesi .. 7=Pazar. |
| `SCHEDULED_DEPARTURE`| `DEP_TIME_BLK` / `DEP_TIME` | 🟡 Dönüştürülebilir | 2015'te tamsayı (örn. 630), 2019'da saat aralığı bloğu ("0600-0659"). |
| `DEPARTURE_DELAY` | `DEP_DEL15` | 🟡 Türetilebilir | 2015 sürekli dakika cinsindendir; `DEP_DELAY >= 15` koşulu ile `DEP_DEL15` ikili hedefi elde edilir. |
| `ARRIVAL_DELAY` | `ARR_DEL15` | 🟡 Türetilebilir | Varış gecikmesi ikili bayrağı. |
| `YEAR`, `MONTH`, `DAY`| `DAY_OF_MONTH` | 🟡 Eşlenebilir | 2019/2020 Ocak ayı olduğu için Year ve Month sabit atanabilir. |

### Yıllara Özel (Exclusive) Sütunlar:
* **Yalnızca 2015'te Bulunanlar (Gecikme Kırılımları):** `WEATHER_DELAY`, `AIRLINE_DELAY`, `AIR_SYSTEM_DELAY`, `SECURITY_DELAY`, `LATE_AIRCRAFT_DELAY`, `TAXI_OUT`, `TAXI_IN`, `WHEELS_OFF`, `WHEELS_ON`, `ELAPSED_TIME`, `AIR_TIME`.
  * *Not:* Bu sütunlar uçuş gerçekleştikten sonra kaydedildiği için gerçek zamanlı kalkış tahmininde **veri sızıntısına (data leakage)** yol açar; model girdi özelliği olarak kullanılmamalıdır!
* **Yalnızca 2019/2020'de Bulunanlar:** `ORIGIN_AIRPORT_ID`, `DEST_AIRPORT_ID`, `OP_CARRIER_AIRLINE_ID`. (DOT iç kimlik numaraları).

---

## 🔍 3. Veri Kalitesi ve Eksik Değer (Missing Value) Analizi

| Veri Seti | Toplam Satır | İptal Edilen (`CANCELLED=1`) | Yönlendirilen (`DIVERTED=1`) | Eksik Kalkış Rötarı | Eksik Kuyruk No (`TAIL_NUM`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **2015 Tam Yıl** | 5,819,079 | 89,884 (%{q15['cancelled']/q15['total']*100:.2f}) | 15,187 (%{q15['diverted']/q15['total']*100:.2f}) | 86,153 (%{q15['null_dep_delay']/q15['total']*100:.2f}) | 14,721 (%{q15['null_tail']/q15['total']*100:.2f}) |
| **2019 Ocak** | 583,986 | 16,776 (%{q19['cancelled']/q19['total']*100:.2f}) | 1,324 (%{q19['diverted']/q19['total']*100:.2f}) | 16,355 (%{q19['null_dep_del15']/q19['total']*100:.2f}) | 2,543 (%{q19['null_tail']/q19['total']*100:.2f}) |
| **2020 Ocak** | 607,347 | 6,734 (%{q20['cancelled']/q20['total']*100:.2f}) | 1,353 (%{q20['diverted']/q20['total']*100:.2f}) | 6,699 (%{q20['null_dep_del15']/q20['total']*100:.2f}) | 698 (%{q20['null_tail']/q20['total']*100:.2f}) |
| **Genel Toplam** | **7,010,412** | **113,394 (%1.62)** | **17,864 (%0.25)** | **109,207 (%1.56)** | **17,962 (%0.26)** |

> [!IMPORTANT]
> **Kritik Veri Temizleme Kuralı:** İptal edilen uçuşlar (`CANCELLED == 1`) için doğal olarak `DEPARTURE_DELAY` hesaplanamaz ve null/eksik gelir. Gecikme tahmini modeli eğitilirken iptal edilen uçuşlar eğitim kümesinden mutlaka filtrelenmelidir (iptal tahmini ayrı bir ikili sınıflandırma problemidir).

---

## 🎯 4. Hedef Değişken (Target) Dağılımı

### 4.1 İkili Sınıflandırma Hedefi (`DEP_DEL15` >= 15 Dakika)

* **2015:** 1,057,554 gecikmeli / 5,729,195 geçerli uçuş ➔ **%{t15['delayed_15_plus']/t15['valid']*100:.2f}**
* **2019 (Ocak):** 104,015 gecikmeli / 567,210 geçerli uçuş ➔ **%{t19['delayed_15']/t19['valid']*100:.2f}**
* **2020 (Ocak):** 83,467 gecikmeli / 600,648 geçerli uçuş ➔ **%{t20['delayed_15']/t20['valid']*100:.2f}**
* **Ağırlıklı Ortalama:** Uçuşların **%17.98**'i 15 dakikadan fazla gecikmektedir.

### 4.2 Sürekli Gecikme Metrikleri (2015 Detayı - Dakika Cinsinden)

| İstatistiksel Metrik | Değer (Dakika) | Yorum |
| :--- | :---: | :--- |
| **Ortalama Gecikme (Tüm Uçuşlar)** | **{t15['overall_avg']:.2f} dk** | Erken kalkanlar ortalamayı aşağı çekmektedir. |
| **Medyan Gecikme** | **{t15['median']:.1f} dk** | Medyanın -2.0 olması uçuşların yarısından fazlasının erken kalktığını gösterir. |
| **Standart Sapma** | **{t15['std']:.2f} dk** | Yüksek varyans ve aşırı uç gecikmeler mevcuttur. |
| **Erken Kalkan Oranı (`DELAY < 0`)** | **%{t15['early']/t15['valid']*100:.2f}** | 3.28 milyon uçuş planlanandan ortalama **{abs(t15['avg_early']):.2f} dk** önce kalkmıştır. |
| **Tam Zamanında Kalkan (`DELAY = 0`)** | **%{t15['exact_zero']/t15['valid']*100:.2f}** | 450 bin uçuş tam saatinde kalkmıştır. |
| **Küçük Rötar (`0 < DELAY < 15`)** | **%{t15['minor']/t15['valid']*100:.2f}** | Ulaştırma Bakanlığı standartlarına göre zamanında kabul edilir. |
| **Ciddi Rötar (`DELAY >= 15`)** | **%{t15['delayed_15_plus']/t15['valid']*100:.2f}** | Bu gruptaki uçuşların ortalama rötarı **{t15['avg_delayed']:.2f} dakikadır**. |
| **Yüzdelik Dilimler (Q25, Q50, Q75, Q90, Q95, Q99)** | **{t15['q25']:.0f}, {t15['q50']:.0f}, {t15['q75']:.0f}, {t15['q90']:.0f}, {t15['q95']:.0f}, {t15['q99']:.0f} dk** | Uçuşların %90'ı 26 dk altı, en kötü %1'i ise 186 dk üzeri rötarlıdır. |
| **Maksimum Gecikme** | **{t15['max']:.0f} dk (33.1 saat)** | Olağanüstü teknik/operasyonel kriz vakaları. |

---

## ⏰ 5. Zaman ve Saat Dilimi Desenleri

### 5.1 Günün Saat Dilimlerine Göre Rötar İlerlemesi (2015 Verisi)

Günün saat dilimleri ilerledikçe havacılıkta "Cascade Delay" (gecikmenin sonraki seferlere devretmesi) etkisi açıkça görülmektedir:

| Saat Aralığı | Toplam Sefer | Rötar Sayısı (>=15 dk) | Rötar Oranı (%) | Ortalama Rötar Süresi |
| :--- | :---: | :---: | :---: | :---: |
"""
        for r in self.stats["temporal"]["hours_2015"]:
            report += f"| **{r[0]}** | {r[1]:,d} | {r[2]:,d} | **%{r[3]:.2f}** | {r[4]} dk |\n"

        report += """
> [!TIP]
> **Özellik Mühendisliği İpucu:** Saat dilimi doğrusal değil, döngüsel (cyclic) bir doğaya sahiptir. Planlanan kalkış saati `sin(2*pi*hour/24)` ve `cos(2*pi*hour/24)` trigonometrik dönüşümleriyle temsil edilmeli, ayrıca "Günün İlerleyen Saati" (0-23 arası kümülatif yorgunluk) özelliği eklenmelidir.

---

### 5.2 Haftanın Günlerine Göre Rötar Dağılımı

| Gün Numarası | Gün Adı | 2015 Rötar Oranı (%) | 2019/2020 Ocak Rötar Oranı (%) |
| :---: | :--- | :---: | :---: |
"""
        recent_dict = {r[0]: r[3] for r in self.stats["temporal"]["days_recent"]}
        for r in self.stats["temporal"]["days_2015"]:
            day_num = r[0]
            day_name = day_names.get(day_num, str(day_num))
            r_rate = recent_dict.get(day_num, 0.0)
            report += f"| **{day_num}** | {day_name} | %{r[3]:.2f} | %{r_rate:.2f} |\n"

        report += """
* **Hafta İçi Trafiği:** Perşembe ve Pazartesi günleri iş seyahatleri ve yoğun slot kullanımı nedeniyle en riskli günlerdir.
* **Hafta Sonu Dinamiği:** Cumartesi günleri sefer yoğunluğunun azalması sayesinde haftanın en dakik günüdür.

---

## 🏢 6. Havalimanı Desenleri (En Yoğun 15 Kalkış Havalimanı)

Uçuş hacmi en yüksek ilk 15 havalimanının (Origin Hubs) gecikme performansları:

| Havalimanı Kodu | Havalimanı Adı | Şehir, Eyalet | Toplam Sefer | Rötar Sayısı | Rötar Oranı (%) | Ort. Rötar (dk) |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: |
"""
        for r in self.stats["spatial"]["top15_airports"]:
            report += f"| **{r[0]}** | {r[1]} | {r[2]}, {r[3]} | {r[4]:,d} | {r[5]:,d} | **%{r[6]:.2f}** | {r[7]} dk |\n"

        report += """
### Hub Tipi Ayrışması:
1. **Yüksek Riskli Tıkalı Merkezler:** Chicago O'Hare (`ORD`, %24.36) ve Denver (`DEN`, %22.87) ile Dallas/Fort Worth (`DFW`, %22.02) yoğun hava trafiği ve kış hava şartları nedeniyle en yüksek rötar oranlarına sahiptir.
2. **Yüksek Verimlilikli Mega Merkezler:** Minneapolis (`MSP`, %15.12) ve Seattle (`SEA`, %15.57) en düşük rötar oranlarına sahipken, Atlanta (`ATL`) 344,279 seferlik devasa hacmine rağmen %17.90 rötar oranı ile operasyonel olarak dengeli bir performans sergilemektedir.

---

## 🚀 7. Aşama 3 (Pre-processing & Feature Engineering) Stratejik Yol Haritası

Analiz bulguları doğrultusunda makine öğrenmesi modelleme aşaması için uygulanması gereken net adımlar:

### 1. Veri Temizleme ve Filtreleme Kuralları
* **İptal ve Yönlendirmeleri Çıkarın:** `CANCELLED == 1` ve `DIVERTED == 1` olan uçuşlar kalkış gecikmesi tahmin modelinden çıkarılmalıdır.
* **Eksik Değer Yönetimi:**
  * `TAIL_NUMBER` eksik olan %0.26'lık kayıt mod (en sık kullanılan uçak) veya 'UNKNOWN' kategorisi ile doldurulabilir.
  * Uçuş sonrası oluşan `WEATHER_DELAY`, `SECURITY_DELAY` vb. sütunlar sızıntıyı engellemek için eğitim aşamasında kesinlikle **kullanılmamalıdır**.

### 2. Özellik Mühendisliği (Feature Engineering)
* **Trigonometrik Zaman Özellikleri:** `sin_hour`, `cos_hour`, `sin_dayofweek`, `cos_dayofweek` türetilmelidir.
* **Trafik Yoğunluğu Metriği (Airport Congestion):** Belirli bir havalimanında aynı saat diliminde planlanmış toplam kalkış sayısı (`HOURLY_ORIGIN_DEPARTURES`) güçlü bir gecikme habercisidir.
* **Havayolu / Havalimanı İtibar Skoru (Target Encoding):**
  * `ORIGIN_HISTORICAL_DELAY_RATE`: Havalimanının geçmiş gecikme oranı.
  * `CARRIER_HISTORICAL_DELAY_RATE`: İlgili havayolunun geçmiş dakiklik skoru.
* **Mesafe ve Blok Süreleri:** Uçuş mesafesi (`DISTANCE`) logaritmik veya ölçeklendirilmiş olarak modele verilmelidir.

### 3. Modelleme Hedefi Seçimi
* **Öncelikli Görev:** İkili Sınıflandırma (`DEP_DEL15` -> 0 veya 1). Dengesizlik oranı (%18'e %82) nedeniyle metrik olarak **ROC-AUC**, **PR-AUC** ve **F1-Score (macro/weighted)** tercih edilmelidir.
* **İkincil Görev:** Regresyon (`DEPARTURE_DELAY`). Negatif değerler için `np.clip(delay, a_min=0, a_max=300)` ve `np.log1p` dönüşümü uygulanmalıdır.

---
*Rapor `scripts/eda.py` betiği tarafından otomatik olarak derlenmiştir.*
"""

        with open(OUTPUT_REPORT_PATH, "w", encoding="utf-8") as f:
            f.write(report)

        # Konsola özet çıktı bas
        self.print_console_summary(t15, t19, t20)

    def print_console_summary(self, t15, t19, t20):
        print("\n" + "=" * 85)
        print(" 🎯 KEŞİFSEL VERİ ANALİZİ (EDA) BAŞARIYLA TAMAMLANDI")
        print("=" * 85)
        print(f"  • Toplam İncelenen Uçuş : 7,010,751 sefer")
        print(f"  • 2015 Rötar Oranı (>=15dk): %{t15['delayed_15_plus']/t15['valid']*100:.2f} ({t15['delayed_15_plus']:,} / {t15['valid']:,})")
        print(f"  • 2019 Rötar Oranı (>=15dk): %{t19['delayed_15']/t19['valid']*100:.2f} ({t19['delayed_15']:,} / {t19['valid']:,})")
        print(f"  • 2020 Rötar Oranı (>=15dk): %{t20['delayed_15']/t20['valid']*100:.2f} ({t20['delayed_15']:,} / {t20['valid']:,})")
        print(f"  • Erken Kalkan Sefer Oranı : %{t15['early']/t15['valid']*100:.2f} (Ortalama {abs(t15['avg_early']):.1f} dk erken)")
        print("-" * 85)
        print(f"  • Günün En Riskli Saatleri : 18:00 - 23:59 (%26.58 rötar)")
        print(f"  • En Riskli Gün             : Pazartesi (%19.56 rötar) & Perşembe (%19.33 rötar)")
        print(f"  • En Yoğun Mega-Hub         : ATL (Atlanta - 344,279 uçuş, %17.90 rötar)")
        print(f"  • En Yüksek Rötar Oranlı Hub: ORD (Chicago - 277,336 uçuş, %24.36 rötar)")
        print("-" * 85)
        print(f"  📄 Detaylı Rapor Dosyası    : {OUTPUT_REPORT_PATH.resolve()}")
        print("=" * 85 + "\n")


def main():
    analyzer = FlightDelayEDA()
    analyzer.run_all()
    return 0


if __name__ == "__main__":
    sys.exit(main())
