import re
from pathlib import Path

# 1. Update index.html to remove duplicate inline style block
html_path = Path("src/ui/static/index.html")
html_content = html_path.read_text(encoding="utf-8")

style_start = '<style id="pixel-perfect-calibration">'
if style_start in html_content:
    s_idx = html_content.find(style_start)
    e_idx = html_content.find('</style>', s_idx)
    if s_idx != -1 and e_idx != -1:
        html_content = html_content[:s_idx] + html_content[e_idx + len('</style>'):]
        html_path.write_text(html_content, encoding="utf-8")
        print("[OK] Removed duplicated inline <style id='pixel-perfect-calibration'> from index.html")
else:
    print("[SKIP] Inline style block not found in index.html")

# 2. Write modern, responsive pixel-perfect-overrides.css
css_path = Path("src/ui/static/assets/pixel-perfect-overrides.css")

responsive_css = """/* ==========================================================================
   PEGASUS (flypgs.com) PIXEL-PERFECT & RESPONSIVE OVERRIDE SUITE
   Tüm ekran boyutlarında (Mobil, Tablet, Laptop, Desktop 1920) %100 kusursuz
   ve taşmasız (0-overflow) responsive kalibrasyon sağlar.
   ========================================================================== */

/* --------------------------------------------------------------------------
   1. GLOBAL RESET VE YATAY TAŞMA (HORIZONTAL OVERFLOW) ÖNLEYİCİ
   -------------------------------------------------------------------------- */
html, body {
    width: 100% !important;
    max-width: 100vw !important;
    overflow-x: hidden !important;
    position: relative !important;
    margin: 0 !important;
    padding: 0 !important;
}

*, *::before, *::after {
    box-sizing: border-box !important;
    -webkit-font-smoothing: antialiased;
    -moz-osx-font-smoothing: grayscale;
    text-rendering: optimizeLegibility;
}

#main-banner, .main-banner, section.main-banner {
    width: 100% !important;
    max-width: 100vw !important;
    overflow: hidden !important;
    position: relative !important;
}

/* --------------------------------------------------------------------------
   2. DESKTOP KALİBRASYON (>= 1200px)
   -------------------------------------------------------------------------- */
@media (min-width: 1200px) {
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
        box-shadow: rgba(0, 0, 0, 0.06) 0px 2px 7px 0px !important;
        z-index: 1000 !important;
    }

    .o-header__row {
        display: flex !important;
        align-items: center !important;
        justify-content: space-between !important;
        height: 60px !important;
        width: 100% !important;
        padding-left: 40px !important;
        padding-right: 40px !important;
        margin: 0 auto !important;
    }

    .o-header__logo img {
        height: 28px !important;
        max-height: 28px !important;
        width: 173px !important;
        max-width: 173px !important;
        object-fit: contain !important;
    }

    #occ-live-indicator {
        display: inline-flex !important;
        align-items: center !important;
        gap: 6px !important;
    }

    /* Bilet Arama Kutusu Desktop */
    #pgsFlySearchContainer, .Search360__contentContainer {
        width: 100% !important;
        max-width: 1200px !important;
        height: 240px !important;
        margin-left: auto !important;
        margin-right: auto !important;
        padding: 16px 20px !important;
        border-radius: 16px !important;
        box-shadow: rgba(0, 0, 0, 0.08) 0px 8px 24px 0px !important;
    }

    .SelectBox__form-wrapper.tstnm_fly_search_tab_1_departure_area,
    .SelectBox__form-wrapper.js-departure,
    .SelectBox__form-wrapper.tstnm_fly_search_tab_1_arrival_area,
    .SelectBox__form-wrapper.js-arrival {
        width: 123px !important;
        height: 63px !important;
    }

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
        font-size: 16px !important;
        line-height: 48px !important;
        font-weight: 800 !important;
    }

    #pegasus-occ-section {
        width: 100% !important;
        max-width: 1200px !important;
        margin: 24px auto 40px !important;
    }

    .new-design-service .add-services-new-container .item-service-slide:nth-child(-n+7) {
        visibility: visible !important;
    }
}

/* --------------------------------------------------------------------------
   3. LAPTOP & ORTA BOY EKRANLAR (992px - 1199px)
   -------------------------------------------------------------------------- */
@media (min-width: 992px) and (max-width: 1199px) {
    header.o-header, .js-o-header {
        height: 60px !important;
    }
    
    .o-header__row {
        padding-left: 20px !important;
        padding-right: 20px !important;
    }

    #occ-live-indicator {
        display: none !important;
    }

    #pgsFlySearchContainer, .Search360__contentContainer {
        width: 96% !important;
        max-width: 1000px !important;
        height: auto !important;
        min-height: 240px !important;
        margin-left: auto !important;
        margin-right: auto !important;
        padding: 16px 20px !important;
        border-radius: 16px !important;
    }

    .SelectBox__form-wrapper.tstnm_fly_search_tab_1_departure_area,
    .SelectBox__form-wrapper.js-departure,
    .SelectBox__form-wrapper.tstnm_fly_search_tab_1_arrival_area,
    .SelectBox__form-wrapper.js-arrival {
        width: auto !important;
        min-width: 115px !important;
    }

    .SearchCheapFlight__search-button,
    #scf_searchButton {
        margin-right: 12px !important;
    }

    #pegasus-occ-section {
        width: 96% !important;
        max-width: 1000px !important;
        margin: 20px auto !important;
    }

    .new-design-service .add-services-new-container .item-service-slide:nth-child(-n+5) {
        visibility: visible !important;
    }
}

/* --------------------------------------------------------------------------
   4. TABLET EKRANLAR (641px - 991px)
   -------------------------------------------------------------------------- */
@media (min-width: 641px) and (max-width: 991px) {
    header.o-header, .js-o-header {
        height: 60px !important;
        position: relative !important;
    }

    .o-header__row {
        padding-left: 16px !important;
        padding-right: 16px !important;
    }

    #occ-live-indicator {
        display: none !important;
    }

    /* Arama Kartı Tablette Akışkan */
    #pgsFlySearchContainer, .Search360__contentContainer {
        width: 94% !important;
        max-width: 100% !important;
        height: auto !important;
        margin: 0 auto 24px !important;
        padding: 20px 16px !important;
        border-radius: 16px !important;
    }

    .Search360__navigationContainer {
        overflow-x: auto !important;
        -webkit-overflow-scrolling: touch;
    }

    .Tabs__wrapper {
        display: flex !important;
        flex-wrap: nowrap !important;
        min-width: 100% !important;
    }

    .SearchCheapFlight__flight-search-direction {
        display: flex !important;
        flex-direction: column !important;
        gap: 14px !important;
        width: 100% !important;
    }

    .SearchCheapFlight__fly-search-form-container {
        display: flex !important;
        flex-wrap: wrap !important;
        gap: 12px !important;
        width: 100% !important;
    }

    .SearchCheapFlight__fly-search-form-group {
        display: flex !important;
        align-items: center !important;
        flex: 1 1 calc(50% - 10px) !important;
        min-width: 280px !important;
    }

    .SelectBox__form-wrapper.tstnm_fly_search_tab_1_departure_area,
    .SelectBox__form-wrapper.js-departure,
    .SelectBox__form-wrapper.tstnm_fly_search_tab_1_arrival_area,
    .SelectBox__form-wrapper.js-arrival {
        width: auto !important;
        flex: 1 1 auto !important;
        height: 60px !important;
    }

    .flatpickr-wrapper {
        flex: 1 1 calc(50% - 10px) !important;
        min-width: 260px !important;
    }

    .SearchCheapFlight__passenger-form-group {
        flex: 1 1 100% !important;
        max-width: 300px !important;
    }

    .SearchCheapFlight__search-button,
    #scf_searchButton {
        margin: 12px 0 0 0 !important;
        width: 100% !important;
        display: flex !important;
        justify-content: center !important;
    }

    #hype-search_cheap_flight_search_button,
    button.tstnm_fly_search_tab_1_submit_btn,
    .SearchButton__orange-button {
        width: 100% !important;
        max-width: 360px !important;
        height: 50px !important;
    }

    /* OCC Section Tablet */
    #pegasus-occ-section {
        width: 94% !important;
        margin: 20px auto !important;
    }

    .new-design-service .add-services-new-container .item-service-slide:nth-child(-n+4) {
        visibility: visible !important;
    }
}

/* --------------------------------------------------------------------------
   5. MOBİL EKRANLAR (<= 640px)
   -------------------------------------------------------------------------- */
@media (max-width: 640px) {
    header.o-header, .js-o-header {
        height: 56px !important;
        position: relative !important;
    }

    .o-header__row {
        height: 56px !important;
        padding-left: 12px !important;
        padding-right: 12px !important;
    }

    .o-header__logo img {
        height: 24px !important;
        width: 130px !important;
    }

    #occ-live-indicator {
        display: none !important;
    }

    /* Bilet Arama Kutusu Mobilde Tam Oturan Dikey Akış */
    #pgsFlySearchContainer, .Search360__contentContainer {
        width: calc(100% - 20px) !important;
        margin: -30px auto 20px !important;
        padding: 14px 12px !important;
        border-radius: 12px !important;
        height: auto !important;
        min-height: 0 !important;
    }

    .Tabs__wrapper {
        display: flex !important;
        overflow-x: auto !important;
        white-space: nowrap !important;
        -webkit-overflow-scrolling: touch;
        padding-bottom: 6px !important;
    }

    .Tabs__item {
        flex: 0 0 auto !important;
        padding: 8px 12px !important;
    }

    .SearchCheapFlight__flight-direction {
        margin: 10px 0 !important;
    }

    .DirectionButtons {
        width: 100% !important;
    }

    .SearchCheapFlight__flight-search-direction {
        display: flex !important;
        flex-direction: column !important;
        gap: 10px !important;
        width: 100% !important;
    }

    .SearchCheapFlight__fly-search-form-container {
        display: flex !important;
        flex-direction: column !important;
        gap: 10px !important;
        width: 100% !important;
    }

    .SearchCheapFlight__fly-search-form-group {
        display: flex !important;
        width: 100% !important;
        gap: 8px !important;
        align-items: center !important;
    }

    .SelectBox__form-wrapper.tstnm_fly_search_tab_1_departure_area,
    .SelectBox__form-wrapper.js-departure,
    .SelectBox__form-wrapper.tstnm_fly_search_tab_1_arrival_area,
    .SelectBox__form-wrapper.js-arrival {
        width: calc(50% - 20px) !important;
        flex: 1 1 auto !important;
        height: 56px !important;
        border-radius: 8px !important;
    }

    .SearchCheapFlight__switch-location {
        width: 32px !important;
        height: 32px !important;
        min-width: 32px !important;
        min-height: 32px !important;
    }

    .flatpickr-wrapper {
        width: 100% !important;
    }

    .DateInput {
        width: calc(50% - 18px) !important;
        flex: 1 1 auto !important;
        height: 56px !important;
    }

    .SearchCheapFlight__passenger-form-group {
        width: 100% !important;
        height: 56px !important;
    }

    .PassengerSelect__wrapper {
        width: 100% !important;
        height: 56px !important;
    }

    .SearchCheapFlight__search-button,
    #scf_searchButton {
        margin: 8px 0 0 0 !important;
        width: 100% !important;
    }

    #hype-search_cheap_flight_search_button,
    button.tstnm_fly_search_tab_1_submit_btn,
    .SearchButton__orange-button {
        width: 100% !important;
        height: 50px !important;
        font-size: 16px !important;
        margin: 0 !important;
    }

    /* OCC Section Mobilde Akıcı Dikey Düzen */
    #pegasus-occ-section {
        width: calc(100% - 20px) !important;
        margin: 16px auto !important;
    }

    .occ-flight-card {
        padding: 16px !important;
    }

    /* OCC Hat / Şehir Seçici Mobilde Dikey */
    #occ-route-bar {
        flex-direction: column !important;
        align-items: stretch !important;
        gap: 8px !important;
    }

    #occ-route-bar select {
        width: 100% !important;
    }

    /* OCC Gün Tabları Yatay Kaydırma */
    #occ-day-tabs {
        overflow-x: auto !important;
        flex-wrap: nowrap !important;
        justify-content: flex-start !important;
        padding-bottom: 6px !important;
        -webkit-overflow-scrolling: touch;
    }

    #occ-day-tabs button {
        flex: 0 0 auto !important;
    }

    /* Uçuş Zaman Çizelgesi ve Yapay Zeka Kutusu Mobilde Alt Alta */
    .occ-flight-main-row {
        flex-direction: column !important;
        gap: 12px !important;
    }

    .occ-prediction-box {
        width: 100% !important;
        margin-top: 8px !important;
    }

    /* Ek Hizmetler Mobilde */
    .new-design-service .add-services-new-container .item-service-slide {
        visibility: visible !important;
    }

    /* E-Bülten Pop-up Mobilde Taşmayı Engelle */
    .enl-popup__cnt {
        width: calc(100vw - 32px) !important;
        max-width: calc(100vw - 32px) !important;
        left: 16px !important;
        right: 16px !important;
        bottom: 70px !important;
    }
}

/* --------------------------------------------------------------------------
   6. EK HİZMETLER SLIDER & ORTAK LOGO GÖRÜNÜRLÜK KURALLARI
   -------------------------------------------------------------------------- */
.new-design-service .add-services-new-container .item-service-slide.swiper-slide-visible {
    visibility: visible !important;
}

.new-design-service .add-services-new-container .item-service {
    opacity: 1 !important;
    visibility: visible !important;
}

.new-design-service .add-services-new-container .item-service img {
    display: inline-block !important;
    max-width: 100% !important;
}

/* --------------------------------------------------------------------------
   7. POP-UP & FLOATING ACTION BUTTONS Z-INDEX
   -------------------------------------------------------------------------- */
.act-btns-wrapper,
.act-btns-wrapper__end {
    z-index: 2147483640 !important;
}

.enl-popup {
    position: relative !important;
    z-index: 2147483641 !important;
    pointer-events: auto !important;
}

.enl-popup__cnt:not(.enl-popup__cnt--shw) {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
}

/* --------------------------------------------------------------------------
   8. ENGELLEYİCİ A/B TEST VEYA BOŞ OVERLAYLERİ TEMİZLE
   -------------------------------------------------------------------------- */
.hype-season-popup-overlay,
.hype-camp-baggage-popup,
.hype_popup_hu-container,
.pgs-dom1h-info-overlay {
    display: none !important;
    visibility: hidden !important;
    pointer-events: none !important;
    opacity: 0 !important;
}
"""

css_path.write_text(responsive_css, encoding="utf-8")
print("[OK] Successfully written modern, responsive CSS into pixel-perfect-overrides.css")
