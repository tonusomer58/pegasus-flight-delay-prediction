import sys
import io
from pathlib import Path

# Fix console encoding
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

html_path = Path('src/ui/static/index.html')
content = html_path.read_text(encoding='utf-8')

old_base = '<base href="https://www.flypgs.com/"/>'
if old_base in content:
    content = content.replace(old_base, '')
    print("[OK] Removed <base href>")
else:
    print("[SKIP] <base href> not present")

# Replace absolute CDN / flypgs links
content = content.replace('https://cdnp.flypgs.com//files/', '/files/')
content = content.replace('https://cdnp.flypgs.com/files/', '/files/')
content = content.replace('https://www.flypgs.com/assets/', '/assets/')
content = content.replace('https://www.flypgs.com/files/', '/files/')

# Write back
html_path.write_text(content, encoding='utf-8')
print(f"[OK] index.html updated successfully ({len(content)} bytes)")

# Update pixel-perfect-overrides.css
css_path = Path('src/ui/static/assets/pixel-perfect-overrides.css')
css_content = css_path.read_text(encoding='utf-8')

extra_css = """
/* 11. Uçuşuna Ek Hizmet Ekle Slider & Logo Görüntüleme İyileştirmeleri */
.new-design-service .add-services-new-container .item-service-slide:nth-child(-n+7) {
    visibility: visible !important;
}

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
"""

if "/* 11. Uçuşuna Ek Hizmet Ekle Slider" not in css_content:
    css_content += extra_css
    css_path.write_text(css_content, encoding='utf-8')
    print("[OK] pixel-perfect-overrides.css updated with Ek Hizmetler visibility rules")
else:
    print("[SKIP] Ek Hizmetler visibility rules already in CSS")
