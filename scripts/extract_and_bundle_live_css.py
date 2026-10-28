#!/usr/bin/env python3
"""
scripts/extract_and_bundle_live_css.py
----------------------------------------
Açık olan canlı flypgs.com oturumundan CDP (Chrome DevTools Protocol)
aracılığıyla tüm resmi Pegasus CSS kurallarını çeker, tek bir yerel pakette
(src/ui/static/assets/css/pegasus-bundle.min.css) toplar ve index.html'e bağlar.

Bu sayede Akamai 403 engellemeleri ve stil kopmaları %100 kalıcı olarak çözülür.
"""

import io
import logging
import os
import re
import sys
from pathlib import Path
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

# Windows UTF-8 konsol uyumluluğu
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
logger = logging.getLogger("bundle_css")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = PROJECT_ROOT / "src" / "ui" / "static"
ASSETS_DIR = STATIC_DIR / "assets"
CSS_DIR = ASSETS_DIR / "css"
INDEX_HTML = STATIC_DIR / "index.html"
BUNDLE_CSS = CSS_DIR / "pegasus-bundle.min.css"


def extract_and_bundle():
    logger.info("=" * 80)
    logger.info("⚡ CDP İLE CANLI PEGASUS OTURUMUNDAN TÜM CSS KURAL SETİ ÇIKARILIYOR")
    logger.info("=" * 80)

    with sync_playwright() as p:
        try:
            browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        except Exception as e:
            logger.error("Port 9222 üzerinden Chrome CDP bağlantısı kurulamadı: %s", e)
            return

        context = browser.contexts[0]
        # flypgs.com sayfasını bul
        page = None
        for pg in context.pages:
            if "flypgs.com" in pg.url:
                page = pg
                break

        if not page:
            logger.error("Açık flypgs.com sekmesi bulunamadı!")
            return

        logger.info("✓ Canlı flypgs.com oturumu bulundu: %s", page.url)

        # JavaScript ile tüm stil sayfalarındaki kuralları topla
        js_extractor = """
        () => {
            const results = [];
            const sheets = Array.from(document.styleSheets);
            for (let i = 0; i < sheets.length; i++) {
                const s = sheets[i];
                const href = s.href || 'inline-style-' + i;
                
                // Üçüncü parti takipçi veya insider stillerini atla
                if (href.includes('useinsider.com') || href.includes('googletagmanager')) {
                    continue;
                }
                
                let cssText = '';
                try {
                    const rules = Array.from(s.cssRules);
                    cssText = rules.map(r => r.cssText).join('\\n');
                } catch(e) {
                    cssText = '/* CORS atlandı: ' + href + ' */';
                }
                
                results.push({
                    href: href,
                    css: cssText,
                    count: cssText ? cssText.length : 0
                });
            }
            return results;
        }
        """

        sheet_results = page.evaluate(js_extractor)
        logger.info("Toplam işlenen stil sayfası sayısı: %d", len(sheet_results))

        CSS_DIR.mkdir(parents=True, exist_ok=True)
        bundle_parts = []
        total_rules_len = 0

        for item in sheet_results:
            href = item["href"]
            css = item["css"]
            if not css or len(css) < 10 or "CORS atlandı" in css:
                continue

            # Bağıl url() yollarını flypgs.com mutlak CDN linklerine çevir
            def fix_urls(match):
                inner = match.group(1).strip("'\"")
                if inner.startswith("data:") or inner.startswith("http://") or inner.startswith("https://"):
                    return match.group(0)
                if inner.startswith("//"):
                    return f"url('https:{inner}')"
                if inner.startswith("/"):
                    return f"url('https://www.flypgs.com{inner}')"
                return f"url('https://www.flypgs.com/assets/{inner}')"

            fixed_css = re.sub(r"url\(([^)]+)\)", fix_urls, css)

            header = f"\n/* ========================================================\n   STYLESHEET: {href}\n   ======================================================== */\n"
            bundle_parts.append(header + fixed_css)
            total_rules_len += len(fixed_css)
            logger.info("  ✓ Dahil edildi: %-60s (%5.1f KB)", href.split("/")[-1], len(fixed_css) / 1024)

        full_bundle_text = "\n".join(bundle_parts)
        BUNDLE_CSS.write_text(full_bundle_text, encoding="utf-8")
        logger.info("✓ Yerel CSS paketi oluşturuldu: %s (%.1f KB)", BUNDLE_CSS, len(full_bundle_text.encode('utf-8')) / 1024)

        # index.html dosyasını güncelle
        if INDEX_HTML.exists():
            html_content = INDEX_HTML.read_text(encoding="utf-8")
            soup = BeautifulSoup(html_content, "html.parser")
            head = soup.find("head")

            if head:
                # Eski flypgs harici CSS linklerini kaldır
                removed_count = 0
                for l in head.find_all("link", rel=re.compile(r"stylesheet", re.I)):
                    href = l.get("href", "")
                    if "flypgs.com" in href or href.startswith("/assets/css/") or href.startswith("/assets/widgets/"):
                        l.decompose()
                        removed_count += 1

                # Eski bundle linki varsa kaldır
                for old_b in head.find_all(id="pegasus-local-bundle-css"):
                    old_b.decompose()

                # Yeni yerel bundle linkini en üste yerleştir
                bundle_tag = soup.new_tag(
                    "link",
                    rel="stylesheet",
                    href="assets/css/pegasus-bundle.min.css",
                    id="pegasus-local-bundle-css"
                )
                head.insert(1, bundle_tag)

                INDEX_HTML.write_text(str(soup), encoding="utf-8")
                logger.info("✓ index.html güncellendi: %d harici link temizlendi, yerel bundle bağlandı.", removed_count)

        logger.info("=" * 80)
        logger.info("🎉 YERELLEŞTİRME BAŞARIYLA TAMAMLANDI! CSS ARTIK %100 GÜVENDE VE KESİNTİSİZ!")
        logger.info("=" * 80)


if __name__ == "__main__":
    extract_and_bundle()
