#!/usr/bin/env python3
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from sony_camera_webcam import SonyCameraWebcam

class TextRedirector:
    """Redirects print statements to a Tkinter Text widget."""
    def __init__(self, widget, tag=""):
        self.widget = widget
        self.tag = tag

    def write(self, str):
        self.widget.configure(state='normal')
        self.widget.insert(tk.END, str, (self.tag,))
        self.widget.configure(state='disabled')
        # Auto-scroll to the bottom
        self.widget.see(tk.END)

    def flush(self):
        pass

class SonyCameraGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Sony Camera to Webcam")
        self.camera = None

        # Create and layout the GUI elements
        self.create_widgets()

    def create_widgets(self):
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # Camera IP
        ttk.Label(main_frame, text="Camera IP:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.ip_var = tk.StringVar(value="192.168.1.100")
        self.ip_entry = ttk.Entry(main_frame, textvariable=self.ip_var, width=20)
        self.ip_entry.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=2)

        # ISO Value
        ttk.Label(main_frame, text="ISO Value:").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.iso_var = tk.StringVar(value="200")
        self.iso_combo = ttk.Combobox(main_frame, textvariable=self.iso_var, width=17)
        self.iso_combo['values'] = ("AUTO", "100", "200", "400", "800", "1600", "3200", "6400")
        self.iso_combo.grid(row=1, column=1, sticky=(tk.W, tk.E), pady=2)
        self.iso_combo.set("200") # Set default value

        # Device Number
        ttk.Label(main_frame, text="Device Number:").grid(row=2, column=0, sticky=tk.W, pady=2)
        self.device_var = tk.StringVar(value="10")
        self.device_spin = ttk.Spinbox(main_frame, from_=0, to=99, textvariable=self.device_var, width=18)
        self.device_spin.grid(row=2, column=1, sticky=(tk.W, tk.E), pady=2)

        # Resolution
        ttk.Label(main_frame, text="Resolution:").grid(row=3, column=0, sticky=tk.W, pady=2)
        self.resolution_var = tk.StringVar(value="1920x1080")
        self.resolution_combo = ttk.Combobox(main_frame, textvariable=self.resolution_var, width=17)
        self.resolution_combo['values'] = ("1920x1080", "1280x720", "640x480", "3840x2160")
        self.resolution_combo.grid(row=3, column=1, sticky=(tk.W, tk.E), pady=2)

        # Quality
        ttk.Label(main_frame, text="Quality:").grid(row=4, column=0, sticky=tk.W, pady=2)
        self.quality_var = tk.StringVar(value="high")
        self.quality_combo = ttk.Combobox(main_frame, textvariable=self.quality_var, width=17)
        self.quality_combo['values'] = ("high", "medium", "low")
        self.quality_combo.grid(row=4, column=1, sticky=(tk.W, tk.E), pady=2)

        # Zoom Controls Frame
        zoom_frame = ttk.LabelFrame(main_frame, text="Zoom Controls", padding="10")
        zoom_frame.grid(row=5, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=10)

        # Zoom Buttons
        zoom_button_frame = ttk.Frame(zoom_frame)
        zoom_button_frame.grid(row=1, column=0, columnspan=2, pady=5)

        # Zoom Step Buttons
        zoom_step_frame = ttk.Frame(zoom_frame)
        zoom_step_frame.grid(row=2, column=0, columnspan=2, pady=5)

        self.zoom_out_step_button = ttk.Button(zoom_step_frame, text="Zoom Out (Step)", command=lambda: self.zoom_step("out"))
        self.zoom_out_step_button.pack(side=tk.LEFT, padx=5)

        self.zoom_in_step_button = ttk.Button(zoom_step_frame, text="Zoom In (Step)", command=lambda: self.zoom_step("in"))
        self.zoom_in_step_button.pack(side=tk.LEFT, padx=5)

        # Buttons frame
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=6, column=0, columnspan=2, pady=10)

        self.start_button = ttk.Button(button_frame, text="Start Streaming", command=self.start_streaming)
        self.start_button.pack(side=tk.LEFT, padx=5)

        self.stop_button = ttk.Button(button_frame, text="Stop Streaming", command=self.stop_streaming, state='disabled')
        self.stop_button.pack(side=tk.LEFT, padx=5)

        # Output Text Area
        ttk.Label(main_frame, text="Output:").grid(row=7, column=0, sticky=tk.W, pady=(10, 2))
        self.output_text = scrolledtext.ScrolledText(main_frame, width=70, height=20, state='disabled')
        self.output_text.grid(row=8, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=2)

        # Configure grid weights for resizing
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(8, weight=1)

        # Redirect print statements to the text area
        sys.stdout = TextRedirector(self.output_text)

    def zoom_step(self, direction):
        """Perform a single zoom step"""
        if self.camera:
            self.camera.zoom_step(direction)
        else:
            messagebox.showwarning("Warning", "Camera not connected. Start streaming first.")

    def start_streaming(self):
        camera_ip = self.ip_var.get().strip()
        if not camera_ip:
            messagebox.showerror("Input Error", "Please enter a Camera IP address.")
            return

        try:
            device_number = int(self.device_var.get())
        except ValueError:
            messagebox.showerror("Input Error", "Device Number must be an integer.")
            return

        target_iso = self.iso_var.get()
        resolution = self.resolution_var.get()
        quality = self.quality_var.get()

        # Disable start button and enable stop button
        self.start_button.config(state='disabled')
        self.stop_button.config(state='normal')
        # Enable zoom buttons
        self.zoom_in_step_button.config(state='normal')
        self.zoom_out_step_button.config(state='normal')

        # Run the streaming process in a separate thread to keep the GUI responsive
        def run_streaming():
            try:
                self.camera = SonyCameraWebcam(camera_ip)
                success = self.camera.start_streaming(device_number, resolution, quality, target_iso)
                if not success:
                    # Re-enable start button on failure
                    self.root.after(0, lambda: self.start_button.config(state='normal'))
                    self.root.after(0, lambda: self.stop_button.config(state='disabled'))
                    self.root.after(0, lambda: self.disable_zoom_controls())
            except Exception as e:
                messagebox.showerror("Error", f"An error occurred: {e}")
                self.root.after(0, lambda: self.start_button.config(state='normal'))
                self.root.after(0, lambda: self.stop_button.config(state='disabled'))
                self.root.after(0, lambda: self.disable_zoom_controls())

        self.streaming_thread = threading.Thread(target=run_streaming, daemon=True)
        self.streaming_thread.start()

    def disable_zoom_controls(self):
        """Disable zoom control buttons"""
        self.zoom_in_step_button.config(state='disabled')
        self.zoom_out_step_button.config(state='disabled')

    def stop_streaming(self):
        if self.camera and self.camera.is_streaming:
            self.camera.cleanup()
        # Re-enable start button and disable stop button
        self.start_button.config(state='normal')
        self.stop_button.config(state='disabled')
        # Disable zoom buttons
        self.disable_zoom_controls()

    def on_closing(self):
        """Handle the window closing event."""
        if self.camera and self.camera.is_streaming:
            self.camera.cleanup()
        self.root.destroy()

def main():
    root = tk.Tk()
    app = SonyCameraGUI(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()

if __name__ == "__main__":
    main()
