import asyncio
import sys
import io
from pathlib import Path
from playwright.async_api import async_playwright

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

async def inspect_all_logos():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={'width': 1920, 'height': 1080})
        
        await page.goto("http://127.0.0.1:8000/", wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)
        
        # Scroll through entire page to trigger lazy loaded images
        await page.evaluate('''async () => {
            const distance = 400;
            const delay = 50;
            while (document.scrollingElement.scrollTop + window.innerHeight < document.scrollingElement.scrollHeight) {
                document.scrollingElement.scrollBy(0, distance);
                await new Promise(resolve => setTimeout(resolve, delay));
            }
            await new Promise(resolve => setTimeout(resolve, 500));
            document.scrollingElement.scrollTo(0, 0);
        }''')
        await page.wait_for_timeout(1500)
        
        # Inspect all images: naturalWidth, naturalHeight, src, alt, visibility
        report = await page.evaluate('''() => {
            const imgs = Array.from(document.querySelectorAll('img'));
            const data = imgs.map((img, i) => {
                const rect = img.getBoundingClientRect();
                const style = window.getComputedStyle(img);
                return {
                    idx: i + 1,
                    src: img.src,
                    alt: img.alt || '',
                    complete: img.complete,
                    naturalWidth: img.naturalWidth,
                    naturalHeight: img.naturalHeight,
                    displayWidth: Math.round(rect.width),
                    displayHeight: Math.round(rect.height),
                    top: Math.round(rect.top + window.scrollY),
                    visible: style.display !== 'none' && style.visibility !== 'hidden' && style.opacity !== '0',
                    isSvg: img.src.endsWith('.svg'),
                    parent: img.parentElement ? (img.parentElement.className || img.parentElement.tagName) : ''
                };
            });
            return data;
        }''')
        
        print(f"Total img elements found: {len(report)}")
        
        broken = [img for img in report if img['visible'] and img['displayWidth'] > 0 and (not img['complete'] or img['naturalWidth'] == 0)]
        print(f"Broken / Invisible displayed images: {len(broken)}")
        
        for b in broken:
            print(f"BROKEN [{b['idx']}]: ALT='{b['alt']}' | TOP={b['top']}px | SIZE={b['displayWidth']}x{b['displayHeight']}")
            print(f"   SRC: {b['src']}")
            print(f"   PARENT: {b['parent']}")
            print("-" * 60)
            
        # Also check footer logos specifically
        footer = page.locator("footer")
        if await footer.count() > 0:
            await footer.scroll_into_view_if_needed()
            await page.wait_for_timeout(1000)
            await footer.screenshot(path="src/ui/static/test_footer_logos.png")
            print("Saved footer screenshot to: src/ui/static/test_footer_logos.png")
            
        # Check header logo specifically
        header = page.locator("header")
        if await header.count() > 0:
            await header.screenshot(path="src/ui/static/test_header_logo.png")
            print("Saved header screenshot to: src/ui/static/test_header_logo.png")
            
        await browser.close()

if __name__ == '__main__':
    asyncio.run(inspect_all_logos())
