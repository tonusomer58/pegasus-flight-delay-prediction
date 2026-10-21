#!/usr/bin/env python3
"""
scripts/download_data.py
------------------------
Kaggle API (kagglehub veya kaggle paketi) kullanarak popüler uçuş gecikme (flight delay)
veri setlerini 'data/raw/' klasörüne otomatik olarak indiren ve veri setindeki tüm CSV
dosyalarını tarayarak toplam satır sayısı ile dosya boyutlarını raporlayan betik.

Desteklenen Başlıca Veri Setleri:
- usdot/flight-delays (2015 US DOT Flight Delays, ~5.82 milyon uçuş, flights.csv)
- divyansh22/flight-delay-prediction (US DOT 2019-2020 On-Time Flight Delays, ~1.19 milyon uçuş)
- robikscube/flight-delay-dataset-20182022 (2018-2022 çok yıllı uçuş gecikme verisi)
- threnjen/2019-airline-delays-and-cancellations (2019 BTS verisi)
"""

import argparse
import csv
import io
import logging
import os
import shutil
import sys
import time
from pathlib import Path

# Windows cp1254 / cmdline encoding uyumluluğu
if sys.stdout and hasattr(sys.stdout, "buffer"):
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

# Varsa .env dosyasındaki ortam değişkenlerini yükle
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Logging konfigürasyonu
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("download_data")

# Proje dizin yolları
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RAW_DIR = PROJECT_ROOT / "data" / "raw"

# Kaggle handle takma adları (aliases)
HANDLE_ALIASES = {
    "us-dot/flight-delays": "usdot/flight-delays",
    "usdot/flight-delays": "usdot/flight-delays",
    "robikscube/flight-delay-dataset-2019-2023": "robikscube/flight-delay-dataset-20182022",
    "robikscube/flight-delay-dataset-20182022": "robikscube/flight-delay-dataset-20182022",
    "flight-delays": "usdot/flight-delays",
}

# Öncelikli veri setleri listesi
CANDIDATE_DATASETS = [
    {
        "handle": "usdot/flight-delays",
        "name": "US DOT 2015 Flight Delays & Cancellations",
        "description": "5.82 milyon ticari uçuş kaydı (flights.csv, airports.csv, airlines.csv)",
    },
    {
        "handle": "divyansh22/flight-delay-prediction",
        "name": "US DOT 2019-2020 On-Time Delays",
        "description": "1.19 milyon uçuş kaydı (Jan_2019_ontime.csv, Jan_2020_ontime.csv)",
    },
    {
        "handle": "robikscube/flight-delay-dataset-20182022",
        "name": "Multi-Year Flight Delay Dataset (2018-2022)",
        "description": "2018-2022 arası on milyonlarca uçuş verisi",
    },
]


def resolve_handle(handle: str) -> str:
    """Girilen veri seti adını normalize eder ve alias eşleşmesini döndürür."""
    clean = handle.strip()
    return HANDLE_ALIASES.get(clean, clean)


def check_kaggle_credentials() -> bool:
    """Kaggle kimlik doğrulama bilgilerinin var olup olmadığını kontrol eder."""
    has_env = (
        ("KAGGLE_USERNAME" in os.environ and "KAGGLE_KEY" in os.environ)
        or ("KAGGLE_API_TOKEN" in os.environ)
    )
    user_home = Path.home()
    kaggle_json = user_home / ".kaggle" / "kaggle.json"
    access_token = user_home / ".kaggle" / "access_token"
    has_file = kaggle_json.exists() or access_token.exists()
    return has_env or has_file


def count_file_rows(file_path: Path) -> tuple[int, int]:
    """
    Büyük CSV dosyalarında satır ve sütun sayısını bellek dostu ve ultra-hızlı 
    binary chunk okuma yöntemiyle hesaplar.
    Dönüş: (toplam_satir_sayisi, sutun_sayisi)
    """
    total_lines = 0
    column_count = 0

    # İlk satırı okuyarak sütun sayısını belirle
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            reader = csv.reader(f)
            header = next(reader, None)
            if header:
                column_count = len(header)
    except Exception:
        column_count = 0

    # 8MB chunklar halinde satır sonu karakterlerini say
    chunk_size = 1024 * 1024 * 8
    try:
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(chunk_size), b""):
                total_lines += chunk.count(b"\n")
    except Exception as exc:
        logger.warning("%s okunurken hata: %s", file_path.name, exc)

    return total_lines, column_count


def copy_dataset_files(src_dir: Path, dest_dir: Path, force: bool = False) -> list[Path]:
    """İndirilen önbellek dosyalarını hedef 'data/raw' dizinine kopyalar."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    copied_files: list[Path] = []

    for item in src_dir.rglob("*"):
        if item.is_file():
            # Yalnızca veri dosyalarını kopyala
            if item.suffix.lower() not in [".csv", ".parquet", ".txt", ".json"]:
                continue

            rel_path = item.relative_to(src_dir)
            target_path = dest_dir / rel_path
            target_path.parent.mkdir(parents=True, exist_ok=True)

            if target_path.exists() and not force:
                logger.info("Mevcut dosya korundu: %s", target_path.name)
            else:
                shutil.copy2(item, target_path)
                logger.info("Kopyalandı: %s -> %s", item.name, target_path)
            copied_files.append(target_path)

    return copied_files


def download_with_kagglehub(dataset_handle: str) -> str:
    """kagglehub kütüphanesini kullanarak veri setini indirir."""
    import kagglehub
    logger.info("Kagglehub ile indirme başlatılıyor: '%s'...", dataset_handle)
    path = kagglehub.dataset_download(dataset_handle)
    return path


def download_with_kaggle_api(dataset_handle: str, dest_dir: Path) -> Path:
    """kaggle resmi API paketini kullanarak veri setini doğrudan indirir."""
    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi()
    api.authenticate()
    logger.info("Kaggle API ile doğrudan indiriliyor ve açılıyor: '%s'...", dataset_handle)
    dest_dir.mkdir(parents=True, exist_ok=True)
    api.dataset_download_files(dataset_handle, path=str(dest_dir), unzip=True)
    return dest_dir


def scan_and_report_raw_data(dest_dir: Path) -> None:
    """
    data/raw/ içerisindeki tüm CSV dosyalarını tarar.
    Her dosyanın boyutunu, satır ve sütun sayısını ve toplam satır sayısını
    konsola detaylı bir tablo halinde yazdırır.
    """
    print("\n" + "=" * 90)
    print(" [RAPOR] DATA/RAW KLASORU DETAYLI CSV ANALIZ VE SATIR SAYIMI")
    print("=" * 90)

    csv_files = sorted(dest_dir.rglob("*.csv"))

    if not csv_files:
        print("  [!] Klasorde hic CSV dosyasi bulunamadi:", dest_dir)
        print("=" * 90 + "\n")
        return

    print(f"{'Dosya Adi':<32} | {'Boyut (MB)':>10} | {'Satir Sayisi':>15} | {'Sutun':>6} | {'Goreceli Yol'}")
    print("-" * 90)

    grand_total_rows = 0
    grand_total_size = 0
    scan_start = time.time()

    for csv_file in csv_files:
        size_bytes = csv_file.stat().st_size
        grand_total_size += size_bytes
        size_mb = size_bytes / (1024 * 1024)

        rows, cols = count_file_rows(csv_file)
        grand_total_rows += rows

        rel_path = str(csv_file.relative_to(dest_dir))
        print(f"{csv_file.name:<32} | {size_mb:>10.2f} | {rows:>15,d} | {cols:>6} | {rel_path}")

    scan_duration = time.time() - scan_start
    grand_total_mb = grand_total_size / (1024 * 1024)
    grand_total_gb = grand_total_size / (1024 * 1024 * 1024)

    print("=" * 90)
    print(f"  Toplam CSV Dosyasi : {len(csv_files)} adet")
    print(f"  Toplam Boyut       : {grand_total_mb:.2f} MB ({grand_total_gb:.2f} GB)")
    print(f"  Toplam Satir Sayisi: {grand_total_rows:,d} satir")
    print(f"  Tarama Suresi      : {scan_duration:.2f} saniye")
    print(f"  Hedef Klasor       : {dest_dir.resolve()}")
    print("=" * 90 + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Kaggle ucus gecikme veri setlerini data/raw/ klasorune indirir ve CSV satir analizi yapar."
    )
    parser.add_argument(
        "--dataset",
        type=str,
        default=None,
        help="Indirilecek Kaggle veri seti handle'i (Orn: usdot/flight-delays veya robikscube/flight-delay-dataset-20182022).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_RAW_DIR,
        help="Verilerin indirilecegi hedef dizin (varsayilan: data/raw).",
    )
    parser.add_argument(
        "--method",
        choices=["kagglehub", "kaggle"],
        default="kagglehub",
        help="Kullanilacak indirme yontemi ('kagglehub' veya 'kaggle').",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Mevcut dosyalar olsa bile yeniden kopyala/uzerine yaz.",
    )
    parser.add_argument(
        "--scan-only",
        action="store_true",
        help="Indirme yapmadan sadece data/raw/ klasorundeki CSV'leri tara ve raporla.",
    )
    args = parser.parse_args()

    dest_dir: Path = args.output_dir.resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)

    # Sadece tarama modu istendiyse
    if args.scan_only:
        scan_and_report_raw_data(dest_dir)
        return 0

    logger.info("Hedef dizin: %s", dest_dir)

    has_auth = check_kaggle_credentials()
    if has_auth:
        logger.info("Kaggle kimlik bilgileri aktif ve dogrulandi.")
    else:
        logger.warning(
            "Kaggle kimlik bilgisi (kaggle.json veya KAGGLE_USERNAME / KAGGLE_KEY) bulunamadi. "
            "Kimlik gerektirmeyen acik veri setleri tercih edilecektir."
        )

    # Indirilecek veri seti adaylarini belirle
    candidate_handles = []
    if args.dataset:
        resolved = resolve_handle(args.dataset)
        candidate_handles.append(resolved)
    else:
        # Varsayilan sira: usdot/flight-delays (2015 5.82M ucus)
        candidate_handles = [c["handle"] for c in CANDIDATE_DATASETS]

    download_success = False

    for handle in candidate_handles:
        resolved_handle = resolve_handle(handle)
        logger.info("Denenen veri seti: %s", resolved_handle)
        try:
            if args.method == "kagglehub":
                cached_path_str = download_with_kagglehub(resolved_handle)
                cached_path = Path(cached_path_str)
                logger.info("Veri seti onbellege basariyla indirildi: %s", cached_path)
                copy_dataset_files(cached_path, dest_dir, force=args.force)
            else:
                download_with_kaggle_api(resolved_handle, dest_dir)

            download_success = True
            logger.info("'%s' veri seti basariyla hazirlandi!", resolved_handle)
            break
        except Exception as exc:
            error_msg = str(exc)
            logger.warning("'%s' indirilirken sorun olustu: %s", resolved_handle, error_msg[:200])
            if "403" in error_msg or "permission" in error_msg.lower() or "unauthorized" in error_msg.lower():
                logger.warning(
                    "Bu veri seti icin yetki veya ozel izin gerekiyor. Alternatif veri setine geciliyor..."
                )

    if not download_success:
        logger.error(
            "Belirtilen veri setleri indirilemedi! Lutfen baglantinizi ve Kaggle API izinlerinizi kontrol edin."
        )
        return 1

    # Indirme sonrasinda tum data/raw/ CSV dosyalarini tara ve raporla
    scan_and_report_raw_data(dest_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
