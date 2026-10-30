#!/usr/bin/env python3
"""
scripts/test_api.py
-------------------
Pegasus Uçuş Rötar Tespiti API - Otomatik Test ve Doğrulama Betiği (Ensemble + Kuantil + XAI).

Bu betik; FastAPI uygulamasının `/health`, `/predict`, `/predict/batch` ve `/`
uç noktalarını hem TestClient hem de opsiyonel olarak canlı çalışan bir HTTP sunucusu
üzerinden yeni Kuantil Regresyon aralığı ve TreeSHAP kök sebep şemasına göre doğrular.
"""

import argparse
import io
import sys
from pathlib import Path
from typing import Optional

# Windows konsol encoding uyumluluğu
if sys.stdout and hasattr(sys.stdout, "buffer"):
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient
from src.api.main import app


def run_tests(base_url: Optional[str] = None):
    """API test senaryolarını yeni Ensemble + Kuantil + XAI şemasına göre yürütür."""
    print("\n" + "=" * 80)
    print("🧪 PEGASUS OCC AI API - KUANTİL REGRESYON & TREESHAP DOĞRULAMA TESTLERİ")
    print("=" * 80)

    if base_url:
        import requests

        print(f"🌐 Test Modu: Canlı HTTP Sunucusu ({base_url})")
        client = None
    else:
        print("⚡ Test Modu: FastAPI In-Process TestClient")
        client = TestClient(app)

    def request(method: str, endpoint: str, json_data: dict = None):
        if client:
            if method.upper() == "GET":
                return client.get(endpoint)
            return client.post(endpoint, json=json_data)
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
    # Test 2: /predict - Düşük Riskli Sabah Uçuşu
    # -------------------------------------------------------------
    print("\n[TEST 2] Düşük Riskli Uçuş & Kuantil Aralık Doğrulaması (/predict)...")
    low_risk_payload = {
        "flight_number": "PC1001",
        "origin": "ADB",
        "dest": "SAW",
        "dep_hour": 5,
        "day_of_week": 3,
        "distance": 120.0,
        "origin_hourly_congest": 2.0,
        "origin_delay_rate": 0.06,
        "carrier_delay_rate": 0.07,
    }
    res = request("POST", "/predict", low_risk_payload)
    if res.status_code == 200:
        data = res.json()
        print("  ✓ Yanıt Alındı:")
        print(f"    • Uçuş               : {data.get('flight_number')} ({data.get('origin')} -> {data.get('dest')})")
        print(f"    • Rötar Durumu       : {data.get('is_delayed')} | Risk: {data.get('risk_level')} (Olasılık: %{data.get('delay_probability') * 100:.1f})")
        print(f"    • Kuantil Aralığı    : {data.get('delay_display_range')} (Alt: {data.get('delay_min_lower')} dk | Beklenti: {data.get('expected_delay_min')} dk | Üst: {data.get('delay_min_upper')} dk)")
        print(f"    • Operasyon Sebepleri: {data.get('primary_reasons')}")
        schema_ok = (
            isinstance(data.get("delay_min_lower"), int)
            and isinstance(data.get("delay_min_upper"), int)
            and isinstance(data.get("expected_delay_min"), int)
            and isinstance(data.get("delay_display_range"), str)
            and isinstance(data.get("primary_reasons"), list)
            and len(data.get("primary_reasons", [])) >= 2
            and data["delay_min_lower"] <= data["expected_delay_min"] <= data["delay_min_upper"]
        )
        passed = schema_ok and data.get("risk_level") == "LOW" and data.get("is_delayed") is False
        test_results.append(("Düşük Riskli Kuantil Tahmin (LOW)", "GEÇTİ" if passed else "BAŞARISIZ", res.status_code))
    else:
        print(f"  ✗ Hata: HTTP {res.status_code} - {res.text}")
        test_results.append(("Düşük Riskli Kuantil Tahmin (LOW)", "BAŞARISIZ", res.status_code))

    # -------------------------------------------------------------
    # Test 3: /predict - Yüksek Riskli Akşam Uçuşu & Kök Sebep Kontrolü
    # -------------------------------------------------------------
    print("\n[TEST 3] Yüksek Riskli Uçuş & TreeSHAP Kök Sebep Doğrulaması (/predict)...")
    high_risk_payload = {
        "flight_number": "PC1526",
        "origin": "EWR",
        "dest": "LAX",
        "dep_hour": 19,
        "day_of_week": 5,
        "distance": 2500.0,
        "origin_hourly_congest": 60.0,
        "origin_delay_rate": 0.30,
        "carrier_delay_rate": 0.25,
    }
    res = request("POST", "/predict", high_risk_payload)
    if res.status_code == 200:
        data = res.json()
        width = data["delay_min_upper"] - data["delay_min_lower"]
        print("  ✓ Yanıt Alındı:")
        print(f"    • Uçuş               : {data.get('flight_number')} ({data.get('origin')} -> {data.get('dest')})")
        print(f"    • Rötar Durumu       : {data.get('is_delayed')} | Risk: {data.get('risk_level')} (Olasılık: %{data.get('delay_probability') * 100:.1f})")
        print(f"    • Dar Kuantil Aralığı: {data.get('delay_display_range')} (Genişlik: {width} dk | Nokta: {data.get('expected_delay_min')} dk)")
        print(f"    • TreeSHAP Sebepleri : {data.get('primary_reasons')}")
        passed = (
            data.get("risk_level") == "HIGH"
            and data.get("is_delayed") is True
            and data["delay_display_range"].startswith("+")
            and 4 <= width <= 14
            and any("etki" in r for r in data.get("primary_reasons", []))
        )
        test_results.append(("Yüksek Riskli Dar Aralık & SHAP (HIGH)", "GEÇTİ" if passed else "BAŞARISIZ", res.status_code))
    else:
        print(f"  ✗ Hata: HTTP {res.status_code} - {res.text}")
        test_results.append(("Yüksek Riskli Dar Aralık & SHAP (HIGH)", "BAŞARISIZ", res.status_code))

    # -------------------------------------------------------------
    # Test 4: Girdi Doğrulama ve Hata Yakalama (Pydantic 422)
    # -------------------------------------------------------------
    print("\n[TEST 4] Girdi Doğrulama ve Hata Yakalama (Geçersiz Saat: 25)...")
    invalid_payload = {
        "dep_hour": 25,
        "day_of_week": 9,
        "distance": -100.0,
        "origin_hourly_congest": -5,
        "origin_delay_rate": 1.5,
        "carrier_delay_rate": 0.1,
    }
    res = request("POST", "/predict", invalid_payload)
    if res.status_code == 422:
        print("  ✓ Başarılı: Pydantic şema doğrulaması geçersiz parametreleri engelledi (HTTP 422).")
        test_results.append(("Girdi Doğrulama (HTTP 422)", "GEÇTİ", res.status_code))
    else:
        print(f"  ✗ Başarısız: Beklenen 422 yerine HTTP {res.status_code} alındı.")
        test_results.append(("Girdi Doğrulama (HTTP 422)", "BAŞARISIZ", res.status_code))

    # -------------------------------------------------------------
    # Test 5: /predict/batch - Gün Boyu 5 Farklı Seferin Ayrışma Testi
    # -------------------------------------------------------------
    print("\n[TEST 5] Çoklu Uçuş Tahmini & Farklı Saatlerde Dinamik Aralık Ayrışması (/predict/batch)...")
    saw_adb_schedule = [
        {"flight_number": "PC2810", "origin": "SAW", "dest": "ADB", "dep_hour": 6, "day_of_week": 4, "distance": 220.0, "origin_hourly_congest": 8, "origin_delay_rate": 0.20, "carrier_delay_rate": 0.1742},
        {"flight_number": "PC2816", "origin": "SAW", "dest": "ADB", "dep_hour": 9, "day_of_week": 4, "distance": 220.0, "origin_hourly_congest": 26, "origin_delay_rate": 0.20, "carrier_delay_rate": 0.1742},
        {"flight_number": "PC2822", "origin": "SAW", "dest": "ADB", "dep_hour": 13, "day_of_week": 4, "distance": 220.0, "origin_hourly_congest": 28, "origin_hourly_congest": 28, "origin_delay_rate": 0.20, "carrier_delay_rate": 0.1742},
        {"flight_number": "PC2828", "origin": "SAW", "dest": "ADB", "dep_hour": 18, "day_of_week": 4, "distance": 220.0, "origin_hourly_congest": 58, "origin_delay_rate": 0.20, "carrier_delay_rate": 0.1742},
        {"flight_number": "PC2834", "origin": "SAW", "dest": "ADB", "dep_hour": 21, "day_of_week": 4, "distance": 220.0, "origin_hourly_congest": 44, "origin_delay_rate": 0.20, "carrier_delay_rate": 0.1742},
    ]
    res = request("POST", "/predict/batch", {"flights": saw_adb_schedule})
    if res.status_code == 200:
        data = res.json()
        preds = data["predictions"]
        ranges = [p["delay_display_range"] for p in preds]
        unique_ranges = len(set(ranges))
        print(f"  ✓ Başarılı: {data.get('total_flights')} uçuş işlendi ({unique_ranges}/5 benzersiz kuantil aralığı):")
        for p in preds:
            print(f"    • {p['flight_number']} | {p['delay_display_range']:<12} (Beklenti: {p['expected_delay_min']:2d} dk) | İlk Sebep: {p['primary_reasons'][0]}")
        passed = unique_ranges >= 4 and all(len(p["primary_reasons"]) >= 2 for p in preds)
        test_results.append(("Çoklu Uçuş Dinamik Aralık (/batch)", "GEÇTİ" if passed else "BAŞARISIZ", res.status_code))
    else:
        print(f"  ✗ Hata: HTTP {res.status_code} - {res.text}")
        test_results.append(("Çoklu Uçuş Dinamik Aralık (/batch)", "BAŞARISIZ", res.status_code))

    # -------------------------------------------------------------
    # Test 6: Web Arayüzü (/ - index.html Kuantil & Sebep Entegrasyonu)
    # -------------------------------------------------------------
    print("\n[TEST 6] Pegasus Web Arayüzü (/ - index.html)...")
    res = request("GET", "/")
    html_text = res.content.decode("utf-8", errors="replace") if res.status_code == 200 else ""
    if res.status_code == 200 and "Tahmini Rötar Sebepleri" in html_text and "delay_display_range" in html_text:
        print("  ✓ Başarılı: Pegasus arayüzü dar kuantil aralığı ve SHAP sebep rozetleriyle sunuluyor.")
        test_results.append(("Web Arayüzü & XAI Rozetleri (/)", "GEÇTİ", res.status_code))
    else:
        print(f"  ✗ Başarısız: HTTP {res.status_code} veya güncel XAI UI bileşenleri eksik.")
        test_results.append(("Web Arayüzü & XAI Rozetleri (/)", "BAŞARISIZ", res.status_code))

    # -------------------------------------------------------------
    # Sonuç Özeti
    # -------------------------------------------------------------
    print("\n" + "=" * 80)
    print("📋 TEST SONUÇLARI ÖZET TABLOSU")
    print("=" * 80)
    all_passed = True
    for test_name, result, code in test_results:
        badge = "🟢" if result == "GEÇTİ" else "🔴"
        if result != "GEÇTİ":
            all_passed = False
        print(f"  {badge} {test_name:<42} : {result:<10} (HTTP {code})")
    print("=" * 80)

    if all_passed:
        print("🎉 TÜM API, KUANTİL REGRESYON VE TREESHAP TESTLERİ BAŞARIYLA TAMAMLANDI!\n")
    else:
        print("⚠️ Bazı testlerde hata tespit edildi.\n")
        sys.exit(1)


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
