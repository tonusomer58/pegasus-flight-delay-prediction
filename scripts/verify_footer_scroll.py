import asyncio
import sys
import io
from playwright.async_api import async_playwright

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

async def check():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={'width': 1920, 'height': 1080})
        await page.goto('http://127.0.0.1:8000/', wait_until='domcontentloaded')
        
        # Scroll to footer
        footer = page.locator('footer')
        await footer.scroll_into_view_if_needed()
        await page.wait_for_timeout(1000)
        
        # Check logos in footer
        res = await page.evaluate('''() => {
            const imgs = Array.from(document.querySelectorAll('footer img'));
            return imgs.map(img => ({
                src: img.src,
                alt: img.alt,
                naturalWidth: img.naturalWidth,
                complete: img.complete
            }));
        }''')
        for r in res:
            loaded = r['naturalWidth'] > 0
            filename = r['src'].split('/')[-1]
            print(f"FOOTER: '{r['alt']}' ({filename}) -> loaded={loaded} (natWidth={r['naturalWidth']})")
        await browser.close()

if __name__ == '__main__':
    asyncio.run(check())
