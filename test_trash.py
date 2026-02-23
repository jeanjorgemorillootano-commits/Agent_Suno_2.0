import asyncio
import os
from suno_bot import SunoBot

async def run_test():
    bot = SunoBot(headless=False)
    await bot.start()
    
    settings = {
        'rhythms': ['Test Acoustic'],
        'duration_min': 10,
        'duration_max': 60, # Small limit to force trashing
        'bpm_min': 90,
        'bpm_max': 140,
        'limit': 1,
        'enhance': False,
        'download_path': os.path.join(os.getcwd(), "test_downloads"),
    }
    
    # We will just print everything
    def logger(msg):
        print(f"[BOT] {msg}")
        
    def on_download(path, rhythm):
         print(f"[FILE_MANAGER] Re-evaluating {path} (simulated 90s length)")
         # Return false immediately to simulate it failing duration
         return False

    print("--- Starting Auto Test ---")
    await bot.generate_music_loop(settings, logger, on_download)
    print("--- Auto Test Finished ---")
    
    await bot.stop()

if __name__ == "__main__":
    os.makedirs("test_downloads", exist_ok=True)
    asyncio.run(run_test())
