import asyncio
import pprint
from playwright.async_api import async_playwright

async def test_without_base():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={'width': 1920, 'height': 1080})
        
        async def handle_route(route):
            response = await page.request.fetch(route.request)
            body = await response.text()
            body = body.replace('<base href="https://www.flypgs.com/"/>', '')
            await route.fulfill(
                response=response,
                body=body,
                headers=response.headers
            )
            
        await page.route('http://127.0.0.1:8000/', handle_route)
        await page.goto('http://127.0.0.1:8000/', wait_until='domcontentloaded')
        await page.wait_for_timeout(2000)
        
        info = await page.evaluate('''() => {
            const list = document.querySelector('.item-service-list');
            const swipers = list ? Array.from(list.querySelectorAll('.item-service-swiper')) : [];
            const slides = list ? Array.from(list.querySelectorAll('.item-service-slide')) : [];
            const icons = list ? Array.from(list.querySelectorAll('img')) : [];
            return {
                swipersCount: swipers.length,
                slidesCount: slides.length,
                first7Visible: slides.slice(0, 7).map((s, i) => ({
                    i: i,
                    classes: s.className,
                    text: s.querySelector('h3') ? s.querySelector('h3').innerText.trim() : 'NO H3',
                    visibility: window.getComputedStyle(s).visibility,
                    display: window.getComputedStyle(s).display,
                    left: Math.round(s.getBoundingClientRect().left),
                    width: Math.round(s.getBoundingClientRect().width)
                })),
                iconsStatus: icons.map(img => ({
                    src: img.src,
                    loaded: img.complete && img.naturalWidth > 0,
                    w: img.naturalWidth,
                    h: img.naturalHeight
                }))
            };
        }''')
        
        print('WITHOUT BASE TAG:')
        print('SWIPERS COUNT:', info['swipersCount'])
        print('SLIDES COUNT:', info['slidesCount'])
        print('FIRST 7 SLIDES:')
        pprint.pprint(info['first7Visible'])
        print('ICONS STATUS (First 7):')
        pprint.pprint(info['iconsStatus'][:7])
        
        title = page.locator('.js-add-services-title')
        await title.scroll_into_view_if_needed()
        await page.wait_for_timeout(500)
        await page.screenshot(path='C:/Users/tonus/.gemini/antigravity-ide/brain/58bb40bb-d993-4a77-b27e-18974e700473/ek_hizmetler_nobase.png')
        print('Saved ek_hizmetler_nobase.png')
        await browser.close()

if __name__ == '__main__':
    asyncio.run(test_without_base())
