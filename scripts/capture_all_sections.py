import asyncio
import sys
import io
from pathlib import Path
from playwright.async_api import async_playwright

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

async def capture_sections():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={'width': 1920, 'height': 1080})
        
        await page.goto("http://127.0.0.1:8000/", wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)
        
        # Scroll gently to trigger everything
        await page.evaluate('''async () => {
            const distance = 500;
            const delay = 60;
            while (document.scrollingElement.scrollTop + window.innerHeight < document.scrollingElement.scrollHeight) {
                document.scrollingElement.scrollBy(0, distance);
                await new Promise(resolve => setTimeout(resolve, delay));
            }
            await new Promise(resolve => setTimeout(resolve, 500));
            document.scrollingElement.scrollTo(0, 0);
        }''')
        await page.wait_for_timeout(1500)
        
        sections = [
            ("search_bar", ".search-flight-banner"),
            ("ek_hizmetler", ".new-design-service"),
            ("bolbol_extra", ".bolbol-extra-module"),
            ("quick_explore", ".quick-explore-widget"),
            ("destinations", ".destination-widget"),
            ("footer_top", ".o-footer__top"),
            ("footer_bottom", ".o-footer__bottom"),
            ("footer_sponsors", ".o-footer__sponsor"),
        ]
        
        for name, sel in sections:
            loc = page.locator(sel)
            if await loc.count() > 0 and await loc.first.is_visible():
                out_path = f"src/ui/static/section_{name}.png"
                await loc.first.scroll_into_view_if_needed()
                await page.wait_for_timeout(400)
                await loc.first.screenshot(path=out_path)
                print(f"Captured {name} to {out_path}")
            else:
                print(f"Section {name} ({sel}) not found or invisible")
                
        # Full page screenshot
        await page.screenshot(path="src/ui/static/full_page_calibrated.png", full_page=True)
        print("Captured full page to src/ui/static/full_page_calibrated.png")
        
        await browser.close()

if __name__ == '__main__':
    asyncio.run(capture_sections())
