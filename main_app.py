import os
import sys
import threading
import webbrowser
import customtkinter as ctk
from tkinter import filedialog, messagebox
from core_logic import process_image
from config_manager import load_config, save_config

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class SettingsWindow(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Settings")
        self.geometry("350x250")
        self.parent = parent
        
        self.grid_columnconfigure(1, weight=1)
        
        # Heading
        ctk.CTkLabel(self, text="Global Default Qualities", font=ctk.CTkFont(weight="bold")).grid(row=0, column=0, columnspan=2, pady=10)
        
        # JPG
        ctk.CTkLabel(self, text="JPG Default (%):").grid(row=1, column=0, padx=10, pady=5, sticky="w")
        self.jpg_var = ctk.IntVar(value=parent.config["presets"].get("jpg", 80))
        ctk.CTkEntry(self, textvariable=self.jpg_var, width=80).grid(row=1, column=1, padx=10, pady=5, sticky="w")
        
        # PNG
        ctk.CTkLabel(self, text="PNG Default (%):").grid(row=2, column=0, padx=10, pady=5, sticky="w")
        self.png_var = ctk.IntVar(value=parent.config["presets"].get("png", 80))
        ctk.CTkEntry(self, textvariable=self.png_var, width=80).grid(row=2, column=1, padx=10, pady=5, sticky="w")
        
        # HEIC
        ctk.CTkLabel(self, text="HEIC Default (%):").grid(row=3, column=0, padx=10, pady=5, sticky="w")
        self.heic_var = ctk.IntVar(value=parent.config["presets"].get("heic", 35))
        ctk.CTkEntry(self, textvariable=self.heic_var, width=80).grid(row=3, column=1, padx=10, pady=5, sticky="w")
        
        ctk.CTkLabel(self, text="(Aim for 35 with HEIC for best size efficiency)", text_color="gray", font=ctk.CTkFont(size=11)).grid(row=4, column=0, columnspan=2, pady=(0, 15))
        
        # Save Button
        ctk.CTkButton(self, text="Save Settings", command=self.save_settings).grid(row=5, column=0, columnspan=2, pady=10)
        
        self.transient(parent) # tie to parent window
        self.grab_set()        # make modal
        
    def save_settings(self):
        try:
            self.parent.config["presets"]["jpg"] = int(self.jpg_var.get())
            self.parent.config["presets"]["png"] = int(self.png_var.get())
            self.parent.config["presets"]["heic"] = int(self.heic_var.get())
            save_config(self.parent.config)
            messagebox.showinfo("Success", "Settings saved! Defaults will be used on app restart or when selecting a new format.")
            self.destroy()
        except ValueError:
            messagebox.showerror("Error", "Please enter valid integers for quality.")

class ImageCompressorApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # --- Configuration ---
        self.config = load_config()
        self.session_preset_cache = {} # To remember edits while app is open without altering global defaults

        # --- Window Setup ---
        self.title("OptiPic")
        
        # Load the custom window icon
        icon_path = "optipic.ico"
        if getattr(sys, 'frozen', False):
            icon_path = os.path.join(sys._MEIPASS, "optipic.ico")
            
        if os.path.exists(icon_path):
            try:
                self.iconbitmap(icon_path)
            except Exception:
                pass
                
        self.geometry("1000x700") # slightly wider
        self.minsize(950, 600)
        self.configure(fg_color="#121212")

        # --- Base Layout ---
        self.grid_columnconfigure(0, weight=4) 
        self.grid_columnconfigure(1, weight=3) 
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)

        # ====== LEFT PANE (Batch Files & Status) ======
        self.left_pane = ctk.CTkFrame(self, fg_color=("#EBEBEB", "#1E1E1E"), corner_radius=15)
        self.left_pane.grid(row=0, column=0, padx=(25, 10), pady=(25, 15), sticky="nsew")
        self.left_pane.grid_columnconfigure(0, weight=1)
        self.left_pane.grid_rowconfigure(2, weight=1)

        # Title Area
        self.title_frame = ctk.CTkFrame(self.left_pane, fg_color="transparent")
        self.title_frame.grid(row=0, column=0, sticky="ew", padx=25, pady=(25, 5))
        self.title_frame.grid_columnconfigure(0, weight=1)
        
        self.title_label = ctk.CTkLabel(
            self.title_frame, 
            text="OptiPic", 
            font=ctk.CTkFont(family="Inter", size=32, weight="bold")
        )
        self.title_label.grid(row=0, column=0, sticky="w")
        
        self.settings_btn = ctk.CTkButton(
            self.title_frame, 
            text="⚙️ Settings", 
            width=30, height=30, 
            fg_color="#333333", hover_color="#444444",
            command=self.open_settings
        )
        self.settings_btn.grid(row=0, column=1, sticky="e")

        self.subtitle_label = ctk.CTkLabel(
            self.left_pane, 
            text="Select images below to begin batch processing.", 
            text_color="gray",
            font=ctk.CTkFont(size=14)
        )
        self.subtitle_label.grid(row=1, column=0, padx=25, pady=(0, 20), sticky="w")

        # Drop Zone / List
        self.file_list_frame = ctk.CTkScrollableFrame(
            self.left_pane, 
            fg_color=("#D9D9D9", "#0F0F0F"),
            corner_radius=10,
            border_width=2,
            border_color="#1E1E1E"
        )
        self.file_list_frame.grid(row=2, column=0, padx=25, pady=(0, 15), sticky="nsew")
        
        self.file_list_labels = []
        self.selected_files = []

        # Action Buttons below list
        self.btn_frame = ctk.CTkFrame(self.left_pane, fg_color="transparent")
        self.btn_frame.grid(row=3, column=0, padx=25, pady=(0, 25), sticky="ew")
        self.btn_frame.grid_columnconfigure(0, weight=1)
        self.btn_frame.grid_columnconfigure(1, weight=1)

        self.select_btn = ctk.CTkButton(
            self.btn_frame, 
            text="+ Add Images", 
            command=self.select_files,
            height=40,
            corner_radius=8,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#3B82F6", hover_color="#2563EB"
        )
        self.select_btn.grid(row=0, column=0, padx=(0, 5), sticky="ew")
        
        self.clear_btn = ctk.CTkButton(
            self.btn_frame, 
            text="Clear Batch", 
            command=self.clear_batch,
            height=40,
            corner_radius=8,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#EF4444", hover_color="#DC2626" # Red
        )
        self.clear_btn.grid(row=0, column=1, padx=(5, 0), sticky="ew")

        # ====== RIGHT PANE (Settings & Action) ======
        self.right_pane = ctk.CTkFrame(self, fg_color=("#D9D9D9", "#282828"), corner_radius=15)
        self.right_pane.grid(row=0, column=1, padx=(10, 25), pady=(25, 15), sticky="nsew")
        self.right_pane.grid_columnconfigure(0, weight=1)
        
        # Settings Header
        self.settings_header = ctk.CTkLabel(
            self.right_pane, 
            text="Output Settings", 
            font=ctk.CTkFont(size=20, weight="bold")
        )
        self.settings_header.grid(row=0, column=0, padx=25, pady=(25, 10), sticky="w")

        # Format Selection
        self.format_var = ctk.StringVar(value="HEIC")
        self.format_menu = ctk.CTkOptionMenu(
            self.right_pane, 
            values=["Same as Source", "JPG", "PNG", "HEIC"],
            variable=self.format_var,
            command=self.on_format_change,
            height=35, corner_radius=6
        )
        self.format_menu.grid(row=1, column=0, padx=25, pady=(0, 15), sticky="ew")

        # Smart Quality Slider
        self.quality_frame = ctk.CTkFrame(self.right_pane, fg_color="transparent")
        self.quality_frame.grid(row=2, column=0, padx=25, pady=(0, 15), sticky="ew")
        self.quality_frame.grid_columnconfigure(0, weight=1)
        
        self.quality_value_label = ctk.CTkLabel(self.quality_frame, text="80%", font=ctk.CTkFont(weight="bold"))
        self.quality_value_label.grid(row=0, column=1, sticky="e")

        self.quality_var = ctk.IntVar(value=80)
        self.quality_slider = ctk.CTkSlider(
            self.quality_frame, 
            from_=1, to=100, 
            variable=self.quality_var,
            command=self.on_quality_slide,
            button_color="#3B82F6", button_hover_color="#2563EB"
        )
        self.quality_slider.grid(row=1, column=0, columnspan=2, pady=(5, 0), sticky="ew")

        # Suffix Input
        self.suffix_label = ctk.CTkLabel(self.right_pane, text="File Suffix", text_color="gray", font=ctk.CTkFont(weight="bold"))
        self.suffix_label.grid(row=3, column=0, padx=25, pady=(0, 0), sticky="w")

        self.suffix_var = ctk.StringVar(value=self.config.get("suffix", "_compressed"))
        self.suffix_entry = ctk.CTkEntry(
            self.right_pane,
            textvariable=self.suffix_var,
            placeholder_text="(Leave blank to overwrite)",
            height=30, corner_radius=6
        )
        self.suffix_entry.grid(row=4, column=0, padx=25, pady=(0, 15), sticky="ew")

        # Output Directory logic
        self.output_dir_label = ctk.CTkLabel(self.right_pane, text="Output Folder", text_color="gray", font=ctk.CTkFont(weight="bold"))
        self.output_dir_label.grid(row=5, column=0, padx=25, pady=(0, 0), sticky="w")
        
        self.out_dir_frame = ctk.CTkFrame(self.right_pane, fg_color="transparent")
        self.out_dir_frame.grid(row=6, column=0, padx=25, pady=(0, 5), sticky="ew")
        self.out_dir_frame.grid_columnconfigure(0, weight=1)
        
        self.output_dir_var = ctk.StringVar(value=self.config.get("output_dir", ""))
        self.output_dir_entry = ctk.CTkEntry(self.out_dir_frame, textvariable=self.output_dir_var, height=30, corner_radius=6)
        self.output_dir_entry.grid(row=0, column=0, sticky="ew", padx=(0, 5))
        
        self.browse_btn = ctk.CTkButton(self.out_dir_frame, text="Browse", width=60, height=30, command=self.browse_output_dir)
        self.browse_btn.grid(row=0, column=1)

        self.same_folder_var = ctk.BooleanVar(value=self.config.get("same_folder", True))
        self.same_folder_chk = ctk.CTkCheckBox(
            self.right_pane, text="Save to same folder as input", 
            variable=self.same_folder_var, 
            command=self.toggle_out_dir
        )
        self.same_folder_chk.grid(row=7, column=0, padx=25, pady=(0, 15), sticky="w")

        # Keep Metadata Toggle
        self.keep_meta_var = ctk.BooleanVar(value=self.config.get("keep_metadata", True))
        self.keep_meta_chk = ctk.CTkCheckBox(
            self.right_pane, text="Keep Original Metadata (EXIF/Location)", 
            variable=self.keep_meta_var,
            command=self.save_immediate_settings
        )
        self.keep_meta_chk.grid(row=8, column=0, padx=25, pady=(0, 15), sticky="w")

        # Resize Image
        self.resize_frame = ctk.CTkFrame(self.right_pane, fg_color="transparent")
        self.resize_frame.grid(row=9, column=0, padx=25, pady=(0, 10), sticky="ew")
        self.resize_frame.grid_columnconfigure(0, weight=1)
        self.resize_frame.grid_columnconfigure(1, weight=1)

        self.resize_label = ctk.CTkLabel(self.resize_frame, text="Resize Filter", text_color="gray", font=ctk.CTkFont(weight="bold"))
        self.resize_label.grid(row=0, column=0, columnspan=2, pady=(0, 5), sticky="w")

        self.resize_var = ctk.StringVar(value="None")
        self.resize_menu = ctk.CTkOptionMenu(
            self.resize_frame, 
            values=["None", "Percentage (%)", "Width (px)"],
            variable=self.resize_var,
            command=self.toggle_resize_entry,
            height=30, corner_radius=6
        )
        self.resize_menu.grid(row=1, column=0, padx=(0, 10), sticky="ew")

        self.resize_val_var = ctk.StringVar(value="100")
        self.resize_entry = ctk.CTkEntry(
            self.resize_frame,
            textvariable=self.resize_val_var,
            state="disabled",
            height=30, corner_radius=6
        )
        self.resize_entry.grid(row=1, column=1, sticky="ew")

        # Spacer
        self.right_pane.grid_rowconfigure(10, weight=1) 

        # Action Area
        self.status_var = ctk.StringVar(value="Ready")
        self.status_label = ctk.CTkLabel(self.right_pane, textvariable=self.status_var, font=ctk.CTkFont(size=13))
        self.status_label.grid(row=11, column=0, padx=25, pady=(0, 5))

        self.progress_bar = ctk.CTkProgressBar(self.right_pane, mode="determinate", progress_color="#10B981") 
        self.progress_bar.grid(row=12, column=0, padx=25, pady=(0, 10), sticky="ew")
        self.progress_bar.set(0)
        self.progress_bar.grid_remove()

        self.compress_btn = ctk.CTkButton(
            self.right_pane, 
            text="Start Batch Validation", # Changed per logic
            height=45,
            corner_radius=8,
            font=ctk.CTkFont(size=16, weight="bold"),
            fg_color="#10B981", hover_color="#059669", 
            command=self.start_batch_compression
        )
        self.compress_btn.grid(row=13, column=0, padx=25, pady=(0, 25), sticky="ew")
        
        # --- Footer Credits ---
        self.footer_label = ctk.CTkLabel(
            self, 
            text="made by Arvind Khoja", 
            text_color="#9CA3AF", 
            font=ctk.CTkFont(size=12, underline=True),
            cursor="hand2"
        )
        self.footer_label.grid(row=1, column=0, columnspan=2, pady=(0, 10))
        self.footer_label.bind("<Button-1>", lambda e: webbrowser.open("https://github.com/arvind-khoja/OptiPic"))

        # Initialize UI status
        self.toggle_out_dir()
        self.on_format_change(self.format_var.get())

    # --- Feature Logic ---
    def open_settings(self):
        SettingsWindow(self)

    def clear_batch(self):
        self.selected_files.clear()
        self.update_file_list_ui()

    def browse_output_dir(self):
        directory = filedialog.askdirectory(title="Select Output Folder")
        if directory:
            self.output_dir_var.set(directory)
            self.save_immediate_settings()

    def toggle_out_dir(self):
        if self.same_folder_var.get():
            self.output_dir_entry.configure(state="disabled", fg_color="#333333")
            self.browse_btn.configure(state="disabled")
        else:
            self.output_dir_entry.configure(state="normal", fg_color=["#F9F9FA", "#343638"])
            self.browse_btn.configure(state="normal")
        self.save_immediate_settings()

    def save_immediate_settings(self):
        self.config["suffix"] = self.suffix_var.get()
        self.config["output_dir"] = self.output_dir_var.get()
        self.config["same_folder"] = self.same_folder_var.get()
        self.config["keep_metadata"] = self.keep_meta_var.get()
        threading.Thread(target=save_config, args=(self.config,), daemon=True).start()

    def on_format_change(self, selected_format):
        fmt = selected_format.lower()
        if fmt == "same as source":
            self.quality_slider.configure(state="disabled")
            self.quality_value_label.configure(text="Auto")
        else:
            self.quality_slider.configure(state="normal")
            # If changed during session, load session value, otherwise load global default
            preset_val = self.session_preset_cache.get(fmt, self.config["presets"].get(fmt, 80))
            self.quality_var.set(preset_val)
            self.quality_value_label.configure(text=f"{preset_val}%")

    def on_quality_slide(self, value):
        val_int = int(value)
        self.quality_value_label.configure(text=f"{val_int}%")
        
        fmt = self.format_var.get().lower()
        if fmt != "same as source":
            self.session_preset_cache[fmt] = val_int # Save for this session only
            
        self.save_immediate_settings()

    def select_files(self):
        filetypes = (("Image files", "*.jpg;*.jpeg;*.png;*.heic;*.heif"), ("All files", "*.*"))
        filenames = filedialog.askopenfilenames(title="Select Images", filetypes=filetypes)
        if filenames:
            for f in filenames:
                if f not in self.selected_files:
                    self.selected_files.append(f)
            self.update_file_list_ui()

    def update_file_list_ui(self):
        for label in self.file_list_labels:
            label.destroy()
        self.file_list_labels.clear()

        if not self.selected_files:
            lbl = ctk.CTkLabel(self.file_list_frame, text="No files selected.", text_color="gray")
            lbl.pack(anchor="w", pady=10, padx=10)
            self.file_list_labels.append(lbl)
            self.compress_btn.configure(text="Start Batch Validation", state="normal")
        else:
            # Add Total Files header
            total_lbl = ctk.CTkLabel(self.file_list_frame, text=f"Total Files: {len(self.selected_files)}", font=ctk.CTkFont(size=14, weight="bold"))
            total_lbl.pack(anchor="w", pady=(5, 10), padx=10)
            self.file_list_labels.append(total_lbl)
            
            for f in self.selected_files:
                filename = os.path.basename(f)
                lbl = ctk.CTkLabel(self.file_list_frame, text=f"• {filename}", font=ctk.CTkFont(size=13))
                lbl.pack(anchor="w", pady=4, padx=10)
                self.file_list_labels.append(lbl)
            self.compress_btn.configure(text=f"Process {len(self.selected_files)} Files", state="normal")
                
        self.status_var.set(f"{len(self.selected_files)} file(s) ready.")

    def toggle_resize_entry(self, choice):
        if choice == "None":
            self.resize_entry.configure(state="disabled")
        else:
            self.resize_entry.configure(state="normal")
            if choice == "Percentage (%)":
                self.resize_val_var.set("50")
            elif choice == "Width (px)":
                self.resize_val_var.set("1920")

    # --- Execution Logic ---
    def start_batch_compression(self):
        if not self.selected_files:
            messagebox.showwarning("Warning", "Please select at least one image!")
            return

        out_format = self.format_var.get()
        suffix = self.suffix_var.get()
        resize_mode = self.resize_var.get()
        same_folder = self.same_folder_var.get()
        
        # Verify custom directory if enabled
        custom_dir = self.output_dir_var.get().strip()
        if not same_folder:
            if not custom_dir:
                messagebox.showwarning("Notice", "Please specify an Output Folder or check 'Save to same folder'.")
                return
            if not os.path.exists(custom_dir):
                try:
                    os.makedirs(custom_dir, exist_ok=True)
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to create output directory: {e}")
                    return

        self.save_immediate_settings()
        
        if prefix := suffix.strip() == "" and same_folder:
             answer = messagebox.askyesno("Overwrite Warning", "Saving to the same folder with a blank suffix means original files may be overwritten. Proceed?")
             if not answer: return

        try:
            resize_value = float(self.resize_val_var.get())
        except ValueError:
            messagebox.showerror("Error", "Please enter a valid number for resizing.")
            return

        self.compress_btn.configure(state="disabled", text="Processing...")
        self.select_btn.configure(state="disabled")
        self.clear_btn.configure(state="disabled")
        self.progress_bar.grid()
        self.progress_bar.set(0)
        
        files_to_process = list(self.selected_files)

        threading.Thread(
            target=self.run_batch_worker, 
            args=(files_to_process, out_format, suffix, resize_mode, resize_value, same_folder, custom_dir),
            daemon=True
        ).start()

    def run_batch_worker(self, files, out_format, suffix, resize_mode, resize_value, same_folder, custom_dir):
        total = len(files)
        success_count = 0
        total_orig_bytes = 0
        total_new_bytes = 0
        errors = []
        
        keep_metadata = self.keep_meta_var.get()

        for index, input_path in enumerate(files):
            self.after(0, lambda idx=index: self.status_var.set(f"Processing {idx+1} of {total}..."))
            
            current_target_format = out_format
            if out_format.upper() == "SAME AS SOURCE":
                orig_ext = os.path.splitext(input_path)[1].lower().replace(".", "")
                current_target_format = 'jpg' if orig_ext == 'jpeg' else orig_ext
                
            # If format has session preset, use it, else global default
            quality = self.session_preset_cache.get(
                current_target_format.lower(), 
                self.config["presets"].get(current_target_format.lower(), 80)
            )
            
            base_dir, base_file = os.path.split(input_path)
            basename, _ = os.path.splitext(base_file)
            
            ext_mapping = {'jpg': '.jpg', 'jpeg': '.jpg', 'heic': '.heic', 'heif': '.heic', 'png': '.png'}
            final_ext = ext_mapping.get(current_target_format.lower(), '.jpg')
            
            output_dir = base_dir if same_folder else custom_dir
            output_path = os.path.join(output_dir, f"{basename}{suffix}{final_ext}")

            success, msg, orig_b, new_b = process_image(input_path, output_path, current_target_format, quality, resize_mode, resize_value, keep_metadata)
            self.after(0, lambda progress=(index+1)/total: self.progress_bar.set(progress))
            
            if success:
                success_count += 1
                total_orig_bytes += orig_b
                total_new_bytes += new_b
            else:
                errors.append(f"{os.path.basename(input_path)}: {msg}")
                

        self.after(0, self.finish_batch, total, success_count, errors, total_orig_bytes, total_new_bytes)

    def finish_batch(self, total, success_count, errors, orig_bytes, new_bytes):
        self.compress_btn.configure(state="normal", text="Start Batch Validation")
        self.select_btn.configure(state="normal")
        self.clear_btn.configure(state="normal")
        self.progress_bar.grid_remove()
        
        if success_count == total:
             self.status_var.set("All files successfully processed!")
             
             orig_mb = orig_bytes / (1024 * 1024)
             new_mb = new_bytes / (1024 * 1024)
             saved_pct = ((orig_bytes - new_bytes) / orig_bytes * 100) if orig_bytes > 0 else 0
             
             details = (
                 f"Files Processed: {total}\n\n"
                 f"Starting Size: {orig_mb:.2f} MB\n"
                 f"Final Size:    {new_mb:.2f} MB\n"
                 f"Storage Saved: {saved_pct:.1f}%"
             )
             messagebox.showinfo("Processing Complete", details)
             self.clear_batch()
        else:
             self.status_var.set(f"Finished with {len(errors)} error(s).")
             err_msg = "\n".join(errors[:5])
             if len(errors) > 5: err_msg += "\n...and more."
             messagebox.showwarning("Partial Success", f"Processed {success_count}/{total} files.\n\nErrors:\n{err_msg}")
             self.compress_btn.configure(text=f"Process {len(self.selected_files)} Files")

if __name__ == "__main__":
    app = ImageCompressorApp()
    app.mainloop()
