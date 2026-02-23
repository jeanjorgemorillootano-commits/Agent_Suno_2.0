import os
import shutil
import time
import mutagen
from mutagen.wave import WAVE
from mutagen.mp3 import MP3
from pathlib import Path
try:
    import send2trash
    HAS_SEND2TRASH = True
except ImportError:
    HAS_SEND2TRASH = False

class FileManager:
    def __init__(self):
        pass

    def get_audio_duration(self, file_path):
        """
        Returns the duration of a WAV or MP3 file in seconds.
        """
        try:
            # Try generic mutagen File first
            audio = mutagen.File(file_path)
            if audio is not None and hasattr(audio, 'info') and audio.info is not None:
                return audio.info.length
            
            # Fallback to specific types
            ext = os.path.splitext(file_path)[1].lower()
            if ext == '.wav':
                audio = WAVE(file_path)
            elif ext == '.mp3':
                audio = MP3(file_path)
            else:
                return 0
                
            return audio.info.length
        except Exception as e:
            print(f"Error reading audio file duration for {file_path}: {e}")
            return 0

    def check_bpm(self, file_path):
        """
        Returns estimated BPM using librosa.
        Returns 0 if analysis fails or librosa is not installed.
        """
        try:
            import librosa
            # Load audio (first 60s is enough for tempo). 
            # Use lower sr for speed if needed, but default is safer.
            y, sr = librosa.load(file_path, duration=60)
            tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
            return float(tempo)
        except ImportError:
            print("Librosa not installed. Skipping BPM check.")
            return 0
        except Exception as e:
            print(f"BPM Analysis Error: {e}")
            return 0

    def organize_download(self, file_path, download_path, rhythm_group, min_duration, max_duration, min_bpm=0, max_bpm=0):
        """
        Moves the downloaded file to the appropriate folder based on duration and BPM.
        """
        try:
            # Create workspace folder
            # Normalize rhythm name
            safe_name = "".join([c for c in rhythm_group if c.isalpha() or c.isdigit() or c in " ,-_"]).strip()
            workspace_path = os.path.join(download_path, safe_name)
            os.makedirs(workspace_path, exist_ok=True)
            
            # Create subfolder (only In-Time needed now as we delete the rest)
            in_time_path = os.path.join(workspace_path, "In-time")
            os.makedirs(in_time_path, exist_ok=True)
            
            # Check duration
            duration = self.get_audio_duration(file_path)
            duration_ok = min_duration <= duration <= max_duration
            
            print(f"DEBUG: File={os.path.basename(file_path)}, Duration={duration:.2f}s, Target={min_duration}-{max_duration}s")
            
            # Check BPM (if configured)
            bpm_ok = True
            bpm = 0
            if min_bpm > 0 and max_bpm > 0:
                print(f"Analyzing BPM for {os.path.basename(file_path)}...")
                bpm = self.check_bpm(file_path)
                if bpm > 0:
                    bpm_ok = min_bpm <= bpm <= max_bpm
                    print(f"DEBUG: BPM={bpm:.1f}, Target={min_bpm}-{max_bpm} -> {'OK' if bpm_ok else 'FAIL'}")
                else:
                    print(f"DEBUG: BPM Analysis failed. Skipping BPM check for this file.")
                    bpm_ok = True # Default to True if analysis fails? Or False?
            
            if duration_ok and bpm_ok:
                # Move file to In-Time
                filename = os.path.basename(file_path)
                destination = os.path.join(in_time_path, filename)
                
                # Handle duplicates
                if os.path.exists(destination):
                    base, ext = os.path.splitext(filename)
                    destination = os.path.join(in_time_path, f"{base}_{int(time.time())}{ext}")
                    
                shutil.move(file_path, destination)
                print(f"KEPT: {filename} moved to In-time")
                return destination, duration, bpm, True
            else:
                # Delete/Trash file
                reason = []
                if not duration_ok: reason.append(f"Duration {duration:.1f}s")
                if not bpm_ok: reason.append(f"BPM {bpm:.1f}")
                
                try:
                    if HAS_SEND2TRASH:
                        send2trash.send2trash(os.path.abspath(file_path))
                        print(f"TRASHED: {file_path} ({', '.join(reason)})")
                    else:
                        os.remove(file_path)
                        print(f"DELETED: {file_path} ({', '.join(reason)}) - send2trash not available")
                except Exception as e:
                    print(f"Error removing file: {e}")
                return None, duration, bpm, False
            
        except Exception as e:
            print(f"Error organizing file: {e}")
            return None, 0, 0, False
