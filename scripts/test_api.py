#!/usr/bin/env python3
"""
scripts/test_api.py
-------------------
Pegasus Uçuş Rötar Tespiti API - Otomatik Test ve Doğrulama Betiği.

Bu betik; FastAPI uygulamasının `/health`, `/predict` ve `/predict/batch`
uç noktalarını hem TestClient (bellek içi doğrudan test) hem de opsiyonel olarak
canlı çalışan bir HTTP sunucusu üzerinden test eder.

Test Senaryoları:
1. Sağlık Kontrolü (/health): Modelin yüklü olduğunu ve servis sağlığını doğrular.
2. Düşük Riskli Uçuş (/predict): Sabah erken saat, düşük trafik, dakik havalimanı ve havayolu.
3. Yüksek Riskli Uçuş (/predict): Akşam pik saat, yoğun mega-hub, yüksek rötarlı havalimanı.
4. Girdi Doğrulama Hatası (Validation 422): Geçersiz saat (örn. 25) veya negatif mesafe.
5. Çoklu Uçuş Tahmini (/predict/batch): Toplu operasyonel tahmin doğrulaması.
"""

import argparse
import io
import json
import sys
import time
from typing import Optional

# Windows konsol encoding uyumluluğu
if sys.stdout and hasattr(sys.stdout, "buffer"):
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

# Proje yolunu ekle
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient
from src.api.main import app


def run_tests(base_url: Optional[str] = None):
    """API test senaryolarını sırasıyla yürütür."""
    print("\n" + "=" * 75)
    print("🧪 PEGASUS UÇUŞ RÖTAR TESPİTİ API - OTOMATİK DOĞRULAMA TESTLERİ")
    print("=" * 75)

    if base_url:
        import requests
        print(f"🌐 Test Modu: Canlı HTTP Sunucusu ({base_url})")
        client = None
    else:
        print("⚡ Test Modu: FastAPI In-Process TestClient (Ultra Hızlı)")
        client = TestClient(app)

    def request(method: str, endpoint: str, json_data: dict = None):
        if client:
            if method.upper() == "GET":
                return client.get(endpoint)
            return client.post(endpoint, json=json_data)
        else:
            url = f"{base_url.rstrip('/')}{endpoint}"
            if method.upper() == "GET":
                return requests.get(url, timeout=10)
            return requests.post(url, json=json_data, timeout=10)

    test_results = []

    # -------------------------------------------------------------
    # Test 1: /health Uç Noktası Kontrolü
    # -------------------------------------------------------------
    print("\n[TEST 1] Sağlık Kontrolü (/health)...")
    res = request("GET", "/health")
    if res.status_code == 200:
        data = res.json()
        model_ok = data.get("model_loaded") is True
        status_ok = data.get("status") == "healthy"
        if model_ok and status_ok:
            print(f"  ✓ Başarılı: Servis sağlıklı, model yüklü ({data.get('model_type')}, {data.get('features_count')} öznitelik).")
            test_results.append(("Sağlık Kontrolü (/health)", "GEÇTİ", res.status_code))
        else:
            print(f"  ✗ Başarısız: Model yüklenemedi! Yanıt: {data}")
            test_results.append(("Sağlık Kontrolü (/health)", "BAŞARISIZ", res.status_code))
    else:
        print(f"  ✗ Başarısız: HTTP {res.status_code}")
        test_results.append(("Sağlık Kontrolü (/health)", "BAŞARISIZ", res.status_code))

    # -------------------------------------------------------------
    # Test 2: /predict - Düşük Riskli Uçuş Senaryosu (P < 0.35 -> LOW)
    # -------------------------------------------------------------
    print("\n[TEST 2] Düşük Riskli Uçuş Tahmini (/predict)...")
    low_risk_payload = {
        "flight_number": "PC1001",
        "origin": "ADB",
        "dest": "SAW",
        "dep_hour": 5,                    # Sabah 05:00 erken saat (pik slot değil)
        "day_of_week": 3,                 # Çarşamba (düşük yoğunluklu gün)
        "distance": 120.0,                # Kısa rota
        "origin_hourly_congest": 2.0,     # Düşük kalkış yoğunluğu
        "origin_delay_rate": 0.06,        # Çok düşük meydan rötar geçmişi
        "carrier_delay_rate": 0.07,       # Dakik havayolu performansı
    }
    res = request("POST", "/predict", low_risk_payload)
    if res.status_code == 200:
        data = res.json()
        print(f"  ✓ Yanıt Alındı:")
        print(f"    • Uçuş             : {data.get('flight_number')} ({data.get('origin')} -> {data.get('dest')})")
        print(f"    • Rötar Durumu     : {data.get('is_delayed')} (Gecikmeli mi?)")
        print(f"    • Rötar Olasılığı  : %{data.get('delay_probability') * 100:.2f}")
        print(f"    • Risk Derecesi    : {data.get('risk_level')}")
        print(f"    • Operasyon Tavsiye: {data.get('recommended_action')}")
        passed = data.get("risk_level") == "LOW" and data.get("is_delayed") is False
        test_results.append(("Düşük Riskli Uçuş Tahmini (LOW)", "GEÇTİ" if passed else "UYARI", res.status_code))
    else:
        print(f"  ✗ Hata: HTTP {res.status_code} - {res.text}")
        test_results.append(("Düşük Riskli Uçuş Tahmini (LOW)", "BAŞARISIZ", res.status_code))

    # -------------------------------------------------------------
    # Test 3: /predict - Yüksek Riskli Uçuş Senaryosu (P >= 0.65 -> HIGH)
    # -------------------------------------------------------------
    print("\n[TEST 3] Yüksek Riskli Uçuş Tahmini (/predict)...")
    high_risk_payload = {
        "flight_number": "PC1526",
        "origin": "EWR",                  # Yüksek gecikmeli yoğun merkez
        "dest": "LAX",
        "dep_hour": 19,                   # Akşam 19:00 pik ve kümülatif gecikme saati
        "day_of_week": 5,                 # Cuma akşamı en yoğun uçuş trafiği
        "distance": 2500.0,               # Kıtalararası uzun mesafe
        "origin_hourly_congest": 60.0,    # Aşırı saatlik kalkış trafiği
        "origin_delay_rate": 0.30,        # Yüksek meydan gecikme oranı
        "carrier_delay_rate": 0.25,       # Gecikmeli havayolu skoru
    }
    res = request("POST", "/predict", high_risk_payload)
    if res.status_code == 200:
        data = res.json()
        print(f"  ✓ Yanıt Alındı:")
        print(f"    • Uçuş             : {data.get('flight_number')} ({data.get('origin')} -> {data.get('dest')})")
        print(f"    • Rötar Durumu     : {data.get('is_delayed')} (Gecikmeli mi?)")
        print(f"    • Rötar Olasılığı  : %{data.get('delay_probability') * 100:.2f}")
        print(f"    • Risk Derecesi    : {data.get('risk_level')}")
        print(f"    • Operasyon Tavsiye: {data.get('recommended_action')}")
        passed = data.get("risk_level") == "HIGH" and data.get("is_delayed") is True
        test_results.append(("Yüksek Riskli Uçuş Tahmini (HIGH)", "GEÇTİ" if passed else "UYARI", res.status_code))
    else:
        print(f"  ✗ Hata: HTTP {res.status_code} - {res.text}")
        test_results.append(("Yüksek Riskli Uçuş Tahmini (HIGH)", "BAŞARISIZ", res.status_code))

    # -------------------------------------------------------------
    # Test 4: Girdi Doğrulama ve Hata Yakalama (Pydantic 422)
    # -------------------------------------------------------------
    print("\n[TEST 4] Girdi Doğrulama ve Hata Yakalama (Geçersiz Saat: 25)...")
    invalid_payload = {
        "dep_hour": 25,                   # Geçersiz: 0-23 arası olmalı
        "day_of_week": 9,                 # Geçersiz: 1-7 arası olmalı
        "distance": -100.0,               # Geçersiz: >0 olmalı
        "origin_hourly_congest": -5,
        "origin_delay_rate": 1.5,         # Geçersiz: 0-1 arası olmalı
        "carrier_delay_rate": 0.1,
    }
    res = request("POST", "/predict", invalid_payload)
    if res.status_code == 422:
        print(f"  ✓ Başarılı: Pydantic şema doğrulaması geçersiz parametreleri başarıyla engelledi (HTTP 422).")
        test_results.append(("Girdi Doğrulama (HTTP 422)", "GEÇTİ", res.status_code))
    else:
        print(f"  ✗ Başarısız: Beklenen 422 yerine HTTP {res.status_code} alındı.")
        test_results.append(("Girdi Doğrulama (HTTP 422)", "BAŞARISIZ", res.status_code))

    # -------------------------------------------------------------
    # Test 5: /predict/batch - Toplu Uçuş Tahmini
    # -------------------------------------------------------------
    print("\n[TEST 5] Çoklu (Batch) Uçuş Tahmini (/predict/batch)...")
    batch_payload = {
        "flights": [low_risk_payload, high_risk_payload]
    }
    res = request("POST", "/predict/batch", batch_payload)
    if res.status_code == 200:
        data = res.json()
        print(f"  ✓ Başarılı: Toplam {data.get('total_flights')} uçuş işlendi.")
        print(f"    • Rötarlı Tahmin Edilen : {data.get('delayed_flights_count')}")
        print(f"    • Yüksek Riskli Uçuşlar : {data.get('high_risk_count')}")
        test_results.append(("Çoklu Uçuş Tahmini (/batch)", "GEÇTİ", res.status_code))
    else:
        print(f"  ✗ Hata: HTTP {res.status_code} - {res.text}")
        test_results.append(("Çoklu Uçuş Tahmini (/batch)", "BAŞARISIZ", res.status_code))

    # -------------------------------------------------------------
    # Test 6: Web Arayüzü (/ - index.html Statik Dosya Kontrolü)
    # -------------------------------------------------------------
    print("\n[TEST 6] Pegasus Web Arayüzü (/ - index.html)...")
    res = request("GET", "/")
    if res.status_code == 200 and "PEGASUS" in res.text:
        print("  ✓ Başarılı: Pegasus flypgs.com klonu arayüzü kök URL'de (/) başarıyla sunuluyor.")
        test_results.append(("Web Arayüzü (/)", "GEÇTİ", res.status_code))
    else:
        print(f"  ✗ Başarısız: HTTP {res.status_code} veya HTML içeriği eksik.")
        test_results.append(("Web Arayüzü (/)", "BAŞARISIZ", res.status_code))

    # -------------------------------------------------------------
    # Sonuç Özeti
    # -------------------------------------------------------------
    print("\n" + "=" * 75)
    print("📋 TEST SONUÇLARI ÖZET TABLOSU")
    print("=" * 75)
    all_passed = True
    for test_name, result, code in test_results:
        badge = "🟢" if result == "GEÇTİ" else "🔴"
        if result != "GEÇTİ":
            all_passed = False
        print(f"  {badge} {test_name:<35} : {result:<10} (HTTP {code})")
    print("=" * 75)

    if all_passed:
        print("🎉 TÜM API TESTLERİ VE DOĞRULAMALAR BAŞARIYLA TAMAMLANDI!\n")
    else:
        print("⚠️ Bazı testlerde uyarı veya hata tespit edildi.\n")


def main():
    parser = argparse.ArgumentParser(description="Pegasus Uçuş Rötar API Test Betiği")
    parser.add_argument(
        "--url",
        type=str,
        default=None,
        help="Canlı test yapılacak API adresi (örn. http://127.0.0.1:8000). Belirtilmezse TestClient kullanılır.",
    )
    args = parser.parse_args()
    run_tests(base_url=args.url)


if __name__ == "__main__":
    main()
