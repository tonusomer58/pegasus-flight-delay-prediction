from pathlib import Path
import re

css_path = Path("src/ui/static/assets/pixel-perfect-overrides.css")
content = css_path.read_text(encoding="utf-8")

# 1. Update Global Header Rule to be ALWAYS FIXED across all viewports
fixed_header_css = """/* --------------------------------------------------------------------------
   2. HER ZAMAN SABİT (FIXED / STICKY) HEADER
   Sayfa aşağı kaydırıldığında daima ekranın en üstünde sabit (pinned) kalır.
   -------------------------------------------------------------------------- */
header.o-header, .js-o-header {
    position: fixed !important;
    top: 0 !important;
    left: 0 !important;
    right: 0 !important;
    width: 100% !important;
    max-width: 100vw !important;
    height: 60px !important;
    min-height: 60px !important;
    margin: 0 !important;
    padding: 0 !important;
    background: #ffffff !important;
    box-shadow: rgba(0, 0, 0, 0.08) 0px 2px 8px 0px !important;
    border-bottom: 2px solid #f7a500 !important;
    z-index: 999999 !important;
    display: block !important;
}

body {
    padding-top: 60px !important;
}

@media (max-width: 640px) {
    header.o-header, .js-o-header {
        height: 56px !important;
        min-height: 56px !important;
    }
    body {
        padding-top: 56px !important;
    }
}
"""

# Replace in pixel-perfect-overrides.css
# Find section 2
s_idx = content.find("/* --------------------------------------------------------------------------\n   2. DESKTOP KALİBRASYON")
if s_idx != -1:
    # Look for existing header.o-header inside desktop
    # We replace section 2 header definition or prepend fixed_header_css
    pass

# We can replace all header position rules cleanly
content = re.sub(
    r'header\.o-header,\s*\.js-o-header\s*\{[^}]*position:[^}]*\}',
    '',
    content
)

# Put fixed_header_css right after section 1
sec1_end = content.find("/* --------------------------------------------------------------------------\n   2. DESKTOP KALİBRASYON")
if sec1_end != -1:
    content = content[:sec1_end] + fixed_header_css + "\n" + content[sec1_end:]
else:
    content += "\n" + fixed_header_css

css_path.write_text(content, encoding="utf-8")
print("[OK] Successfully applied fixed header rules to pixel-perfect-overrides.css")
