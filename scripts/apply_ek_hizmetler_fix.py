from pathlib import Path

# 1. Update index.html to remove the orphan title-row
html_path = Path("src/ui/static/index.html")
content = html_path.read_text(encoding="utf-8")

orphan_title = """<div class="zone-section__col__12" data-page-widget-id="2c6af341-a8a1-429e-b219-0f364ed0ed75"> <div class="title-row">
<h1 class="title"><span>En Ucuz Uçak Biletleri</span></h1>
</div>
<!-- Widget Succ -->
</div>"""

if orphan_title in content:
    content = content.replace(orphan_title, "")
    html_path.write_text(content, encoding="utf-8")
    print("[OK] Removed orphan 'En Ucuz Uçak Biletleri' title block from index.html")
else:
    # Try alternate spacing
    import re
    content = re.sub(r'<div class="zone-section__col__12"[^>]*>\s*<div class="title-row">\s*<h1 class="title"><span>En Ucuz Uçak Biletleri</span></h1>\s*</div>\s*(?:<!-- Widget Succ -->\s*)?</div>', '', content)
    html_path.write_text(content, encoding="utf-8")
    print("[OK] Regex removed orphan 'En Ucuz Uçak Biletleri' title block from index.html")

# 2. Append the pixel-perfect Ek Hizmetler rules into pixel-perfect-overrides.css
css_path = Path("src/ui/static/assets/pixel-perfect-overrides.css")
css_content = css_path.read_text(encoding="utf-8")

# Remove any old section 6 rules in pixel-perfect-overrides.css
if "/* --------------------------------------------------------------------------\n   6. EK HİZMETLER SLIDER" in css_content:
    s_idx = css_content.find("/* --------------------------------------------------------------------------\n   6. EK HİZMETLER SLIDER")
    e_idx = css_content.find("/* --------------------------------------------------------------------------\n   7. POP-UP", s_idx)
    if s_idx != -1 and e_idx != -1:
        css_content = css_content[:s_idx] + css_content[e_idx:]

ek_hizmetler_css = """/* --------------------------------------------------------------------------
   6. EK HİZMETLER (UÇUŞUNA EK HİZMET EKLE) 1:1 FLYPGS KALİBRASYONU
   Masaüstünde tam 7 kart gösterilir, 8+ kartlar gizlenir. Sağdaki dairesel ok (>)
   7. kartın hemen yanında temiz bir şekilde yer alır, kartların üstüne binmez.
   -------------------------------------------------------------------------- */
.title-row, h1.title {
    display: none !important;
}

.new-design-service {
    margin: 40px auto 60px !important;
    width: 100% !important;
    max-width: 100vw !important;
    position: relative !important;
}

.new-design-service .container {
    max-width: 1200px !important;
    margin: 0 auto !important;
    padding: 0 !important;
}

.new-design-service .new-service-add-title {
    font-size: 32px !important;
    font-weight: 700 !important;
    letter-spacing: -0.4px !important;
    text-align: center !important;
    color: rgb(48, 70, 89) !important;
    margin-bottom: 24px !important;
}

.new-design-service .add-services-new-container {
    width: 100% !important;
    max-width: 1200px !important;
    margin: 0 auto !important;
}

.new-design-service .item-service-list {
    width: 100% !important;
    display: flex !important;
    justify-content: center !important;
    position: relative !important;
}

@media (min-width: 1200px) {
    .new-design-service .item-service-swiper {
        width: 1180px !important;
        max-width: 1180px !important;
        padding: 10px 52px 20px 52px !important;
        overflow: hidden !important;
        position: relative !important;
    }

    .new-design-service .swiper-wrapper {
        display: flex !important;
        width: max-content !important;
        align-items: center !important;
    }

    .new-design-service .item-service-slide {
        width: 142px !important;
        min-width: 142px !important;
        max-width: 142px !important;
        height: 180px !important;
        margin-right: 12px !important;
        display: flex !important;
        justify-content: center !important;
        align-items: center !important;
        transition: opacity 0.3s ease, visibility 0.3s ease !important;
    }

    .new-design-service .item-service-slide.swiper-slide-visible {
        visibility: visible !important;
        opacity: 1 !important;
        pointer-events: auto !important;
    }

    .new-design-service .item-service-slide.swiper-slide-visible .item-service {
        visibility: visible !important;
        opacity: 1 !important;
        pointer-events: auto !important;
    }

    .new-design-service .item-service-slide:not(.swiper-slide-visible) {
        visibility: hidden !important;
        opacity: 0 !important;
        pointer-events: none !important;
    }

    .new-design-service .item-service-slide:not(.swiper-slide-visible) .item-service {
        visibility: hidden !important;
        opacity: 0 !important;
        pointer-events: none !important;
    }

    .new-design-service .item-service {
        width: 142px !important;
        height: 180px !important;
        background: #ffffff !important;
        border-radius: 12px !important;
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.06) !important;
        display: flex !important;
        flex-direction: column !important;
        justify-content: space-between !important;
        position: relative !important;
    }

    .new-design-service .item-service-swiper__next,
    .new-design-service .item-service-swiper__prev {
        position: absolute !important;
        top: 50% !important;
        transform: translateY(-50%) !important;
        width: 40px !important;
        height: 40px !important;
        min-width: 40px !important;
        min-height: 40px !important;
        border-radius: 50% !important;
        background: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1) !important;
        cursor: pointer !important;
        z-index: 50 !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        margin: 0 !important;
        outline: none !important;
    }

    .new-design-service .item-service-swiper__next {
        right: 4px !important;
        left: auto !important;
    }

    .new-design-service .item-service-swiper__prev {
        left: 4px !important;
        right: auto !important;
    }

    .new-design-service .item-service-swiper__next.swiper-button-disabled,
    .new-design-service .item-service-swiper__prev.swiper-button-disabled,
    .new-design-service .item-service-swiper__next.swiper-button-lock,
    .new-design-service .item-service-swiper__prev.swiper-button-lock {
        display: none !important;
        opacity: 0 !important;
        pointer-events: none !important;
    }

    .new-design-service .item-service-swiper__next::after {
        content: '' !important;
        display: inline-block !important;
        width: 9px !important;
        height: 9px !important;
        border-top: 2px solid #556070 !important;
        border-right: 2px solid #556070 !important;
        transform: rotate(45deg) !important;
        margin-right: 3px !important;
    }

    .new-design-service .item-service-swiper__prev::after {
        content: '' !important;
        display: inline-block !important;
        width: 9px !important;
        height: 9px !important;
        border-bottom: 2px solid #556070 !important;
        border-left: 2px solid #556070 !important;
        transform: rotate(45deg) !important;
        margin-left: 3px !important;
    }
}

"""

# Insert before section 7
insert_idx = css_content.find("/* --------------------------------------------------------------------------\n   7. POP-UP")
if insert_idx != -1:
    css_content = css_content[:insert_idx] + ek_hizmetler_css + css_content[insert_idx:]
else:
    css_content += "\n" + ek_hizmetler_css

css_path.write_text(css_content, encoding="utf-8")
print("[OK] Successfully integrated 1:1 Ek Hizmetler rules into pixel-perfect-overrides.css")
