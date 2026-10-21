#!/usr/bin/env python3
"""
scripts/download_data.py
------------------------
Kaggle API (kagglehub veya kaggle paketi) kullanarak popüler uçuş gecikme (flight delay)
veri setlerini 'data/raw/' klasörüne otomatik olarak indiren betik.

Özellikler:
- Birincil olarak belirtilen veri setini (varsayılan: us-dot/flight-delays veya dengi) indirir.
- Kimlik doğrulama (Kaggle API token) gerektiren veri setlerinde hata alınması durumunda,
  kimlik doğrulaması gerektirmeyen denk popüler uçuş gecikme veri setine (divyansh22/flight-delay-prediction)
  otomatik ve güvenli geri dönüş (fallback) yapar.
- İndirilen verileri 'data/raw/' dizinine kopyalar ve doğrulama özeti sunar.
"""

import argparse
import logging
import os
import shutil
import sys
from pathlib import Path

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

# Popüler uçuş gecikmesi veri setleri listesi (öncelik sırasına göre)
CANDIDATE_DATASETS = [
    {
        "handle": "us-dot/flight-delays",
        "description": "2015 Flight Delays and Cancellations (US DOT) - Kaggle hesabı doğrulaması gerektirebilir.",
    },
    {
        "handle": "divyansh22/flight-delay-prediction",
        "description": "US DOT 2019-2020 On-Time Flight Delays & Prediction - Hızlı, açık erişim.",
    },
    {
        "handle": "threnjen/2019-airline-delays-and-cancellations",
        "description": "2019-2020 Airline Delays and Cancellations - Kapsamlı BTS veri seti.",
    }
]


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


def copy_dataset_files(src_dir: Path, dest_dir: Path, force: bool = False) -> list[Path]:
    """İndirilen önbellek dosyalarını hedef 'data/raw' dizinine kopyalar."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    copied_files: list[Path] = []

    for item in src_dir.rglob("*"):
        if item.is_file():
            # Dosyanın src_dir'e göre göreceli yolunu koru veya düz kopyala
            rel_path = item.relative_to(src_dir)
            target_path = dest_dir / rel_path
            target_path.parent.mkdir(parents=True, exist_ok=True)

            if target_path.exists() and not force:
                logger.info("Mevcut dosya atlandı (yeniden indirmek için --force kullanın): %s", target_path.name)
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
    logger.info("Kaggle API ile indiriliyor ve açılıyor: '%s'...", dataset_handle)
    dest_dir.mkdir(parents=True, exist_ok=True)
    api.dataset_download_files(dataset_handle, path=str(dest_dir), unzip=True)
    return dest_dir


def print_summary(dest_dir: Path) -> None:
    """data/raw klasöründeki dosyaların boyutlarını ve özetini yazdırır."""
    files = list(dest_dir.rglob("*.csv"))
    if not files:
        files = [p for p in dest_dir.rglob("*") if p.is_file()]

    print("\n" + "=" * 70)
    print(" Veri İndirme Tamamlandı - 'data/raw/' Klasör Özeti")
    print("=" * 70)
    total_size = 0
    for f in sorted(files):
        size_bytes = f.stat().st_size
        total_size += size_bytes
        size_mb = size_bytes / (1024 * 1024)
        print(f"  • {f.name:<35} | {size_mb:>8.2f} MB | {f.relative_to(dest_dir)}")
    print("-" * 70)
    print(f"  Toplam Dosya Sayısı: {len(files)}")
    print(f"  Toplam Boyut       : {total_size / (1024 * 1024):.2f} MB")
    print(f"  Klasör Yolu        : {dest_dir.resolve()}")
    print("=" * 70 + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Kaggle uçuş gecikme veri setlerini data/raw/ klasörüne otomatik indirir."
    )
    parser.add_argument(
        "--dataset",
        type=str,
        default=None,
        help="İndirilecek Kaggle veri seti handle'ı (Örn: us-dot/flight-delays).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_RAW_DIR,
        help="Verilerin indirileceği hedef dizin (varsayılan: data/raw).",
    )
    parser.add_argument(
        "--method",
        choices=["kagglehub", "kaggle"],
        default="kagglehub",
        help="Kullanılacak indirme yöntemi ('kagglehub' veya 'kaggle').",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Mevcut dosyalar olsa bile yeniden kopyala/üzerine yaz.",
    )
    args = parser.parse_args()

    dest_dir: Path = args.output_dir.resolve()
    logger.info("Hedef dizin: %s", dest_dir)

    has_auth = check_kaggle_credentials()
    if has_auth:
        logger.info("Kaggle kimlik bilgileri tespit edildi.")
    else:
        logger.warning(
            "Kaggle kimlik bilgisi (kaggle.json veya KAGGLE_USERNAME / KAGGLE_KEY) bulunamadı. "
            "Kimlik gerektirmeyen açık veri setleri tercih edilecektir."
        )

    # İndirilecek veri seti adaylarını belirle
    candidate_handles = []
    if args.dataset:
        candidate_handles.append(args.dataset)
    else:
        # Eğer kullanıcı özellikle belirtmediyse öncelik sırası:
        # 1. us-dot/flight-delays (eğer auth varsa doğrudan çalışır, yoksa fallback devreye girer)
        # 2. divyansh22/flight-delay-prediction (US DOT açık gecikme verisi)
        # 3. threnjen/2019-airline-delays-and-cancellations (kapsamlı gecikme verisi)
        candidate_handles = [c["handle"] for c in CANDIDATE_DATASETS]

    download_success = False
    downloaded_from_handle = None

    for handle in candidate_handles:
        logger.info("Denenen veri seti: %s", handle)
        try:
            if args.method == "kagglehub":
                cached_path_str = download_with_kagglehub(handle)
                cached_path = Path(cached_path_str)
                logger.info("Veri seti önbelleğe başarıyla indirildi: %s", cached_path)
                copy_dataset_files(cached_path, dest_dir, force=args.force)
            else:
                download_with_kaggle_api(handle, dest_dir)

            download_success = True
            downloaded_from_handle = handle
            logger.info("'%s' veri seti başarıyla hazırlandı!", handle)
            break
        except Exception as exc:
            error_msg = str(exc)
            logger.warning("'%s' indirilirken sorun oluştu: %s", handle, error_msg[:200])
            if "403" in error_msg or "permission" in error_msg.lower() or "unauthorized" in error_msg.lower():
                logger.warning(
                    "Bu veri seti Kaggle hesabı doğrulaması veya kuralların kabul edilmesini gerektiriyor. "
                    "Alternatif veri setine geçiliyor..."
                )

    if not download_success:
        logger.error(
            "Hiçbir veri seti indirilemedi! Lütfen internet bağlantınızı veya Kaggle API anahtarınızı kontrol edin."
        )
        return 1

    print_summary(dest_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
