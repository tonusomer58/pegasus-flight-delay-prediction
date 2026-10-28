import asyncio
from playwright.async_api import async_playwright

async def inspect():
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
        page.on('response', lambda resp: print(f'RESP {resp.status} {resp.request.method} {resp.url}') if resp.status == 405 else None)
        
        await page.goto('http://127.0.0.1:8000/', wait_until='domcontentloaded')
        await page.wait_for_timeout(2000)
        
        target_el = await page.evaluate('''() => {
            const el = Array.from(document.querySelectorAll('*')).find(e => e.children.length === 0 && e.innerText && e.innerText.includes('Method Not Allowed'));
            return el ? { tag: el.tagName, id: el.id, className: el.className, outer: el.outerHTML.slice(0, 300) } : null;
        }''')
        print('Target element with Method Not Allowed:', target_el)
        await browser.close()

if __name__ == '__main__':
    asyncio.run(inspect())
