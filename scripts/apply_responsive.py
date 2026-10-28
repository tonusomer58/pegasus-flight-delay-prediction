from pathlib import Path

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

/* Bozuk veya gereksiz overlay/chatbot öğelerini gizle */
.cbot-animation-holder,
.cbot-count-badge,
.cbot-dialog-button-regular,
.cbot-center-page-popup-overlay,
.cbot-spinner-overlay,
.cbot-survey-fadebg,
.cbot-channel-widget,
.hype-season-popup-overlay,
.hype-camp-baggage-popup,
.hype_popup_hu-container,
.pgs-dom1h-info-overlay {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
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

    .main-banner__passenger-right-logo {
        display: none !important;
    }

    /* Bilet Arama Kutusu Tablet */
    #pgsFlySearchContainer, .Search360__contentContainer {
        width: 94% !important;
        max-width: 740px !important;
        height: auto !important;
        margin: -40px auto 24px !important;
        padding: 16px 20px !important;
        border-radius: 16px !important;
        box-shadow: rgba(0, 0, 0, 0.1) 0px 8px 24px 0px !important;
        background: #ffffff !important;
        position: relative !important;
        z-index: 10 !important;
    }

    .Search360__navigationContainer {
        overflow-x: auto !important;
        -webkit-overflow-scrolling: touch !important;
        scrollbar-width: none !important;
        margin-bottom: 8px !important;
    }

    .Search360__navigationContainer::-webkit-scrollbar {
        display: none !important;
    }

    .Tabs__wrapper {
        display: flex !important;
        flex-wrap: nowrap !important;
        width: max-content !important;
        min-width: 100% !important;
    }

    .Tabs__item {
        flex: 0 0 auto !important;
        white-space: nowrap !important;
        padding: 10px 14px !important;
    }

    .SearchCheapFlight__flight-search-direction {
        display: flex !important;
        flex-direction: column !important;
        gap: 12px !important;
        width: 100% !important;
    }

    .SearchCheapFlight__fly-search-form-container {
        display: flex !important;
        flex-wrap: wrap !important;
        gap: 12px !important;
        width: 100% !important;
    }

    /* Satır 1: Kalkış/Varış (Sol 50%) ve Tarihler (Sağ 50%) */
    .SearchCheapFlight__fly-search-form-group {
        flex: 1 1 calc(50% - 6px) !important;
        min-width: 280px !important;
        display: flex !important;
        align-items: center !important;
        gap: 6px !important;
    }

    .flatpickr-wrapper {
        flex: 1 1 calc(50% - 6px) !important;
        min-width: 280px !important;
        display: flex !important;
        align-items: center !important;
    }

    /* Satır 2: Yolcu (Sol 50%) ve Arama Butonu (Sağ 50%) */
    .SearchCheapFlight__passenger-form-group {
        flex: 1 1 calc(50% - 6px) !important;
        min-width: 240px !important;
        position: relative !important;
    }

    .PassengerSelect__wrapper {
        position: relative !important;
        display: flex !important;
        flex-direction: column !important;
        justify-content: center !important;
        height: 52px !important;
        padding-top: 14px !important;
    }

    .PassengerSelect__label {
        position: absolute !important;
        top: 4px !important;
        left: 0 !important;
        font-size: 11px !important;
        line-height: 14px !important;
        color: #687588 !important;
        font-weight: 600 !important;
    }

    .PassengerSelect__input {
        font-size: 15px !important;
        font-weight: 700 !important;
        color: #1a202c !important;
        background: transparent !important;
        border: none !important;
        padding: 0 !important;
        margin: 0 !important;
    }

    .SearchCheapFlight__search-button,
    #scf_searchButton {
        flex: 1 1 calc(50% - 6px) !important;
        min-width: 240px !important;
        margin: 0 !important;
        display: flex !important;
        align-items: center !important;
        justify-content: flex-end !important;
    }

    #hype-search_cheap_flight_search_button,
    button.tstnm_fly_search_tab_1_submit_btn,
    .SearchButton__orange-button {
        width: 100% !important;
        height: 48px !important;
        min-height: 48px !important;
        border-radius: 8px !important;
        font-size: 16px !important;
        line-height: 48px !important;
        font-weight: 800 !important;
    }

    /* OCC Section Tablet */
    #pegasus-occ-section {
        width: 94% !important;
        max-width: 740px !important;
        margin: 20px auto !important;
    }

    #occ-day-tabs {
        display: flex !important;
        flex-wrap: nowrap !important;
        overflow-x: auto !important;
        -webkit-overflow-scrolling: touch !important;
        gap: 8px !important;
        padding: 4px 2px 8px 2px !important;
        scrollbar-width: thin !important;
    }

    #occ-day-tabs button {
        flex: 0 0 88px !important;
        min-width: 88px !important;
    }

    .new-design-service .add-services-new-container .item-service-slide:nth-child(-n+5) {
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

    .main-banner__passenger-right-logo {
        display: none !important;
    }

    /* Bilet Arama Kutusu Mobilde Dikey Akıcı Tasarım */
    #pgsFlySearchContainer, .Search360__contentContainer {
        width: calc(100% - 24px) !important;
        margin: -30px auto 20px !important;
        padding: 14px 12px !important;
        border-radius: 14px !important;
        height: auto !important;
        min-height: 0 !important;
        box-shadow: 0 4px 18px rgba(0,0,0,0.12) !important;
        background: #ffffff !important;
        position: relative !important;
        z-index: 10 !important;
    }

    .Search360__navigationContainer {
        overflow-x: auto !important;
        -webkit-overflow-scrolling: touch !important;
        scrollbar-width: none !important;
        margin-bottom: 10px !important;
        padding-bottom: 2px !important;
    }

    .Search360__navigationContainer::-webkit-scrollbar {
        display: none !important;
    }

    .Tabs__wrapper {
        display: flex !important;
        flex-wrap: nowrap !important;
        width: max-content !important;
        min-width: 100% !important;
    }

    .Tabs__item {
        flex: 0 0 auto !important;
        white-space: nowrap !important;
        padding: 8px 12px !important;
        font-size: 13px !important;
    }

    .SearchCheapFlight__flight-direction {
        margin: 8px 0 !important;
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

    /* Satır 1: Nereden / Nereye */
    .SearchCheapFlight__fly-search-form-group {
        display: flex !important;
        width: 100% !important;
        gap: 6px !important;
        align-items: center !important;
        border: 1px solid #e2e8f0 !important;
        border-radius: 8px !important;
        padding: 4px 6px !important;
        box-sizing: border-box !important;
    }

    .SelectBox__form-wrapper.tstnm_fly_search_tab_1_departure_area,
    .SelectBox__form-wrapper.js-departure,
    .SelectBox__form-wrapper.tstnm_fly_search_tab_1_arrival_area,
    .SelectBox__form-wrapper.js-arrival {
        flex: 1 1 0 !important;
        min-width: 0 !important;
        width: auto !important;
        height: 48px !important;
        position: relative !important;
    }

    .SearchCheapFlight__switch-location {
        width: 28px !important;
        height: 28px !important;
        min-width: 28px !important;
        min-height: 28px !important;
        flex: 0 0 28px !important;
    }

    /* Satır 2: Tarihler */
    .flatpickr-wrapper {
        display: flex !important;
        width: 100% !important;
        align-items: center !important;
        gap: 6px !important;
        border: 1px solid #e2e8f0 !important;
        border-radius: 8px !important;
        padding: 4px 6px !important;
        box-sizing: border-box !important;
    }

    .DateInput {
        flex: 1 1 0 !important;
        min-width: 0 !important;
        height: 48px !important;
    }

    /* Satır 3: Yolcu */
    .SearchCheapFlight__passenger-form-group {
        width: 100% !important;
        border: 1px solid #e2e8f0 !important;
        border-radius: 8px !important;
        padding: 4px 10px !important;
        height: 52px !important;
        box-sizing: border-box !important;
    }

    .PassengerSelect__wrapper {
        position: relative !important;
        display: flex !important;
        flex-direction: column !important;
        justify-content: center !important;
        height: 100% !important;
        padding-top: 14px !important;
    }

    .PassengerSelect__label {
        position: absolute !important;
        top: 2px !important;
        left: 0 !important;
        font-size: 11px !important;
        line-height: 14px !important;
        color: #687588 !important;
        font-weight: 600 !important;
    }

    .PassengerSelect__input {
        font-size: 15px !important;
        font-weight: 700 !important;
        color: #1a202c !important;
        background: transparent !important;
        border: none !important;
        padding: 0 !important;
        margin: 0 !important;
    }

    /* Satır 4: Buton */
    .SearchCheapFlight__search-button,
    #scf_searchButton {
        margin: 4px 0 0 0 !important;
        width: 100% !important;
    }

    #hype-search_cheap_flight_search_button,
    button.tstnm_fly_search_tab_1_submit_btn,
    .SearchButton__orange-button {
        width: 100% !important;
        height: 50px !important;
        font-size: 16px !important;
        line-height: 50px !important;
        font-weight: 800 !important;
        border-radius: 8px !important;
        margin: 0 !important;
    }

    /* OCC Section Mobilde Akıcı Dikey Düzen */
    #pegasus-occ-section {
        width: calc(100% - 24px) !important;
        margin: 16px auto !important;
    }

    .occ-flight-card {
        padding: 14px !important;
    }

    /* OCC Hat / Şehir Seçici */
    #occ-route-bar {
        display: flex !important;
        flex-wrap: wrap !important;
        align-items: center !important;
        gap: 8px !important;
    }

    #occ-route-bar select {
        flex: 1 1 calc(50% - 24px) !important;
        min-width: 120px !important;
        font-size: 13px !important;
        padding: 6px 8px !important;
    }

    /* OCC Gün Tabları Yatay Kaydırma */
    #occ-day-tabs {
        display: flex !important;
        flex-wrap: nowrap !important;
        overflow-x: auto !important;
        -webkit-overflow-scrolling: touch !important;
        gap: 8px !important;
        padding: 4px 2px 8px 2px !important;
        scrollbar-width: thin !important;
    }

    #occ-day-tabs button {
        flex: 0 0 84px !important;
        min-width: 84px !important;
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

    /* Ek Hizmetler Mobilde Yatay Akış */
    .new-design-service {
        padding: 20px 0 !important;
    }

    .new-design-service .add-services-new-container {
        padding: 0 12px !important;
        width: 100% !important;
    }

    .new-design-service .item-service-swiper {
        overflow-x: auto !important;
        -webkit-overflow-scrolling: touch !important;
        scrollbar-width: none !important;
    }

    .new-design-service .item-service-swiper::-webkit-scrollbar {
        display: none !important;
    }

    .new-design-service .swiper-wrapper {
        display: flex !important;
        flex-wrap: nowrap !important;
        width: max-content !important;
        gap: 10px !important;
    }

    .new-design-service .item-service-slide {
        flex: 0 0 110px !important;
        width: 110px !important;
        min-width: 110px !important;
        visibility: visible !important;
        margin: 0 !important;
    }

    /* E-Bülten Pop-up Mobilde Taşmayı Engelle */
    .act-btns-wrapper {
        bottom: 12px !important;
        right: 12px !important;
        z-index: 99999 !important;
    }

    .enl-popup__cnt {
        position: fixed !important;
        bottom: 72px !important;
        left: 12px !important;
        right: 12px !important;
        width: calc(100vw - 24px) !important;
        max-width: calc(100vw - 24px) !important;
        border-radius: 16px !important;
        box-shadow: 0 12px 32px rgba(0, 0, 0, 0.25) !important;
    }

    .enl-popup__hdr__img {
        display: none !important;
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
"""

css_path.write_text(responsive_css, encoding="utf-8")
print("[OK] Successfully written refined responsive CSS into pixel-perfect-overrides.css")
