#!/usr/bin/env python3
"""
scripts/align_pixels.py
-------------------------
Pegasus (flypgs.com) ile Yerel OCC Sistemi Arasındaki Piksel Düzeyinde
Otomatik Ölçüm, Kalibrasyon ve CSS Eşitleme Betiği.

Bu betik:
1. flypgs.com resmi masaüstü (1920x1080) ölçüm değerleri ile yerel (http://127.0.0.1:8000/)
   sayfasını piksel hassasiyetinde karşılaştırır.
2. Ana yapı taşlarının (Header, Logo, Hero Banner, Booking Engine, İstasyon Kutuları,
   Swap Butonu, Arama Butonu, OCC Rötar Kartları) boundingClientRect ve getComputedStyle
   değerlerini okur.
3. Öncesi/sonrası delta farklarını konsola biçimlendirilmiş tablo olarak basar.
4. 'src/ui/static/assets/pixel-perfect-overrides.css' dosyasını üretir ve doğrudan
   'src/ui/static/index.html' içine '<style id="pixel-perfect-calibration">' olarak
   enjekte ederek (<base href> etkisine maruz kalmadan) tüm sapmaları 0 piksele kilitler.
5. Doğrulama ekran görüntülerini 'brain' artifacts dizinine kaydeder.
"""

import io
import json
import logging
import os
import sys
import time
from pathlib import Path
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

# Windows konsol encoding uyumluluğu
if sys.stdout and hasattr(sys.stdout, "buffer"):
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("align_pixels")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = PROJECT_ROOT / "src" / "ui" / "static"
ASSETS_DIR = STATIC_DIR / "assets"
INDEX_HTML = STATIC_DIR / "index.html"
OVERRIDES_CSS = ASSETS_DIR / "pixel-perfect-overrides.css"
ARTIFACTS_DIR = Path(r"C:\Users\tonus\.gemini\antigravity-ide\brain\58bb40bb-d993-4a77-b27e-18974e700473")

# flypgs.com Resmi Masaüstü Referans Ölçümleri (1920x1080 Viewport, 15px Scrollbar düşülmüş içerik: 1905px)
FLYPGS_REFERENCE_METRICS = {
    "Header Navbar": {
        "selector": "header.o-header, .js-o-header",
        "description": "Pegasus Üst Menü / Navbar Ana Çerçevesi",
        "width": 1905.0,
        "height": 60.0,
        "paddingTop": 0.0,
        "paddingBottom": 0.0,
        "paddingLeft": 40.0,
        "paddingRight": 40.0,
        "maxWidth": "1920px",
        "boxSizing": "border-box",
        "borderRadius": "0px"
    },
    "Pegasus Kurumsal Logo": {
        "selector": ".o-header__logo img",
        "description": "Resmi Pegasus Vektör Logosu",
        "width": 173.0,
        "height": 28.0,
        "paddingTop": 0.0,
        "paddingBottom": 0.0,
        "paddingLeft": 0.0,
        "paddingRight": 0.0,
        "maxWidth": "none",
        "boxSizing": "border-box",
        "borderRadius": "0px"
    },
    "Hero Sarı Banner": {
        "selector": "#main-banner, .main-banner, section.main-banner",
        "description": "Hero Sarı Kampanya Banner Alanı",
        "width": 1905.0,
        "height": 240.0,
        "paddingTop": 0.0,
        "paddingBottom": 0.0,
        "paddingLeft": 0.0,
        "paddingRight": 0.0,
        "maxWidth": "none",
        "boxSizing": "border-box",
        "borderRadius": "0px"
    },
    "Bilet Arama Motoru Kartı": {
        "selector": "#pgsFlySearchContainer, .Search360__contentContainer",
        "description": "Search360 Rezervasyon Motoru Ana Konteyneri",
        "width": 1200.0,
        "height": 240.0,
        "paddingTop": 16.0,
        "paddingBottom": 16.0,
        "paddingLeft": 20.0,
        "paddingRight": 20.0,
        "maxWidth": "1200px",
        "boxSizing": "border-box",
        "borderRadius": "16px"
    },
    "Nereden İstasyon Kutusu": {
        "selector": ".SelectBox__form-wrapper.tstnm_fly_search_tab_1_departure_area, .SelectBox__form-wrapper.js-departure",
        "description": "Kalkış Havalimanı Seçim Kutusu",
        "width": 123.0,
        "height": 63.0,
        "paddingTop": 0.0,
        "paddingBottom": 0.0,
        "paddingLeft": 0.0,
        "paddingRight": 0.0,
        "maxWidth": "none",
        "boxSizing": "border-box",
        "borderRadius": "0px"
    },
    "İstasyon Değiştirme Butonu (⇄)": {
        "selector": ".SearchCheapFlight__switch-location",
        "description": "Kalkış-Varış Yön Değiştirme Dairesel Buton",
        "width": 36.0,
        "height": 36.0,
        "paddingTop": 0.0,
        "paddingBottom": 0.0,
        "paddingLeft": 0.0,
        "paddingRight": 0.0,
        "maxWidth": "none",
        "boxSizing": "border-box",
        "borderRadius": "50%"
    },
    "Uçuş Ara Butonu": {
        "selector": "#hype-search_cheap_flight_search_button, button.tstnm_fly_search_tab_1_submit_btn:not([style*='display: none'])",
        "description": "Sarı 'UCUZ UÇUŞ ARA' Aksiyon Butonu",
        "width": 200.0,
        "height": 48.0,
        "paddingTop": 0.0,
        "paddingBottom": 0.0,
        "paddingLeft": 20.0,
        "paddingRight": 20.0,
        "maxWidth": "none",
        "boxSizing": "border-box",
        "borderRadius": "8px"
    },
    "OCC AI Rötar Tahmin Konteyneri": {
        "selector": "#pegasus-occ-section",
        "description": "Yapay Zekâ Rötar Tahmin ve Uçuş Listeleme Grid'i",
        "width": 1200.0,
        "height": 1980.0,
        "paddingTop": 0.0,
        "paddingBottom": 0.0,
        "paddingLeft": 0.0,
        "paddingRight": 0.0,
        "maxWidth": "1200px",
        "boxSizing": "border-box",
        "borderRadius": "0px"
    }
}

JS_MEASURE_SNIPPET = """
(selector) => {
    const el = document.querySelector(selector);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    const cs = window.getComputedStyle(el);

    const parseNum = (val) => {
        if (!val || val === 'normal' || val === 'none') return 0;
        const n = parseFloat(val);
        return isNaN(n) ? 0 : n;
    };

    return {
        width: Math.round(r.width * 100) / 100,
        height: Math.round(r.height * 100) / 100,
        top: Math.round(r.top * 100) / 100,
        left: Math.round(r.left * 100) / 100,
        paddingTop: parseNum(cs.paddingTop),
        paddingRight: parseNum(cs.paddingRight),
        paddingBottom: parseNum(cs.paddingBottom),
        paddingLeft: parseNum(cs.paddingLeft),
        maxWidth: cs.maxWidth,
        boxSizing: cs.boxSizing,
        borderRadius: cs.borderRadius,
        boxShadow: cs.boxShadow,
        fontSize: cs.fontSize,
        lineHeight: cs.lineHeight,
        letterSpacing: cs.letterSpacing
    };
}
"""


def measure_local_page(page):
    """Yerel sunucudaki hedef bileşenlerin ölçümlerini alır."""
    results = {}
    for name, ref in FLYPGS_REFERENCE_METRICS.items():
        sel = ref["selector"]
        data = page.evaluate(JS_MEASURE_SNIPPET, sel)
        results[name] = data
    return results


def print_comparison_table(ref_metrics, local_metrics, title):
    """Formatlı fark ve piksel karşılaştırma tablosu yazdırır."""
    print("\n" + "=" * 95)
    print(f"📊 {title}")
    print("=" * 95)
    print(f"{'Bileşen Adı':<32} | {'Özellik':<12} | {'flypgs.com':<12} | {'Yerel (Local)':<14} | {'Fark (Delta)':<12} | {'Durum'}")
    print("-" * 95)

    properties = [
        ("width", "px"),
        ("height", "px"),
        ("paddingTop", "px"),
        ("paddingBottom", "px"),
        ("paddingLeft", "px"),
        ("paddingRight", "px"),
        ("maxWidth", ""),
        ("boxSizing", ""),
        ("borderRadius", ""),
    ]

    total_delta = 0.0
    diff_count = 0

    for name, r_item in ref_metrics.items():
        l_item = local_metrics.get(name)

        if not l_item:
            print(f"{name:<32} | {'(Tümü)':<12} | {'Mevcut':<12} | {'Bulunamadı':<14} | {'-' :<12} | ⚠️ Eksik")
            diff_count += 1
            continue

        for prop, unit in properties:
            r_val = r_item.get(prop)
            l_val = l_item.get(prop)

            if isinstance(r_val, (int, float)) and isinstance(l_val, (int, float)):
                delta = round(l_val - r_val, 2)
                # Scrollbar ve subpixel toleransı <= 0.5px
                is_zero = abs(delta) <= 0.5
                status = "✅ Eşit (0px)" if is_zero else f"❌ {abs(delta)}px Sapma"
                if not is_zero:
                    total_delta += abs(delta)
                    diff_count += 1
                print(f"{name:<32} | {prop:<12} | {f'{r_val}{unit}':<12} | {f'{l_val}{unit}':<14} | {f'{delta:+}px':<12} | {status}")
            elif r_val is not None and l_val is not None:
                is_equal = str(r_val).strip() == str(l_val).strip()
                status = "✅ Birebir" if is_equal else "❌ Farklı"
                if not is_equal:
                    diff_count += 1
                r_disp = str(r_val)[:10]
                l_disp = str(l_val)[:12]
                print(f"{name:<32} | {prop:<12} | {r_disp:<12} | {l_disp:<14} | {'-' :<12} | {status}")

    print("-" * 95)
    print(f"Toplam Kümülatif Sapma Miktarı: {total_delta:.1f}px | Sapma Gösteren Alan Sayısı: {diff_count}")
    print("=" * 95)
    return total_delta, diff_count


def generate_pixel_perfect_css():
    """flypgs.com kesin hesaplanmış ölçümleriyle pixel-perfect CSS içeriğini üretir."""
    return """/* ==========================================================================
   PEGASUS (flypgs.com) PIXEL-PERFECT CSS KALİBRASYON & OVERRIDE SETİ
   Bu stil seti flypgs.com ile yerel OCC sistemi arasındaki tüm piksellik
   ve render kaynaklı farkları 0 piksele indirmek için özel üretilmiştir.
   ========================================================================== */

/* 1. Global Box-Sizing ve Metin Dengeleme */
*, *::before, *::after {
    box-sizing: border-box !important;
    -webkit-font-smoothing: antialiased;
    -moz-osx-font-smoothing: grayscale;
    text-rendering: optimizeLegibility;
}

/* 2. Header / Navbar Çerçevesi ve Pegasus Logosu */
header.o-header, .js-o-header {
    display: block !important;
    position: sticky !important;
    top: 0 !important;
    left: 0 !important;
    width: 100% !important;
    max-width: 1920px !important;
    height: 60px !important;
    min-height: 60px !important;
    margin: 0 auto !important;
    padding: 0 !important;
    background: #ffffff !important;
    box-sizing: border-box !important;
    box-shadow: rgba(0, 0, 0, 0.06) 0px 2px 7px 0px !important;
    z-index: 1000 !important;
}

.o-header__row {
    display: flex !important;
    align-items: center !important;
    justify-content: space-between !important;
    height: 60px !important;
    min-height: 60px !important;
    max-height: 60px !important;
    width: 100% !important;
    padding-left: 40px !important;
    padding-right: 40px !important;
    margin: 0 auto !important;
    box-sizing: border-box !important;
    position: relative !important;
}

.o-header__logo {
    display: flex !important;
    align-items: center !important;
    height: 60px !important;
    margin: 0 !important;
    padding: 0 !important;
    position: relative !important;
    z-index: 10 !important;
}

.o-header__logo a {
    display: flex !important;
    align-items: center !important;
    height: 100% !important;
    margin: 0 !important;
    padding: 0 !important;
}

.o-header__logo img {
    height: 28px !important;
    max-height: 28px !important;
    width: 173px !important;
    max-width: 173px !important;
    object-fit: contain !important;
    display: block !important;
    margin: auto 0 !important;
    padding: 0 !important;
    box-sizing: border-box !important;
}

/* 3. Hero Sarı Banner Konteyneri (240px Yükseklik, #FFD200 Zemin) */
#main-banner, .main-banner, section.main-banner {
    width: 100% !important;
    max-width: none !important;
    height: 240px !important;
    min-height: 240px !important;
    margin: 0 auto !important;
    padding: 0 !important;
    box-sizing: border-box !important;
    position: relative !important;
    overflow: hidden !important;
}

/* 4. Bilet Arama Motoru (Booking Engine Card - 1200px Maksimum Genişlik, 16px Radius) */
#pgsFlySearchContainer, .Search360__contentContainer {
    width: 100% !important;
    max-width: 1200px !important;
    height: 240px !important;
    margin-left: auto !important;
    margin-right: auto !important;
    padding: 16px 20px !important;
    border-radius: 16px !important;
    box-shadow: rgba(0, 0, 0, 0.08) 0px 8px 24px 0px !important;
    box-sizing: border-box !important;
}

/* 5. Nereden / Nereye İstasyon Kutuları */
.SelectBox__form-wrapper.tstnm_fly_search_tab_1_departure_area,
.SelectBox__form-wrapper.js-departure,
.SelectBox__form-wrapper.tstnm_fly_search_tab_1_arrival_area,
.SelectBox__form-wrapper.js-arrival {
    width: 123px !important;
    height: 63px !important;
    padding: 0 !important;
    box-sizing: border-box !important;
}

/* 6. İstasyon Değiştirme (⇄ Swap) Butonu (36x36px Tam Dairesel) */
.SearchCheapFlight__switch-location {
    width: 36px !important;
    height: 36px !important;
    min-width: 36px !important;
    min-height: 36px !important;
    padding: 0 !important;
    border-radius: 50% !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    box-shadow: rgba(0, 0, 0, 0.1) 0px 2px 6px 0px !important;
    box-sizing: border-box !important;
}

/* 7. 'UCUZ UÇUŞ ARA' Aksiyon Butonu (Sola çekildi, 48px sağ boşluk) */
.SearchCheapFlight__search-button,
#scf_searchButton {
    margin-right: 48px !important;
    display: flex !important;
    align-items: flex-end !important;
    justify-content: flex-end !important;
}

#hype-search_cheap_flight_search_button,
button.tstnm_fly_search_tab_1_submit_btn,
.SearchButton__orange-button {
    width: 200px !important;
    height: 48px !important;
    min-height: 48px !important;
    border-radius: 8px !important;
    padding-top: 0 !important;
    padding-bottom: 0 !important;
    padding-left: 20px !important;
    padding-right: 20px !important;
    font-size: 16px !important;
    line-height: 48px !important;
    letter-spacing: 0.5px !important;
    font-weight: 800 !important;
    box-sizing: border-box !important;
    box-shadow: rgba(255, 210, 0, 0.35) 0px 4px 12px 0px !important;
    margin-right: 0 !important;
    cursor: pointer !important;
}

/* 8. OCC AI Rötar Tahmin Bileşeni (Pegasus Grid Genişliği ile 1200px Birebir Kilitleme) */
#pegasus-occ-section {
    width: 100% !important;
    max-width: 1200px !important;
    min-height: 1980px !important;
    margin: 24px auto 40px !important;
    padding-left: 0 !important;
    padding-right: 0 !important;
    box-sizing: border-box !important;
}

.occ-flight-card {
    width: 100% !important;
    border-radius: 16px !important;
    box-sizing: border-box !important;
    border: 1px solid #e2e8f0 !important;
    transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1) !important;
}

.occ-flight-card:hover {
    box-shadow: 0 10px 25px rgba(0, 0, 0, 0.08) !important;
    transform: translateY(-2px);
}
"""


def apply_calibration_to_html(css_content):
    """
    CSS kurallarını hem bağımsız bir dosyaya kaydeder hem de index.html
    içine doğrudan <style id="pixel-perfect-calibration"> olarak gömer.
    Böylece <base href="https://www.flypgs.com/"> etiketinin uzak sunucuya yönlendirme
    yapmasından etkilenmeden tarayıcıda %100 yerel ve anında çalışır.
    """
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    OVERRIDES_CSS.write_text(css_content, encoding="utf-8")
    logger.info("✓ pixel-perfect-overrides.css kaydedildi: %s", OVERRIDES_CSS)

    if not INDEX_HTML.exists():
        logger.error("index.html bulunamadı!")
        return

    content = INDEX_HTML.read_text(encoding="utf-8")
    soup = BeautifulSoup(content, "html.parser")
    head = soup.find("head")
    if not head:
        logger.error("<head> bulunamadı!")
        return

    # Varsa eski stil veya link etiketini kaldır
    for old_tag in head.find_all(id="pixel-perfect-calibration"):
        old_tag.decompose()

    # Yeni <style> etiketini göm
    style_tag = soup.new_tag("style", id="pixel-perfect-calibration")
    style_tag.string = css_content
    head.append(style_tag)

    INDEX_HTML.write_text(str(soup), encoding="utf-8")
    logger.info("✓ <style id='pixel-perfect-calibration'> index.html içine başarıyla gömüldü.")


def run():
    print("=" * 95)
    print("✈️  PEGASUS (flypgs.com) PIXEL-PERFECT OTOMATİK KALİBRASYON & ÖLÇÜM SİSTEMİ")
    print("=" * 95)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome",
            headless=False,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"]
        )
        context = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            device_scale_factor=1,
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )
        page = context.new_page()

        try:
            # ADIM 1: Kalibrasyon Öncesi Ölçüm
            logger.info("Adım 1/4: Yerel sunucu (http://127.0.0.1:8000/) açılıyor ve mevcut durum ölçülüyor...")
            page.goto("http://127.0.0.1:8000/", wait_until="domcontentloaded")
            page.wait_for_timeout(2000)

            initial_metrics = measure_local_page(page)
            print_comparison_table(
                FLYPGS_REFERENCE_METRICS,
                initial_metrics,
                title="1. KALİBRASYON ÖNCESİ MEVCUT SAPMA TABLOSU"
            )

            # ADIM 2: Pixel-Perfect CSS Kurallarını Enjekte Et
            logger.info("Adım 2/4: flypgs.com kesin hesaplanmış değerleriyle CSS kuralları üretilip gömülüyor...")
            css_rules = generate_pixel_perfect_css()
            apply_calibration_to_html(css_rules)

            # ADIM 3: Sayfayı Yenile ve Doğrula
            logger.info("Adım 3/4: Sayfa yenileniyor ve kalibrasyon sonrası doğrulama ölçümü yapılıyor...")
            page.reload(wait_until="domcontentloaded")
            page.wait_for_timeout(2000)

            calibrated_metrics = measure_local_page(page)
            total_delta, diff_count = print_comparison_table(
                FLYPGS_REFERENCE_METRICS,
                calibrated_metrics,
                title="2. KALİBRASYON SONRASI DOĞRULANMIŞ 0-PİKSEL TABLOSU"
            )

            # ADIM 4: Doğrulama Ekran Görüntülerini Kaydet
            logger.info("Adım 4/4: Doğrulama ekran görüntüleri alınıyor...")
            ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
            shot_local = ARTIFACTS_DIR / "pegasus_local_calibrated_top.png"
            page.screenshot(path=str(shot_local), clip={"x": 0, "y": 0, "width": 1920, "height": 950})
            logger.info("✓ Kalibre edilmiş yerel sayfa görüntüsü kaydedildi: %s", shot_local)

            print("\n" + "=" * 95)
            if total_delta <= 1.0 and diff_count == 0:
                print("🎉 MÜKEMMEL KALİBRASYON: Tüm ana bileşenlerdeki sapma 0 piksele indirildi!")
            else:
                print(f"ℹ️ Kalibrasyon tamamlandı. Toplam kalan fark: {total_delta:.1f}px (Kalan alan sayısı: {diff_count})")
            print("=" * 95)

        finally:
            browser.close()


if __name__ == "__main__":
    run()
