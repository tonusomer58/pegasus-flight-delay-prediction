#!/usr/bin/env python3
"""
scripts/preprocess.py
---------------------
Pegasus Uçuş Rötar Tespiti - 3. Aşama: Veri Ön İşleme ve Özellik Mühendisliği.

Bu betik; 2015 (tam yıl), 2019 (Ocak) ve 2020 (Ocak) uçuş veri kümelerini
DuckDB motoru kullanarak yüksek performansla temizler, şemalarını ortaklaştırır,
havacılık alanına özgü yeni öznitelikler (feature engineering) üretir ve
makine öğrenmesi modellerine hazır şekilde 'data/processed/clean_flights.parquet'
olarak disk/RAM optimizasyonlu (ZSTD sıkıştırmalı) biçimde kaydeder.

Özellikler & Adımlar:
1. Veri Temizleme & Süzme (Filtering):
   - İptal edilen (CANCELLED = 1) ve yönlendirilen (DIVERTED = 1) uçuşların elenmesi.
   - Eksik (null) gecikme değerlerinin (DEP_DELAY veya DEP_DEL15) temizlenmesi.
2. Şema Birleştirme (Schema Standardisation):
   - flights.csv (2015), Jan_2019_ontime.csv, Jan_2020_ontime.csv ortak kolon hizalaması.
   - 5 haneli DOT havalimanı kodlarının IATA 3 harfli kodlara dönüştürülmesi (reconciliation).
   - İkili hedef değişken: is_delayed (DEP_DELAY >= 15 veya DEP_DEL15 == 1 ? 1 : 0).
3. Havacılık Odaklı Özellik Mühendisliği (Aviation Domain Feature Engineering):
   - Döngüsel Zaman Özellikleri: dep_hour_sin, dep_hour_cos, day_sin, day_cos.
   - Havalimanı Saatlik Yoğunluk İndeksi: origin_hourly_congest (aynı gün, saat ve meydandaki kalkış sayısı).
   - Veri Sızıntısı Önlemli Hedef Kodlama (Leakage-Free Target Encoding):
     Leave-One-Out (LOO) + Bayesian m-smoothing (m=10) ile origin_delay_rate ve carrier_delay_rate.
   - Mevsimsel & Slot Özellikleri: is_weekend (Cumartesi/Pazar), is_peak_hour (07:00-09:59 & 17:00-20:59).
4. Depolama & Doğrulama:
   - ZSTD sıkıştırmalı Parquet çıktısı.
   - Bellek (RAM), disk boyutu, satır/sütun ve sınıf dağılımı metriklerinin raporlanması.
"""

import argparse
import io
import logging
import os
import sys
import time
from pathlib import Path

import duckdb
import psutil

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
logger = logging.getLogger("preprocess")

# Proje dizinleri
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DEFAULT_OUTPUT_PARQUET = DATA_PROCESSED_DIR / "clean_flights.parquet"
DEFAULT_REGRESSION_PARQUET = DATA_PROCESSED_DIR / "delay_regression_matrix.parquet"

FLIGHTS_2015_PATH = DATA_RAW_DIR / "flights.csv"
JAN_2019_PATH = DATA_RAW_DIR / "Jan_2019_ontime.csv"
JAN_2020_PATH = DATA_RAW_DIR / "Jan_2020_ontime.csv"


class FlightDataPreprocessor:
    """DuckDB tabanlı, yüksek verimli uçuş veri ön işleme ve özellik mühendisliği sınıfı."""

    def __init__(
        self,
        output_path: Path = DEFAULT_OUTPUT_PARQUET,
        regression_output_path: Path = DEFAULT_REGRESSION_PARQUET,
        threads: int = 4,
        memory_limit: str = "6GB",
    ):
        self.output_path = Path(output_path)
        self.regression_output_path = Path(regression_output_path)
        self.threads = threads
        self.memory_limit = memory_limit
        self.con = duckdb.connect(database=":memory:")
        self.process = psutil.Process(os.getpid())

    def _get_ram_usage_mb(self) -> float:
        """Mevcut Python ve DuckDB süreç bellek kullanımını (RSS) MB cinsinden döner."""
        return self.process.memory_info().rss / (1024 * 1024)

    def run(self):
        """Tüm ön işleme adımlarını sırasıyla yürütür."""
        total_start_time = time.time()
        initial_ram = self._get_ram_usage_mb()

        logger.info("=" * 70)
        logger.info("🛫 PEGASUS UÇUŞ RÖTAR TESPİTİ - VERİ ÖN İŞLEME & ÖZELLİK MÜHENDİSLİĞİ")
        logger.info("=" * 70)
        logger.info("DuckDB Sürümü: %s | Konfigürasyon: Threads=%d, MemoryLimit=%s", duckdb.__version__, self.threads, self.memory_limit)
        logger.info("Başlangıç Bellek Tüketimi: %.2f MB", initial_ram)

        # DuckDB optimizasyon ayarları
        self.con.execute(f"PRAGMA threads={self.threads};")
        self.con.execute(f"PRAGMA memory_limit='{self.memory_limit}';")
        self.con.execute("PRAGMA preserve_insertion_order=false;")

        # Adım 1: Havalimanı Kod Hizalaması (5-digit DOT -> 3-letter IATA)
        self._build_airport_reconciliation_map()

        # Adım 2: Ham Veri Süzme ve Şema Standardizasyonu
        self._standardize_and_filter_datasets()

        # Adım 3: Veri Sızıntısız Hedef Kodlama İstatistikleri
        self._build_target_encoding_stats()

        # Adım 4: Özellik Mühendisliği ve Parquet Olarak Kaydetme (dep_delay >= 0 kırpılmış)
        self._export_feature_engineered_parquet()

        # Adım 4b: Çoklu Regresyon ve Kuantil Regresyon İçin Özel Eğitim Matrisi Oluşturma
        self._export_regression_training_matrix()

        # Adım 5: Doğrulama ve İstatistiksel Raporlama
        self._report_metrics_and_summary(total_start_time, initial_ram)

    def _build_airport_reconciliation_map(self):
        """2015 verisinde karşılaşılan 5 haneli DOT ID kodlarını 3 harfli IATA kodlarına dönüştürmek için harita oluşturur."""
        logger.info("1/5: Havalimanı kod mutabakat haritası oluşturuluyor...")
        t0 = time.time()

        self.con.execute(f"""
            CREATE TEMPORARY TABLE airport_map AS
            SELECT DISTINCT CAST(ORIGIN_AIRPORT_ID AS VARCHAR) AS airport_id, ORIGIN AS iata_code
            FROM read_csv_auto('{JAN_2019_PATH.as_posix()}')
            UNION
            SELECT DISTINCT CAST(DEST_AIRPORT_ID AS VARCHAR) AS airport_id, DEST AS iata_code
            FROM read_csv_auto('{JAN_2019_PATH.as_posix()}')
            UNION
            SELECT DISTINCT CAST(ORIGIN_AIRPORT_ID AS VARCHAR) AS airport_id, ORIGIN AS iata_code
            FROM read_csv_auto('{JAN_2020_PATH.as_posix()}')
            UNION
            SELECT DISTINCT CAST(DEST_AIRPORT_ID AS VARCHAR) AS airport_id, DEST AS iata_code
            FROM read_csv_auto('{JAN_2020_PATH.as_posix()}')
            UNION VALUES 
                ('13541', 'NBN'), 
                ('15497', 'VLD'), 
                ('11315', 'DVL'), 
                ('10154', 'AGS');
        """)

        count = self.con.execute("SELECT COUNT(*) FROM airport_map").fetchone()[0]
        logger.info("✓ Havalimanı kod haritası hazırlandı (%d referans eşleşmesi, %.2fs).", count, time.time() - t0)

    def _standardize_and_filter_datasets(self):
        """2015, 2019 ve 2020 veri kümelerini ortak sütunlar ve filtreler altında birleştirir."""
        logger.info("2/5: Veri kümeleri süzülüyor ve şema standardizasyonu yapılıyor...")
        t0 = time.time()

        # CANCELLED = 1 ve DIVERTED = 1 olanlar elenir.
        # Null olan gecikme değerleri elenir.
        # dep_hour: 2015 için SCHEDULED_DEPARTURE'dan; 2019/2020 için DEP_TIME_BLK'den üretilir.
        self.con.execute(f"""
            CREATE TEMPORARY TABLE flights_standardized AS
            -- 2015 Verisi (Tam Yıl)
            SELECT 
                CAST(YEAR AS INT) AS year,
                CAST(MONTH AS INT) AS month,
                CAST(DAY AS INT) AS day,
                CAST(DAY_OF_WEEK AS INT) AS day_of_week,
                CAST(FLOOR(TRY_CAST(SCHEDULED_DEPARTURE AS INT) / 100) AS INT) % 24 AS dep_hour,
                CAST(AIRLINE AS VARCHAR) AS carrier,
                CAST(FLIGHT_NUMBER AS BIGINT) AS flight_num,
                COALESCE(NULLIF(TRIM(TAIL_NUMBER), ''), 'UNKNOWN') AS tail_num,
                COALESCE(m_orig.iata_code, f.ORIGIN_AIRPORT) AS origin,
                COALESCE(m_dest.iata_code, f.DESTINATION_AIRPORT) AS dest,
                CAST(DISTANCE AS DOUBLE) AS distance,
                CAST(DEPARTURE_DELAY AS DOUBLE) AS raw_dep_delay,
                GREATEST(CAST(DEPARTURE_DELAY AS DOUBLE), 0.0) AS dep_delay,
                CASE WHEN DEPARTURE_DELAY >= 15 THEN 1 ELSE 0 END AS is_delayed
            FROM read_csv_auto('{FLIGHTS_2015_PATH.as_posix()}') f
            LEFT JOIN airport_map m_orig ON CAST(f.ORIGIN_AIRPORT AS VARCHAR) = m_orig.airport_id
            LEFT JOIN airport_map m_dest ON CAST(f.DESTINATION_AIRPORT AS VARCHAR) = m_dest.airport_id
            WHERE CANCELLED = 0 
              AND DIVERTED = 0 
              AND DEPARTURE_DELAY IS NOT NULL
              AND SCHEDULED_DEPARTURE IS NOT NULL

            UNION ALL

            -- 2019 Verisi (Ocak)
            SELECT 
                2019 AS year,
                1 AS month,
                CAST(DAY_OF_MONTH AS INT) AS day,
                CAST(DAY_OF_WEEK AS INT) AS day_of_week,
                CASE 
                    WHEN DEP_TIME_BLK = '0001-0559' THEN 
                        CASE 
                            WHEN TRY_CAST(SUBSTR(LPAD(DEP_TIME, 4, '0'), 1, 2) AS INT) BETWEEN 0 AND 5 
                            THEN TRY_CAST(SUBSTR(LPAD(DEP_TIME, 4, '0'), 1, 2) AS INT)
                            ELSE 5 
                        END
                    ELSE TRY_CAST(SUBSTR(DEP_TIME_BLK, 1, 2) AS INT)
                END AS dep_hour,
                CAST(OP_UNIQUE_CARRIER AS VARCHAR) AS carrier,
                CAST(OP_CARRIER_FL_NUM AS BIGINT) AS flight_num,
                COALESCE(NULLIF(TRIM(TAIL_NUM), ''), 'UNKNOWN') AS tail_num,
                CAST(ORIGIN AS VARCHAR) AS origin,
                CAST(DEST AS VARCHAR) AS dest,
                CAST(DISTANCE AS DOUBLE) AS distance,
                NULL::DOUBLE AS raw_dep_delay,
                NULL::DOUBLE AS dep_delay,
                CAST(DEP_DEL15 AS INT) AS is_delayed
            FROM read_csv_auto('{JAN_2019_PATH.as_posix()}')
            WHERE CANCELLED = 0 
              AND DIVERTED = 0 
              AND DEP_DEL15 IS NOT NULL
              AND DEP_TIME_BLK IS NOT NULL

            UNION ALL

            -- 2020 Verisi (Ocak)
            SELECT 
                2020 AS year,
                1 AS month,
                CAST(DAY_OF_MONTH AS INT) AS day,
                CAST(DAY_OF_WEEK AS INT) AS day_of_week,
                CASE 
                    WHEN DEP_TIME_BLK = '0001-0559' THEN 
                        CASE 
                            WHEN TRY_CAST(SUBSTR(LPAD(DEP_TIME, 4, '0'), 1, 2) AS INT) BETWEEN 0 AND 5 
                            THEN TRY_CAST(SUBSTR(LPAD(DEP_TIME, 4, '0'), 1, 2) AS INT)
                            ELSE 5 
                        END
                    ELSE TRY_CAST(SUBSTR(DEP_TIME_BLK, 1, 2) AS INT)
                END AS dep_hour,
                CAST(OP_UNIQUE_CARRIER AS VARCHAR) AS carrier,
                CAST(OP_CARRIER_FL_NUM AS BIGINT) AS flight_num,
                COALESCE(NULLIF(TRIM(TAIL_NUM), ''), 'UNKNOWN') AS tail_num,
                CAST(ORIGIN AS VARCHAR) AS origin,
                CAST(DEST AS VARCHAR) AS dest,
                CAST(DISTANCE AS DOUBLE) AS distance,
                NULL::DOUBLE AS raw_dep_delay,
                NULL::DOUBLE AS dep_delay,
                CAST(DEP_DEL15 AS INT) AS is_delayed
            FROM read_csv_auto('{JAN_2020_PATH.as_posix()}')
            WHERE CANCELLED = 0 
              AND DIVERTED = 0 
              AND DEP_DEL15 IS NOT NULL
              AND DEP_TIME_BLK IS NOT NULL;
        """)

        row_count = self.con.execute("SELECT COUNT(*) FROM flights_standardized").fetchone()[0]
        logger.info("✓ Temizlenmiş ve birleştirilmiş uçuş sayısı: %s satır (%.2fs)", f"{row_count:,}", time.time() - t0)

    def _build_target_encoding_stats(self):
        """Veri sızıntısını önleyen Hedef Kodlama (Target Encoding) için küme istatistiklerini hesaplar."""
        logger.info("3/5: Hedef kodlama (Target Encoding) toplamları çıkarılıyor...")
        t0 = time.time()

        self.con.execute("""
            -- Global ortalama rötar oranı
            CREATE TEMPORARY TABLE global_target_stats AS
            SELECT AVG(is_delayed) AS global_mean FROM flights_standardized;

            -- ORIGIN bazlı toplamlar
            CREATE TEMPORARY TABLE origin_target_stats AS
            SELECT 
                origin,
                SUM(is_delayed) AS origin_delay_sum,
                COUNT(*) AS origin_flight_cnt
            FROM flights_standardized
            GROUP BY origin;

            -- CARRIER bazlı toplamlar
            CREATE TEMPORARY TABLE carrier_target_stats AS
            SELECT 
                carrier,
                SUM(is_delayed) AS carrier_delay_sum,
                COUNT(*) AS carrier_flight_cnt
            FROM flights_standardized
            GROUP BY carrier;
        """)

        global_mean = self.con.execute("SELECT global_mean FROM global_target_stats").fetchone()[0]
        logger.info("✓ Hedef istatistikleri hesaplandı. Global Rötar Oranı (Prior): %.4f (%.2fs)", global_mean, time.time() - t0)

    def _export_feature_engineered_parquet(self):
        """Aviation domain özelliklerini hesaplar ve doğrudan ZSTD Parquet formatında diske yazar."""
        logger.info("4/5: Özellik mühendisliği uygulanıyor ve Parquet dosyası oluşturuluyor...")
        t0 = time.time()

        self.output_path.parent.mkdir(parents=True, exist_ok=True)

        # DuckDB Streaming COPY TO Parquet
        # Leave-One-Out Smoothing Formülü:
        # TE_i = ((Sum_Target - Target_i) + m * Global_Prior) / ((Count - 1) + m)
        self.con.execute(f"""
            COPY (
                SELECT 
                    f.year,
                    f.month,
                    f.day,
                    f.day_of_week,
                    f.dep_hour,
                    f.carrier,
                    f.flight_num,
                    f.tail_num,
                    f.origin,
                    f.dest,
                    f.distance,
                    f.dep_delay,
                    f.is_delayed,
                    -- Döngüsel Zaman Özellikleri (Cyclic Time Features)
                    ROUND(SIN(2.0 * PI() * f.dep_hour / 24.0), 6) AS dep_hour_sin,
                    ROUND(COS(2.0 * PI() * f.dep_hour / 24.0), 6) AS dep_hour_cos,
                    ROUND(SIN(2.0 * PI() * f.day_of_week / 7.0), 6) AS day_sin,
                    ROUND(COS(2.0 * PI() * f.day_of_week / 7.0), 6) AS day_cos,
                    -- Mevsimsel ve Slot Bilgisi
                    CASE WHEN f.day_of_week IN (6, 7) THEN 1 ELSE 0 END AS is_weekend,
                    CASE WHEN (f.dep_hour BETWEEN 7 AND 9) OR (f.dep_hour BETWEEN 17 AND 20) THEN 1 ELSE 0 END AS is_peak_hour,
                    -- Havalimanı Yoğunluk İndeksi (Airport Hourly Congestion Index)
                    COUNT(*) OVER (PARTITION BY f.year, f.month, f.day, f.origin, f.dep_hour) AS origin_hourly_congest,
                    -- Veri Sızıntısız Hedef Kodlama (Bayesian m-smoothing, m=10)
                    ROUND(
                        ((COALESCE(ots.origin_delay_sum, 0) - f.is_delayed) + 10.0 * g.global_mean) / 
                        (GREATEST(COALESCE(ots.origin_flight_cnt, 0) - 1, 0) + 10.0),
                        4
                    ) AS origin_delay_rate,
                    ROUND(
                        ((COALESCE(cts.carrier_delay_sum, 0) - f.is_delayed) + 10.0 * g.global_mean) / 
                        (GREATEST(COALESCE(cts.carrier_flight_cnt, 0) - 1, 0) + 10.0),
                        4
                    ) AS carrier_delay_rate
                FROM flights_standardized f
                CROSS JOIN global_target_stats g
                LEFT JOIN origin_target_stats ots ON f.origin = ots.origin
                LEFT JOIN carrier_target_stats cts ON f.carrier = cts.carrier
            ) TO '{self.output_path.as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD);
        """)

        logger.info("✓ Parquet dosyası diske başarıyla yazıldı (%.2fs): %s", time.time() - t0, self.output_path)

    def _export_regression_training_matrix(self):
        """
        Sürekli gecikme dakikası (dep_delay >= 0) ve Kuantil Regresyon modelleri için
        tarife tamponu (schedule padding < -3 dk) ve ekstrem IROP uç değerlerinden (>150 dk)
        arındırılmış operasyonel rota-slot kohort eğitim matrisini üretir.
        """
        logger.info("4b/5: Regresyon ve Kuantil modelleri için özel eğitim matrisi oluşturuluyor...")
        t0 = time.time()

        self.regression_output_path.parent.mkdir(parents=True, exist_ok=True)

        self.con.execute(f"""
            COPY (
                WITH enriched_2015 AS (
                    SELECT
                        f.origin,
                        f.carrier,
                        f.dep_hour,
                        f.day_of_week,
                        f.distance,
                        f.raw_dep_delay,
                        f.dep_delay,
                        ROUND(SIN(2.0 * PI() * f.dep_hour / 24.0), 6) AS dep_hour_sin,
                        ROUND(COS(2.0 * PI() * f.dep_hour / 24.0), 6) AS dep_hour_cos,
                        ROUND(SIN(2.0 * PI() * f.day_of_week / 7.0), 6) AS day_sin,
                        ROUND(COS(2.0 * PI() * f.day_of_week / 7.0), 6) AS day_cos,
                        CASE WHEN f.day_of_week IN (6, 7) THEN 1 ELSE 0 END AS is_weekend,
                        CASE WHEN (f.dep_hour BETWEEN 7 AND 9) OR (f.dep_hour BETWEEN 17 AND 20) THEN 1 ELSE 0 END AS is_peak_hour,
                        COUNT(*) OVER (PARTITION BY f.year, f.month, f.day, f.origin, f.dep_hour) AS origin_hourly_congest,
                        ROUND(
                            ((COALESCE(ots.origin_delay_sum, 0) - f.is_delayed) + 10.0 * g.global_mean) /
                            (GREATEST(COALESCE(ots.origin_flight_cnt, 0) - 1, 0) + 10.0),
                            4
                        ) AS origin_delay_rate,
                        ROUND(
                            ((COALESCE(cts.carrier_delay_sum, 0) - f.is_delayed) + 10.0 * g.global_mean) /
                            (GREATEST(COALESCE(cts.carrier_flight_cnt, 0) - 1, 0) + 10.0),
                            4
                        ) AS carrier_delay_rate
                    FROM flights_standardized f
                    CROSS JOIN global_target_stats g
                    LEFT JOIN origin_target_stats ots ON f.origin = ots.origin
                    LEFT JOIN carrier_target_stats cts ON f.carrier = cts.carrier
                    WHERE f.raw_dep_delay IS NOT NULL
                )
                SELECT
                    origin,
                    carrier,
                    dep_hour,
                    day_of_week,
                    AVG(dep_hour_sin) AS dep_hour_sin,
                    AVG(dep_hour_cos) AS dep_hour_cos,
                    AVG(day_sin) AS day_sin,
                    AVG(day_cos) AS day_cos,
                    MAX(is_weekend) AS is_weekend,
                    MAX(is_peak_hour) AS is_peak_hour,
                    ROUND(AVG(distance), 2) AS distance,
                    ROUND(AVG(origin_hourly_congest), 2) AS origin_hourly_congest,
                    ROUND(AVG(origin_delay_rate), 4) AS origin_delay_rate,
                    ROUND(AVG(carrier_delay_rate), 4) AS carrier_delay_rate,
                    ROUND(AVG(LEAST(dep_delay, 150.0)), 4) AS dep_delay,
                    COUNT(*) AS cohort_flights
                FROM enriched_2015
                WHERE raw_dep_delay >= -3.0
                GROUP BY
                    origin,
                    dep_hour,
                    day_of_week,
                    carrier,
                    CAST(ROUND(distance / 100.0) * 100 AS INT)
                HAVING COUNT(*) >= 35
            ) TO '{self.regression_output_path.as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD);
        """)

        reg_rows = self.con.execute(f"SELECT COUNT(*) FROM read_parquet('{self.regression_output_path.as_posix()}')").fetchone()[0]
        logger.info(
            "✓ Regresyon özel eğitim matrisi diske yazıldı (%s kohort satırı, %.2fs): %s",
            f"{reg_rows:,}",
            time.time() - t0,
            self.regression_output_path,
        )

    def _report_metrics_and_summary(self, total_start_time: float, initial_ram: float):
        """Oluşan Parquet dosyasını okuyarak satır/sütun, boyut, bellek ve dağılım metriklerini doğrular."""
        logger.info("5/5: Nihai veri kümesi doğrulanıyor ve metrikler özetleniyor...")

        final_ram = self._get_ram_usage_mb()
        file_size_bytes = os.path.getsize(self.output_path)
        file_size_mb = file_size_bytes / (1024 * 1024)

        # Parquet meta analizi
        desc_df = self.con.execute(f"DESCRIBE SELECT * FROM read_parquet('{self.output_path.as_posix()}')").df()
        column_count = len(desc_df)
        
        counts = self.con.execute(f"""
            SELECT 
                COUNT(*) as total_rows,
                SUM(CASE WHEN is_delayed = 1 THEN 1 ELSE 0 END) as delayed_rows,
                SUM(CASE WHEN is_delayed = 0 THEN 1 ELSE 0 END) as on_time_rows,
                AVG(is_delayed) * 100.0 as delay_pct,
                AVG(origin_hourly_congest) as avg_congest,
                MAX(origin_hourly_congest) as max_congest,
                COUNT(dep_delay) as cont_rows,
                MIN(dep_delay) as min_dep_delay,
                AVG(dep_delay) as avg_dep_delay,
                MAX(dep_delay) as max_dep_delay
            FROM read_parquet('{self.output_path.as_posix()}')
        """).fetchone()

        total_rows = counts[0]
        delayed_rows = counts[1]
        on_time_rows = counts[2]
        delay_pct = counts[3]
        avg_congest = counts[4]
        max_congest = counts[5]
        cont_rows = counts[6]
        min_dep_delay = counts[7]
        avg_dep_delay = counts[8]
        max_dep_delay = counts[9]

        reg_stats = self.con.execute(f"""
            SELECT COUNT(*), MIN(dep_delay), AVG(dep_delay), MAX(dep_delay)
            FROM read_parquet('{self.regression_output_path.as_posix()}')
        """).fetchone()

        # Örnek 3 satır
        sample_df = self.con.execute(f"""
            SELECT 
                year, month, day, carrier, origin, dest, dep_hour, 
                origin_hourly_congest, dep_delay, origin_delay_rate, carrier_delay_rate, is_delayed
            FROM read_parquet('{self.output_path.as_posix()}')
            LIMIT 3
        """).df()

        total_elapsed = time.time() - total_start_time

        # Konsol Çıktısı (Formatlı ve Zengin Rapor)
        print("\n" + "=" * 75)
        print("📊 AŞAMA 3 - VERİ ÖN İŞLEME VE ÖZELLİK MÜHENDİSLİĞİ SONUÇ RAPORU")
        print("=" * 75)
        print(f"📁 Ana Çıktı Dosyası       : {self.output_path}")
        print(f"📁 Regresyon Matrisi       : {self.regression_output_path} ({reg_stats[0]:,} kohort)")
        print(f"💾 Parquet Disk Boyutu     : {file_size_mb:.2f} MB ({file_size_bytes:,} bayt)")
        print(f"📏 Toplam Satır Sayısı     : {total_rows:,} uçuş")
        print(f"📋 Toplam Sütun Sayısı     : {column_count} öznitelik")
        print(f"🧠 Bellek (RAM) Kullanımı   : Başlangıç: {initial_ram:.2f} MB | Bitiş: {final_ram:.2f} MB (Fark: +{final_ram - initial_ram:.2f} MB)")
        print(f"⏱️ Toplam İşlem Süresi     : {total_elapsed:.2f} saniye")
        print("-" * 75)
        print("🎯 SÜREKLİ GECİKME HEDEFİ (dep_delay >= 0 Kırpılmış) & SINIF DAĞILIMI:")
        print(f"   • Sürekli Rötar Kaydı    : {cont_rows:,} uçuş (Min: {min_dep_delay:.1f} dk | Ort: {avg_dep_delay:.2f} dk | Maks: {max_dep_delay:.1f} dk)")
        print(f"   • Regresyon Özel Matrisi : {reg_stats[0]:,} tarife kohortu (Min: {reg_stats[1]:.1f} dk | Ort: {reg_stats[2]:.2f} dk | Maks: {reg_stats[3]:.1f} dk)")
        print(f"   • Zamanında / Erken (0)  : {on_time_rows:,} (%{100.0 - delay_pct:.2f})")
        print(f"   • Gecikmeli (>=15 dk, 1) : {delayed_rows:,} (%{delay_pct:.2f})")
        print("-" * 75)
        print("🛫 HAVALİMANI YOĞUNLUK İNDEKSİ (origin_hourly_congest):")
        print(f"   • Ortalama Saatlik Kalkış: {avg_congest:.2f} sefer/saat")
        print(f"   • Maksimum Saatlik Kalkış: {max_congest} sefer/saat (ORD / ATL Mega-Hubs)")
        print("-" * 75)
        print("🧬 OLUŞTURULAN TÜM SÜTUNLAR VE VERİ TİPLERİ:")
        for idx, row in desc_df.iterrows():
            print(f"   {idx+1:2d}. {row['column_name']:<22} : {row['column_type']}")
        print("-" * 75)
        print("🔍 ÖRNEK GÖZLEMLER (İlk 3 Satır):")
        print(sample_df.to_string(index=False))
        print("=" * 75 + "\n")


def main():
    parser = argparse.ArgumentParser(description="Pegasus Uçuş Rötar Tespiti - Veri Ön İşleme & Özellik Mühendisliği")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PARQUET, help="Çıktı Parquet dosya yolu")
    parser.add_argument("--regression-output", type=Path, default=DEFAULT_REGRESSION_PARQUET, help="Regresyon özel matrisi Parquet dosya yolu")
    parser.add_argument("--threads", type=int, default=4, help="DuckDB paralel çalışan iş parçacığı sayısı")
    parser.add_argument("--memory-limit", type=str, default="6GB", help="DuckDB maksimum bellek limiti")

    args = parser.parse_args()

    preprocessor = FlightDataPreprocessor(
        output_path=args.output,
        regression_output_path=args.regression_output,
        threads=args.threads,
        memory_limit=args.memory_limit,
    )
    preprocessor.run()


if __name__ == "__main__":
    main()
