import asyncio
from playwright.async_api import async_playwright

test_css = """
/* ALWAYS FIXED HEADER ACROSS ALL SCREEN SIZES */
header.o-header, .js-o-header {
    position: fixed !important;
    top: 0 !important;
    left: 0 !important;
    right: 0 !important;
    width: 100% !important;
    max-width: 100vw !important;
    height: 60px !important;
    min-height: 60px !important;
    background: #ffffff !important;
    box-shadow: rgba(0, 0, 0, 0.08) 0px 2px 10px 0px !important;
    border-bottom: 2px solid #f7a500 !important;
    z-index: 999999 !important;
    display: block !important;
    margin: 0 !important;
    padding: 0 !important;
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

async def test_fixed_header():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1920, "height": 1080})
        await page.goto("http://127.0.0.1:8000/", wait_until="domcontentloaded")
        await page.wait_for_timeout(1500)
        
        await page.add_style_tag(content=test_css)
        await page.wait_for_timeout(500)
        
        # Test 1: At scroll 0
        h_info_0 = await page.evaluate('''() => {
            const h = document.querySelector('header.o-header');
            const rect = h.getBoundingClientRect();
            return { top: rect.top, bottom: rect.bottom, height: rect.height, pos: getComputedStyle(h).position };
        }''')
        print("Header at scroll 0:", h_info_0)
        await page.screenshot(path="src/ui/static/test_header_scroll_0.png")
        
        # Test 2: Scroll down 800px (to OCC section)
        await page.evaluate("window.scrollTo(0, 800)")
        await page.wait_for_timeout(500)
        h_info_800 = await page.evaluate('''() => {
            const h = document.querySelector('header.o-header');
            const rect = h.getBoundingClientRect();
            return { top: rect.top, bottom: rect.bottom, height: rect.height, pos: getComputedStyle(h).position, scrollY: window.scrollY };
        }''')
        print("Header at scroll 800:", h_info_800)
        await page.screenshot(path="src/ui/static/test_header_scroll_800.png")
        
        # Test 3: Scroll down 2500px (to Ek Hizmetler)
        await page.evaluate("window.scrollTo(0, 2500)")
        await page.wait_for_timeout(500)
        h_info_2500 = await page.evaluate('''() => {
            const h = document.querySelector('header.o-header');
            const rect = h.getBoundingClientRect();
            return { top: rect.top, bottom: rect.bottom, height: rect.height, pos: getComputedStyle(h).position, scrollY: window.scrollY };
        }''')
        print("Header at scroll 2500:", h_info_2500)
        await page.screenshot(path="src/ui/static/test_header_scroll_2500.png")
        
        await browser.close()

if __name__ == '__main__':
    asyncio.run(test_fixed_header())
