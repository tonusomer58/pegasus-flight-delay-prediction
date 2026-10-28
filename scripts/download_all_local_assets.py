#!/usr/bin/env python3
"""
scripts/download_all_local_assets.py
-----------------------------------
index.html içindeki tüm /assets/... ve /files/... bağıl varlıklarını
(tüm SVG logoları, bayraklar, fontlar, simgeler, ek hizmet ikonları)
doğrudan Pegasus sunucularından yerel static dizinine indirir.

Böylece CORS, 404 hataları, logoların önizleme/iskelet halinde kalması
tamamen ve kalıcı olarak çözülür.
"""

import io
import os
import re
import sys
import urllib.request
from pathlib import Path

# Windows UTF-8 uyumluluğu
if sys.stdout and hasattr(sys.stdout, "buffer"):
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = PROJECT_ROOT / "src" / "ui" / "static"
INDEX_HTML = STATIC_DIR / "index.html"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://www.flypgs.com/"
}

def download_assets():
    print("=" * 80)
    print(">> TUM YEREL PEGASUS VARLIKLARI (LOGOLAR, IKONLAR, FONTLAR) INDIRILIYOR")
    print("=" * 80)

    html_text = INDEX_HTML.read_text(encoding="utf-8", errors="ignore")
    
    # Tüm /assets/... ve /files/... bağıl linklerini topla
    raw_paths = re.findall(r'[\'"](/(?:assets|files)/[^\'"\s<>?#]+)', html_text)
    
    # CSS bundle içindeki url() referanslarını da topla
    css_bundle = STATIC_DIR / "assets" / "css" / "pegasus-bundle.min.css"
    if css_bundle.exists():
        css_text = css_bundle.read_text(encoding="utf-8", errors="ignore")
        css_urls = re.findall(r'url\([\'"]?((?:https://www\.flypgs\.com)?/(?:assets|files)/[^\'"\)\s?#]+)', css_text)
        for u in css_urls:
            cleaned = u.replace("https://www.flypgs.com", "")
            raw_paths.append(cleaned)

    unique_paths = sorted(list(set(raw_paths)))
    print(f"Toplam taranan bağıl dosya sayısı: {len(unique_paths)}")

    success_count = 0
    skipped_count = 0
    fail_count = 0

    for rel_path in unique_paths:
        # Sorgu parametresi veya çapa varsa temizle
        clean_rel = rel_path.split("?")[0].split("#")[0].strip()
        if not clean_rel or clean_rel.endswith("/") or clean_rel == "/assets/css/pegasus-bundle.min.css" or clean_rel == "/assets/pixel-perfect-overrides.css":
            continue

        target_file = STATIC_DIR / clean_rel.lstrip("/")
        if target_file.exists() and target_file.stat().st_size > 0:
            skipped_count += 1
            continue

        # İndirme kaynakları: 1. flypgs.com, 2. cdnp.flypgs.com
        urls_to_try = [
            f"https://www.flypgs.com{clean_rel}",
            f"https://cdnp.flypgs.com{clean_rel}",
            f"https://cdnp.flypgs.com/files/{clean_rel.split('/')[-1]}",
        ]

        downloaded = False
        target_file.parent.mkdir(parents=True, exist_ok=True)

        for url in urls_to_try:
            try:
                req = urllib.request.Request(url, headers=HEADERS)
                with urllib.request.urlopen(req, timeout=8) as resp:
                    if resp.status == 200:
                        content = resp.read()
                        if len(content) > 0 and b"404 Not Found" not in content[:100]:
                            target_file.write_bytes(content)
                            print(f"  ✓ İndirildi: {clean_rel} ({len(content)} B) <-- {url}")
                            success_count += 1
                            downloaded = True
                            break
            except Exception:
                pass

        if not downloaded:
            print(f"  ✗ Başarısız: {clean_rel}")
            fail_count += 1

    print("=" * 80)
    print(f"SONUÇ: {success_count} indirildi, {skipped_count} zaten mevcuttu, {fail_count} bulunamadı.")
    print("=" * 80)

if __name__ == "__main__":
    download_assets()
