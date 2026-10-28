import asyncio
import sys
import io
from playwright.async_api import async_playwright

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

async def test_network():
    failed_requests = []
    successful_requests = []
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={'width': 1920, 'height': 1080})
        
        page.on("requestfailed", lambda req: failed_requests.append((req.url, req.failure)))
        page.on("response", lambda resp: failed_requests.append((resp.url, resp.status)) if resp.status >= 400 else successful_requests.append((resp.url, resp.status)))
        
        await page.goto("http://127.0.0.1:8000/", wait_until="networkidle")
        
        # Scroll down
        await page.evaluate('''async () => {
            for (let y = 0; y < document.body.scrollHeight; y += 400) {
                window.scrollTo(0, y);
                await new Promise(r => setTimeout(r, 40));
            }
            window.scrollTo(0, 0);
        }''')
        await page.wait_for_timeout(1500)
        
        print(f"Total successful requests: {len(successful_requests)}")
        print(f"Total failed/error requests: {len(failed_requests)}")
        for url, err in failed_requests:
            print(f"  FAILED: {url} -> {err}")
            
        await browser.close()

if __name__ == '__main__':
    asyncio.run(test_network())
