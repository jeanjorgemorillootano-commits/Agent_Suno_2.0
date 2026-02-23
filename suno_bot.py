import asyncio
import os
import shutil
import random
import subprocess
import time
from playwright.async_api import async_playwright, TimeoutError
from pathlib import Path

class SunoBot:
    def __init__(self, headless=False):
        self.headless = headless
        self.browser = None
        self.context = None
        self.page = None
        self.playwright = None
        self.user_data_dir = os.path.join(os.getcwd(), "suno_bot_data")
        self.browser_proc = None
        self.stop_event = asyncio.Event()

    def find_system_browser(self):
        """Attempts to find system Chrome or Edge executable paths."""
        potential_paths = [
            # Chrome
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expanduser(r"~\AppData\Local\Google\Chrome\Application\chrome.exe"),
            # Edge
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ]
        for path in potential_paths:
            if os.path.exists(path):
                return path
        return None

    async def start(self):
        self.playwright = await async_playwright().start()
        
        exe_path = self.find_system_browser()
        
        # 1. Try connecting to an EXISTING Chrome instance on port 9222 first
        # (In case another process like main.py already launched Chrome)
        try:
            print("Checking for existing Chrome on port 9222...")
            self.browser = await self.playwright.chromium.connect_over_cdp("http://localhost:9222", timeout=5000)
            self.context = self.browser.contexts[0]
            self.page = self.context.pages[0]
            print("Connected to existing Chrome via CDP.")
            return
        except Exception:
            print("No existing Chrome found on port 9222.")
        
        # 2. Try launching System Browser via Remote Debugging (CDP)
        if exe_path:
            print(f"Launching system browser via debugger: {exe_path}")
            data_dir = os.path.join(os.getcwd(), "suno_bot_data_system")
            if not os.path.exists(data_dir): os.makedirs(data_dir)

            cmd = [
                exe_path,
                f"--user-data-dir={data_dir}",
                "--remote-debugging-port=9222",
                "--disable-blink-features=AutomationControlled",
                "--no-first-run",
                "--no-default-browser-check",
                "--start-maximized"
            ]
            
            try:
                self.browser_proc = subprocess.Popen(cmd)
                print("Waiting for browser to initialize...")
                await asyncio.sleep(4)
                
                print("Connecting to browser...")
                self.browser = await self.playwright.chromium.connect_over_cdp("http://localhost:9222")
                self.context = self.browser.contexts[0]
                self.page = self.context.pages[0]
                print("Connected successfully via CDP.")
                return
            except Exception as e:
                print(f"CDP Connection failed: {e}")
                if self.browser_proc:
                    self.browser_proc.kill()
                    self.browser_proc = None

        # 2. Fallback to Bundled Chromium
        print("Falling back to bundled Chromium (Legacy)...")
        args = ["--disable-blink-features=AutomationControlled", "--start-maximized"]
        self.context = await self.playwright.chromium.launch_persistent_context(
            user_data_dir=self.user_data_dir,
            headless=self.headless,
            args=args,
            ignore_default_args=["--enable-automation"],
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        self.page = await self.context.new_page()

    async def stop(self):
        if self.context:
            await self.context.close()
        if self.playwright:
            await self.playwright.stop()

    async def ensure_login(self, log_callback=None, email=None, password=None):
        """
        Checks if logged in. If not, pauses for user to login.
        If email/password provided, attempts auto-login.
        """
        if not self.page:
            await self.start()
            
        # Only navigate if we are not already on Suno or an auth page
        current_url = self.page.url
        if "suno.com" not in current_url and "google" not in current_url and "discord" not in current_url and "clerk" not in current_url:
             try:
                await self.page.goto("https://suno.com/create", wait_until="domcontentloaded", timeout=30000)
             except Exception as e:
                if log_callback: log_callback(f"Navigation info: {e}")

        # Wait a moment for redirects
        await self.page.wait_for_timeout(3000)
        
        # Robust Login Check Loop
        while True:
            # Check for definitive "Logged In" indicator.
            # We look for Sidebar items that appear when logged in: "Library", "Home", "Create"
            
            # Selector 1: Sidebar "Library" link
            is_logged_in = await self.page.locator('a[href="/library"]').is_visible()
            
            if not is_logged_in:
                 # Selector 2: "Create" link in sidebar (usually href="/create")
                 is_logged_in = await self.page.locator('a[href="/create"]').is_visible()
            
            if not is_logged_in:
                 # Selector 3: Profile icon/avatar (usually has an image or specific class)
                 is_logged_in = await self.page.locator('div[class*="Profile_avatar"]').is_visible()

            if not is_logged_in:
                 # Fallback: The prompt textarea itself
                 is_logged_in = await self.page.locator('textarea').first.is_visible()

            if is_logged_in:
                if log_callback: log_callback("Login verified. Proceeding...")
                break
            
            # Not logged in. Check if we can auto-login
            if email and password:
                # Check if we are on Google Login
                if "accounts.google.com" in self.page.url:
                    # Handle Google Email
                    email_input = self.page.locator('input[type="email"]')
                    if await email_input.is_visible() and await email_input.input_value() == "":
                         if log_callback: log_callback("Found Google Email field. Filling...")
                         await email_input.fill(email)
                         await self.page.keyboard.press("Enter")
                         await self.page.wait_for_timeout(2000)
                    
                    # Handle Google Password (might appear after email)
                    pass_input = self.page.locator('input[type="password"]')
                    if await pass_input.is_visible() and await pass_input.input_value() == "":
                         if log_callback: log_callback("Found Google Password field. Filling...")
                         await pass_input.fill(password)
                         await self.page.keyboard.press("Enter")
                         # Wait for 2FA or redirect
                         await self.page.wait_for_timeout(5000)

                # Check if we are on Suno Landing Page (Not logged in)
                elif "suno.com" in self.page.url:
                    # Check for "Sign In" to open modal
                    # Sometimes it's "Log In"
                    login_btn = self.page.locator('a[href="/login"], button:has-text("Sign In"), button:has-text("Log In")').first
                    if await login_btn.is_visible():
                        if log_callback: log_callback("Clicking Sign In/Log In button...")
                        await login_btn.click()
                        await self.page.wait_for_timeout(2000)
                    
                    # If Modal is open, we might see "Continue with Google" etc.
                    # We can't easily click "Google" because it opens a popup sometimes, or redirects.
                    # If the user provided a Google email, we could try clicking "Google".
                    if "@gmail.com" in email:
                        google_btn = self.page.locator('button:has-text("Google")')
                        if await google_btn.is_visible():
                             if log_callback: log_callback("Detected Gmail. Clicking 'Continue with Google'...")
                             await google_btn.click()
                             await self.page.wait_for_timeout(3000)
                    
                    # If Discord
                    elif "discord" in self.page.url:
                         # ... handle discord ...
                         pass

            # If not logged in, we must be in a login flow or need to start one.
            if log_callback: log_callback("Waiting for login... (Please sign in manually)")
            
            await asyncio.sleep(3)

    async def generate_music_loop(self, settings, log_callback, on_download_complete=None):
        """
        Main generation loop.
        settings: dict containing all user configs
        """
        email = settings.get('email')
        password = settings.get('password')
        await self.ensure_login(log_callback, email, password)
        
        rhythm_groups = [r.strip() for r in settings['rhythms'] if r.strip()] 
        
        limit = int(settings['limit'])
        enhance = settings['enhance']
        
        for rhythm_group in rhythm_groups:
            songs_processed = 0
            generation_clicks = 0
            
            while songs_processed < limit:
                if self.stop_event.is_set():
                    log_callback("Process stopped by user.")
                    return

                try:
                    # 1. Parameter Generation
                    bpm = random.randint(int(settings['bpm_min']), int(settings['bpm_max']))
                    
                    # 2. Prompt Construction
                    prompt = f"{rhythm_group}, {bpm} bpm"
                    
                    generation_clicks += 1
                    log_callback(f"Generating ({songs_processed}/{limit}) for '{rhythm_group}': {prompt}")
                    
                    # 3. Playwright Automation
                    try:
                        await self.page.goto("https://suno.com/create", wait_until="domcontentloaded", timeout=60000)
                    except Exception as nav_e:
                        log_callback(f"Navigation warning: {nav_e}. Proceeding.")
                    
                    textarea = self.page.locator('textarea[placeholder="Enter your song description..."]')
                    if not await textarea.is_visible():
                        # Fallback: Only look for VISIBLE textareas. 
                        textarea = self.page.locator('textarea:visible').first
                        
                    await textarea.fill("")
                    await textarea.fill(prompt)
                    
                    if enhance:
                        enhance_btn = self.page.locator('button:has-text("Enhance Prompt")')
                        if await enhance_btn.is_visible():
                            log_callback("Enhancing prompt...")
                            await enhance_btn.click()
                            await self.page.wait_for_timeout(2000)
                        else:
                            log_callback("Enhance button not found, skipping.")
                            
                    # Click Create with retry
                    create_clicked = False
                    for _ in range(3):
                        create_btn = self.page.locator('button:has-text("Create")')
                        if await create_btn.last.is_visible():
                            try:
                                await create_btn.last.click(timeout=5000, force=True)
                            except Exception as e:
                                log_callback(f"Forced click failed ({e}), attempting JS click...")
                                await create_btn.last.evaluate("node => node.click()")
                            log_callback("Clicked Create...")
                            await self.page.wait_for_timeout(2000)
                            
                            # Check if generation started
                            if await self.page.locator('text=Generating').is_visible() or await self.page.locator('div[class*="loading"]').is_visible():
                                create_clicked = True
                                break
                        await self.page.wait_for_timeout(1000)

                    if not create_clicked:
                        log_callback("Warning: Could not verify if generation started.")
                    
                    log_callback("Waiting for generation to finish (Max 120s)...")
                    
                    try:
                        # Wait for "Generating" to disappear (Timeout: 120 seconds)
                        await self.page.wait_for_selector('text=Generating', state='detached', timeout=120000)
                        log_callback("Generation marked as complete.")
                    except TimeoutError:
                        log_callback("Generation took longer than 120s. Stopping waiting for generation, moving to results...")
                        # If we time out, we don't return/break the whole loop, we just proceed
                        # to try and download whatever is available (maybe one song finished, or we download the last generated pair).

                    log_callback("Attempting to download and process the 2 new tracks...")
                    
                    await self.page.wait_for_timeout(5000) # Give extra time for list to refresh
                    
                    # Suno generates 2 songs per click. We process both.
                    for j in range(2):
                        if self.stop_event.is_set():
                            break
                            
                        # If we've already reached the limit, any remaining songs from this generation click
                        # are "extra" and should be immediately trashed.
                        if songs_processed >= limit:
                             log_callback(f"Extra song generated (Target limit {limit} reached). Trashing...")
                             # We just delete the topmost item, as it's the extra one.
                             await self.delete_first_item(log_callback)
                             continue

                        # Otherwise, download and process the topmost song
                        kept_successfully = await self.download_and_process_first_item(
                            settings['download_path'], 
                            rhythm_group, 
                            songs_processed, 
                            log_callback, 
                            on_download_complete
                        )
                        
                        if kept_successfully:
                            # Song met our BPM/Duration criteria and was saved.
                            pass
                        else:
                            # Song was rejected by filemanager or download failed.
                            # It has been trashed in UI.
                            pass
                            
                        songs_processed += 1
                        await self.page.wait_for_timeout(2000) # wait before interacting with next item

                except Exception as e:
                    log_callback(f"Error in generation loop: {e}")

    async def download_and_process_first_item(self, download_path, rhythm_group, index, log_callback, on_download_complete):
        """Downloads the topmost item using resilient keyboard/xpath navigation. Returns True if kept, False if rejected."""
        try:
            # Reload to ensure the DOM is fully settled after generation
            try:
                await self.page.reload(wait_until="domcontentloaded", timeout=30000)
            except Exception:
                pass  # If reload times out, continue anyway
            await self.page.wait_for_timeout(5000)  # Let Suno re-render song list
            
            # Try to find and right-click the first song item via multiple selectors
            # We use a TreeWalker to find any clickable song element
            first_row = None
            for selector in [
                'a[href*="/song/"]',      # song link
                'div[role="row"]',         # row role
                'div[role="listitem"]',    # list item role
                'div[role="gridcell"]',    # grid cell role
                'tr',                      # table row
                'li',                      # list item
            ]:
                loc = self.page.locator(selector).first
                try:
                    if await loc.is_visible(timeout=2000):
                        first_row = loc
                        log_callback(f"Found song row via selector: {selector}")
                        break
                except Exception:
                    continue
            
            if not first_row:
                log_callback("No song rows found.")
                return False
                
            # Hover to reveal action buttons, then click near the right edge
            await first_row.hover()
            await self.page.wait_for_timeout(500)
            
            box = await first_row.bounding_box()
            if box:
                x_click = box['x'] + box['width'] - 40
                y_click = box['y'] + (box['height'] / 2)
                await self.page.mouse.click(x_click, y_click)
                await self.page.wait_for_timeout(1500)
            else:
                log_callback("Could not get bounding box of the song row to click More Actions.")
                return False

            # Inside the menu, click "Download" using JS to bypass virtual DOM issues
            download_clicked = await self.page.evaluate('''() => {
                const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null, false);
                let n;
                while(n = walker.nextNode()) {
                    if(n.textContent.trim() === 'Download') {
                        if (n.parentElement) {
                            n.parentElement.click();
                            return true;
                        }
                    }
                }
                return false;
            }''')
            
            if not download_clicked:
                 log_callback("Failed to find 'Download' in the context menu via JS.")
                 return False
                 
            await self.page.wait_for_timeout(500)

            # Click Audio/WAV
            audio_clicked = await self.page.evaluate('''() => {
                const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null, false);
                let n;
                while(n = walker.nextNode()) {
                    const text = n.textContent.trim();
                    if(text === 'Audio' || text === 'WAV') {
                        if (n.parentElement && n.parentElement.tagName !== 'SCRIPT' && n.parentElement.tagName !== 'STYLE') {
                            n.parentElement.click();
                            return true;
                        }
                    }
                }
                return false;
            }''')
                
            if not audio_clicked:
                 log_callback("Failed to find 'Audio' or 'WAV' in the download menu via JS.")
                 return False

            # Wait for download after JS click
            async with self.page.expect_download(timeout=30000) as download_info:
                # The download was triggered by the audio_clicked evaluation above
                pass
                
            download = await download_info.value
            path = await download.path()
            
            temp_filename = f"temp_{rhythm_group}_{index}.wav".replace("/", "_").replace("\\", "_")
            temp_path = os.path.join(download_path, temp_filename)
            await download.save_as(temp_path)
            
            log_callback(f"Downloaded: {temp_path}")
            
            if on_download_complete:
                kept = on_download_complete(temp_path, rhythm_group)
                if kept is False:
                     log_callback(f"Song rejected criteria. Trashing on Suno...")
                     await self.delete_first_item(log_callback)
                     return False
                return True
                
        except Exception as e:
             log_callback(f"Download Error: {e}")
             return False
        
        return False

    async def delete_first_item(self, log_callback):
        """Deletes the topmost item in the song list using robust focus and geometric clicking."""
        try:
            # Reload page to get fresh DOM
            try:
                await self.page.reload(wait_until="domcontentloaded", timeout=30000)
            except Exception:
                pass
            await self.page.wait_for_timeout(5000)
            
            # Find the first song row using broadened selectors
            first_row = None
            for selector in [
                'a[href*="/song/"]',
                'div[role="row"]',
                'div[role="listitem"]',
                'div[role="gridcell"]',
                'tr',
                'li',
            ]:
                loc = self.page.locator(selector).first
                try:
                    if await loc.is_visible(timeout=2000):
                        first_row = loc
                        break
                except Exception:
                    continue
            
            if not first_row:
                log_callback("No song rows found to delete.")
                return
            
            # Hover to reveal action buttons, then click near the right edge
            await first_row.hover()
            await self.page.wait_for_timeout(500)
            
            box = await first_row.bounding_box()
            if box:
                x_click = box['x'] + box['width'] - 40
                y_click = box['y'] + (box['height'] / 2)
                await self.page.mouse.click(x_click, y_click)
                await self.page.wait_for_timeout(1500)
            else:
                log_callback("Could not get bounding box of the song row.")
                return
            
            # 2. Find Trash option in the now-open menu using JS tree walker
            trash_clicked = await self.page.evaluate('''() => {
                const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null, false);
                let n;
                while(n = walker.nextNode()) {
                    const t = n.textContent.trim();
                    if(t === 'Move to trash' || t === 'Trash' || t === 'Delete') {
                        if (n.parentElement && n.parentElement.tagName !== 'SCRIPT') {
                            n.parentElement.click();
                            return true;
                        }
                    }
                }
                return false;
            }''')

            if trash_clicked:
                log_callback("Clicked 'Move to trash' in menu...")
                await self.page.wait_for_timeout(1500) # Wait for modal animation
                
                # 3. Confirm Deletion robustly
                confirmed = False
                
                # Try clicking first
                confirms = [
                    'button[data-testid="confirm-trash"]',
                    'button:has-text("Move to Trash")',
                    'button:has-text("Delete")',
                    'button:has-text("Confirm")',
                    'div[role="dialog"] button:nth-of-type(2)'
                ]
                for selector in confirms:
                    try:
                        btn = self.page.locator(selector).last
                        if await btn.is_visible(timeout=500):
                            await btn.click(timeout=2000)
                            confirmed = True
                            log_callback(f"Confirmed deletion (Clicked '{selector}').")
                            break
                    except:
                        pass
                
                # Fallback to keyboard Enter if buttons failed
                if not confirmed:
                   log_callback("Button click failed, attempting Keyboard Enter to confirm...")
                   await self.page.keyboard.press("Enter")
                   await self.page.wait_for_timeout(500)
                   confirmed = True
                
                await self.page.wait_for_timeout(2000) 
            else:
                log_callback("Could not find 'Move to trash' option in the menu (geometric click might have missed).")

        except Exception as e:
            log_callback(f"Deletion Error: {e}")
