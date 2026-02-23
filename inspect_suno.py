import asyncio
from playwright.async_api import async_playwright

async def inspect():
    print("Starting bot for inspection...")
    async with async_playwright() as p:
        browser = await p.chromium.launch_persistent_context(
            user_data_dir="suno_bot_data",
            headless=False,
            args=["--disable-blink-features=AutomationControlled"]
        )
        page = browser.pages[0] if browser.pages else await browser.new_page()
        
        print("Navigating to create page...")
        try:
            await page.goto("https://suno.com/create", timeout=90000)
        except Exception as e:
            print(f"Navigation error: {e}")
        
        print("Please log in or wait for the page to load...")
        await page.wait_for_timeout(20000) # Wait 20s to allow for manual login or loading
        
        # Let's bypass hover and just grab the raw HTML of the list of songs
        print("Dumping HTML of the entire song list area...")
        # Usually songs are in a listbox or role=grid
        try:
            list_html = await page.evaluate('''() => {
                let list = document.querySelector('div[role="listbox"], div[role="grid"], div[role="table"], ul, .react-window');
                return list ? list.outerHTML : "No list container found";
            }''')
            
            # Print the first 3000 chars to avoid a massive dump
            print("--- LIST HTML ---")
            print(list_html[:3000])
            print("-----------------")
            
            # Also evaluate any button that has an aria-haspopup or aria-expanded (typical for dropdowns)
            dropdowns = await page.evaluate('''() => {
                return Array.from(document.querySelectorAll('button[aria-haspopup], button[aria-expanded]')).map(b => b.outerHTML);
            }''')
            print(f"Found {len(dropdowns)} potential dropdown buttons:")
            for i, d in enumerate(dropdowns):
                print(f"[{i}]: {d[:200]}")
                
        except Exception as e:
            print(f"Error evaluating: {e}")
                
        await browser.close()

if __name__ == "__main__":
    asyncio.run(inspect())
