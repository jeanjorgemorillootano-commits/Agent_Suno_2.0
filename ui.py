import customtkinter as ctk
import threading
import asyncio
import os
from tkinter import filedialog
from suno_bot import SunoBot
from file_manager import FileManager

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class SunoApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Suno Auto-Composer")
        self.geometry("800x600")

        self.bot = SunoBot(headless=False)
        self.file_manager = FileManager()
        self.running = False
        self.thread = None

        self.create_widgets()

    def create_widgets(self):
        # Configure grid
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)

        # Tabview
        self.tabview = ctk.CTkTabview(self)
        self.tabview.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        self.settings_tab = self.tabview.add("Settings")
        self.monitor_tab = self.tabview.add("Monitor")

        self.create_settings_tab()
        self.create_monitor_tab()

        # Bottom Frame for global actions
        self.bottom_frame = ctk.CTkFrame(self)
        self.bottom_frame.grid(row=1, column=0, padx=20, pady=10, sticky="ew")

        self.start_button = ctk.CTkButton(self.bottom_frame, text="Start Generation", command=self.toggle_generation)
        self.start_button.pack(side="right", padx=10, pady=10)

        self.status_label = ctk.CTkLabel(self.bottom_frame, text="Ready")
        self.status_label.pack(side="left", padx=10, pady=10)

    def create_settings_tab(self):
        # Rhythms
        self.rhythm_label = ctk.CTkLabel(self.settings_tab, text="Rhythms (semicolon separated):")
        self.rhythm_label.grid(row=0, column=0, padx=10, pady=5, sticky="w")
        self.rhythm_entry = ctk.CTkEntry(self.settings_tab, width=400, placeholder_text="Cyberpunk, Synthwave; Lo-fi, Chill")
        self.rhythm_entry.grid(row=0, column=1, padx=10, pady=5, sticky="w")

        # Duration Range
        self.duration_label = ctk.CTkLabel(self.settings_tab, text="Target Duration (s):")
        self.duration_label.grid(row=1, column=0, padx=10, pady=5, sticky="w")
        
        self.duration_frame = ctk.CTkFrame(self.settings_tab, fg_color="transparent")
        self.duration_frame.grid(row=1, column=1, padx=10, pady=5, sticky="w")
        
        self.duration_min = ctk.CTkEntry(self.duration_frame, width=60, placeholder_text="Min")
        self.duration_min.pack(side="left", padx=5)
        self.duration_min.insert(0, "120")
        
        ctk.CTkLabel(self.duration_frame, text="-").pack(side="left")
        
        self.duration_max = ctk.CTkEntry(self.duration_frame, width=60, placeholder_text="Max")
        self.duration_max.pack(side="left", padx=5)
        self.duration_max.insert(0, "180")

        # BPM Range
        self.bpm_label = ctk.CTkLabel(self.settings_tab, text="BPM Range:")
        self.bpm_label.grid(row=2, column=0, padx=10, pady=5, sticky="w")

        self.bpm_frame = ctk.CTkFrame(self.settings_tab, fg_color="transparent")
        self.bpm_frame.grid(row=2, column=1, padx=10, pady=5, sticky="w")

        self.bpm_min = ctk.CTkEntry(self.bpm_frame, width=60, placeholder_text="Min")
        self.bpm_min.pack(side="left", padx=5)
        self.bpm_min.insert(0, "90")

        ctk.CTkLabel(self.bpm_frame, text="-").pack(side="left")

        self.bpm_max = ctk.CTkEntry(self.bpm_frame, width=60, placeholder_text="Max")
        self.bpm_max.pack(side="left", padx=5)
        self.bpm_max.insert(0, "140")

        # Limit
        self.limit_label = ctk.CTkLabel(self.settings_tab, text="Generations per Rhythm:")
        self.limit_label.grid(row=3, column=0, padx=10, pady=5, sticky="w")
        self.limit_entry = ctk.CTkEntry(self.settings_tab, width=60)
        self.limit_entry.grid(row=3, column=1, padx=10, pady=5, sticky="w")
        self.limit_entry.insert(0, "5")

        # Enhance Prompt
        self.enhance_var = ctk.BooleanVar(value=True)
        self.enhance_check = ctk.CTkCheckBox(self.settings_tab, text="Enhance Prompt", variable=self.enhance_var)
        self.enhance_check.grid(row=4, column=1, padx=10, pady=5, sticky="w")

        # Download Path
        self.path_label = ctk.CTkLabel(self.settings_tab, text="Download Path:")
        self.path_label.grid(row=5, column=0, padx=10, pady=5, sticky="w")
        
        self.path_frame = ctk.CTkFrame(self.settings_tab, fg_color="transparent")
        self.path_frame.grid(row=5, column=1, padx=10, pady=5, sticky="w")
        
        self.path_display = ctk.CTkEntry(self.path_frame, width=300)
        self.path_display.pack(side="left", padx=5)
        self.path_display.insert(0, os.getcwd()) 
        
        self.path_btn = ctk.CTkButton(self.path_frame, text=" Browse ", width=60, command=self.browse_path)
        self.path_btn.pack(side="left", padx=5)

        # Credentials (Optional)
        ctk.CTkLabel(self.settings_tab, text="Auto-Login (Optional)", font=("Arial", 12, "bold")).grid(row=6, column=0, padx=10, pady=10, sticky="w")

        self.email_label = ctk.CTkLabel(self.settings_tab, text="Email / Username:")
        self.email_label.grid(row=7, column=0, padx=10, pady=5, sticky="w")
        self.email_entry = ctk.CTkEntry(self.settings_tab, width=300, placeholder_text="Enter email for auto-login")
        self.email_entry.grid(row=7, column=1, padx=10, pady=5, sticky="w")

        self.password_label = ctk.CTkLabel(self.settings_tab, text="Password:")
        self.password_label.grid(row=8, column=0, padx=10, pady=5, sticky="w")
        self.password_entry = ctk.CTkEntry(self.settings_tab, width=300, show="*", placeholder_text="Enter password")
        self.password_entry.grid(row=8, column=1, padx=10, pady=5, sticky="w")

    def create_monitor_tab(self):
        self.log_box = ctk.CTkTextbox(self.monitor_tab, width=700, height=400)
        self.log_box.pack(padx=10, pady=10, fill="both", expand=True)
        self.log_box.configure(state="disabled")

    def browse_path(self):
        path = filedialog.askdirectory()
        if path:
            self.path_display.delete(0, "end")
            self.path_display.insert(0, path)

    def log(self, message):
        # Update log securely from thread
        self.after(0, self._log_internal, message)

    def _log_internal(self, message):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", message + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")
        self.status_label.configure(text=message[:50] + "...")

    def toggle_generation(self):
        if self.running:
            self.stop_generation()
        else:
            self.start_generation()

    def start_generation(self):
        self.running = True
        self.start_button.configure(text="Stop Generation", fg_color="red")
        self.log("Starting generation process...")
        
        # Collect settings
        settings = {
            'rhythms': [r.strip() for r in self.rhythm_entry.get().split(';') if r.strip()],
            'duration_min': self.duration_min.get(),
            'duration_max': self.duration_max.get(),
            'bpm_min': self.bpm_min.get(),
            'bpm_max': self.bpm_max.get(),
            'limit': self.limit_entry.get(),
            'enhance': self.enhance_var.get(),
            'download_path': self.path_display.get(),
            'email': self.email_entry.get().strip(),
            'password': self.password_entry.get().strip()
        }

        # Validate inputs roughly
        if not settings['rhythms']:
            self.log("Error: No rhythms defined.")
            self.stop_generation()
            return

        # Start thread
        self.bot.stop_event.clear()
        self.thread = threading.Thread(target=self.run_bot, args=(settings,))
        self.thread.start()

    def stop_generation(self):
        self.running = False
        self.bot.stop_event.set()
        self.start_button.configure(text="Start Generation", fg_color=["#3B8ED0", "#1F6AA5"])
        self.log("Stopping...")

    async def run_bot_async(self, settings):
        # Wrapper for async loop
        def on_download(path, rhythm):
            # Call back to UI main thread for file processing to be safe or run here if file manager is thread safe.
            # File manager uses pure io, safe enough.
            # But updating UI log must be on main thread.
            try:
                new_path, duration, bpm, kept = self.file_manager.organize_download(
                     path, 
                     settings['download_path'], 
                     rhythm, 
                     int(settings['duration_min']), 
                     int(settings['duration_max']),
                     int(settings['bpm_min']),
                     int(settings['bpm_max'])
                )
                
                bpm_str = f", BPM: {bpm:.0f}" if bpm > 0 else ""
                
                if kept:
                    # File kept
                    self.log(f"Processed: {os.path.basename(new_path)} ({duration:.2f}s{bpm_str}) -> In-Time")
                else:
                    # File deleted
                    self.log(f"Deleted: ({duration:.2f}s{bpm_str}) -> Criteria Mismatch")
            except Exception as e:
                self.log(f"Processing Error: {e}")
                return False
            
            return kept

        await self.bot.generate_music_loop(settings, self.log, on_download)
        self.stop_generation()

    def run_bot(self, settings):
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(self.run_bot_async(settings))
            loop.close()
        except Exception as e:
            self.log(f"Thread Error: {e}")
        finally:
            self.running = False


if __name__ == "__main__":
    app = SunoApp()
    app.mainloop()
