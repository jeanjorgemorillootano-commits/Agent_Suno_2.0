import os
import shutil
from file_manager import FileManager

def test_filtering():
    fm = FileManager()
    
    # Setup paths
    test_dir = os.path.join(os.getcwd(), "test_fm")
    os.makedirs(test_dir, exist_ok=True)
    download_dir = os.path.join(test_dir, "downloads")
    os.makedirs(download_dir, exist_ok=True)
    
    # Create fake files
    # Note: Creating a valid WAV that mutagen can read usually requires real headers.
    # We will just verify that the logic flow works.
    
    # 1. Test Duration Filtering (Mismatch)
    fake_wav = os.path.join(test_dir, "too_short.wav")
    with open(fake_wav, "wb") as f:
        f.write(b"RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00\x44\xac\x00\x00\x88\x58\x01\x00\x02\x00\x10\x00data\x00\x00\x00\x00") # Minimal WAV
    
    print("\n--- Testing Duration Filtering (Should Trash) ---")
    # Set range 120s - 180s. Our dummy has 0s.
    result, duration, bpm, kept = fm.organize_download(fake_wav, download_dir, "TestRhythm", 120, 180)
    
    print(f"Result: Kept={kept}, Duration={duration}")
    if not kept:
        print("Success: File was correctly rejected (too short).")
    else:
        print("Failure: File was accepted despite being too short.")

    # 2. Cleanup
    if os.path.exists(test_dir):
        shutil.rmtree(test_dir)

if __name__ == "__main__":
    test_filtering()
