#!/usr/bin/env python3
import requests
import json
import sys
import time
import subprocess
import signal
import os
from urllib.parse import urljoin
import threading
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext

class Colors:
    RED = '\033[0;31m'
    GREEN = '\033[0;32m'
    YELLOW = '\033[1;33m'
    NC = '\033[0m'  # No Color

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

class SonyCameraWebcam:
    def __init__(self, camera_ip, port=8080):
        self.base_url = f"http://{camera_ip}:{port}"
        self.camera_api = urljoin(self.base_url, "/sony/camera")
        self.ffmpeg_process = None
        self.is_streaming = False

    def print_colored(self, message, color=Colors.NC):
        # For GUI, we'll just print normally, but colors can be handled in the text widget if needed
        print(f"{color}{message}{Colors.NC}")

    def send_request(self, method, params=None):
        """Send API request to Sony camera"""
        if params is None:
            params = []
        payload = {
            "method": method,
            "params": params,
            "id": 1,
            "version": "1.0"
        }
        try:
            response = requests.post(self.camera_api, json=payload, timeout=5)
            return response.json()
        except Exception as e:
            self.print_colored(f"Error sending request: {e}", Colors.RED)
            return None

    def get_available_iso_values(self):
        """Get available ISO values"""
        result = self.send_request("getAvailableIsoSpeedRate")
        if result and 'result' in result:
            return result['result'][1]  # Available values
        return []

    def get_current_iso(self):
        """Get current ISO setting"""
        result = self.send_request("getIsoSpeedRate")
        if result and 'result' in result:
            return result['result'][0]
        return None

    def set_iso(self, iso_value):
        """Set ISO value"""
        result = self.send_request("setIsoSpeedRate", [iso_value])
        if result and 'result' in result:
            print(f"ISO set to: {iso_value}")
            return True
        else:
            print(f"Failed to set ISO to {iso_value}")
            if result and 'error' in result:
                print(f"Error: {result['error']}")
            return False

    def get_available_shoot_modes(self):
        """Get available shooting modes"""
        result = self.send_request("getAvailableShootMode")
        if result and 'result' in result:
            return result['result'][1]
        return []

    def set_shoot_mode(self, mode):
        """Set shooting mode (e.g., 'still', 'movie')"""
        result = self.send_request("setShootMode", [mode])
        if result and 'result' in result:
            print(f"Shoot mode set to: {mode}")
            return True
        return False

    def get_available_exposure_modes(self):
        """Get available exposure modes"""
        result = self.send_request("getAvailableExposureMode")
        if result and 'result' in result:
            return result['result'][1]
        return []

    def set_exposure_mode(self, mode):
        """Set exposure mode (Manual, Auto, etc.)"""
        result = self.send_request("setExposureMode", [mode])
        if result and 'result' in result:
            print(f"Exposure mode set to: {mode}")
            return True
        return False

    def get_liveview_size(self):
        """Get available liveview sizes"""
        result = self.send_request("getAvailableLiveviewSize")
        if result and 'result' in result:
            return result['result'][1]
        return []

    def set_liveview_size(self, size):
        """Set liveview size (e.g., 'L', 'M', 'S')"""
        result = self.send_request("setLiveviewSize", [size])
        if result and 'result' in result:
            print(f"Liveview size set to: {size}")
            return True
        return False

    def start_liveview(self):
        """Start liveview and return URL"""
        result = self.send_request("startLiveview")
        if result and 'result' in result:
            return result['result'][0]
        return None

    def optimize_for_streaming(self, target_iso="AUTO"):
        """Optimize camera settings for streaming"""
        self.print_colored("Optimizing camera settings for streaming...", Colors.YELLOW)
        # Set to movie mode for better streaming
        shoot_modes = self.get_available_shoot_modes()
        if 'movie' in shoot_modes:
            self.set_shoot_mode('movie')
        # Set exposure mode to auto or manual
        exposure_modes = self.get_available_exposure_modes()
        print(f"Available exposure modes: {exposure_modes}")
        if 'Manual' in exposure_modes and target_iso != "AUTO":
            self.set_exposure_mode('Manual')
            time.sleep(1)  # Give camera time to switch modes
        elif 'Intelligent Auto' in exposure_modes:
            self.set_exposure_mode('Intelligent Auto')
        elif 'Program Auto' in exposure_modes:
            self.set_exposure_mode('Program Auto')
        # Set ISO
        available_iso = self.get_available_iso_values()
        print(f"Available ISO values: {available_iso}")
        if target_iso in available_iso:
            self.set_iso(target_iso)
        else:
            print(f"ISO {target_iso} not available, current ISO: {self.get_current_iso()}")
        # Set highest quality liveview
        liveview_sizes = self.get_liveview_size()
        print(f"Available liveview sizes: {liveview_sizes}")
        if 'L' in liveview_sizes:
            self.set_liveview_size('L')
        self.print_colored("Camera optimization complete!", Colors.GREEN)

    def command_exists(self, command):
        """Check if a command exists on the system"""
        return subprocess.call(['which', command], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0

    def install_dependencies(self):
        """Install required dependencies"""
        self.print_colored("Checking dependencies...", Colors.YELLOW)
        if not self.command_exists('ffmpeg'):
            self.print_colored("ffmpeg not found. Please install ffmpeg.", Colors.RED)
            messagebox.showerror("Error", "ffmpeg not found. Please install ffmpeg.")
            return False
        if not self.command_exists('v4l2-ctl'):
            self.print_colored("v4l2-utils not found. Please install v4l-utils.", Colors.RED)
            messagebox.showerror("Error", "v4l-utils not found. Please install v4l-utils.")
            return False
        # Check if v4l2loopback module is loaded (we'll assume it's installable)
        result = subprocess.run(['lsmod'], capture_output=True, text=True)
        if 'v4l2loopback' not in result.stdout:
            self.print_colored("v4l2loopback module not loaded. Please ensure it's installed and loadable.", Colors.RED)
            # messagebox.showinfo("Info", "v4l2loopback module not loaded. The script will attempt to load it.")
        return True

    def setup_virtual_device(self, device_number):
        """Setup v4l2loopback virtual device"""
        self.print_colored("Setting up virtual video device...", Colors.YELLOW)
        # Remove existing module if loaded
        subprocess.run(['sudo', 'rmmod', 'v4l2loopback'], stderr=subprocess.DEVNULL)
        # Load v4l2loopback module
        result = subprocess.run([
            'sudo', 'modprobe', 'v4l2loopback',
            f'devices=1',
            f'video_nr={device_number}',
            'card_label="Sony Camera"',
            'exclusive_caps=1'
        ], stderr=subprocess.PIPE, text=True)

        if result.returncode != 0:
            error_msg = result.stderr.strip() if result.stderr else "Failed to load v4l2loopback module."
            self.print_colored(f"Error loading v4l2loopback: {error_msg}", Colors.RED)
            messagebox.showerror("Error", f"Failed to setup virtual device: {error_msg}\n\nYou might need to run the script with sudo or install v4l2loopback-dkms.")
            return None

        virtual_device = f"/dev/video{device_number}"
        # Check if virtual device was created
        if not os.path.exists(virtual_device):
            self.print_colored(f"Error: Virtual device {virtual_device} was not created", Colors.RED)
            messagebox.showerror("Error", f"Virtual device {virtual_device} was not created.")
            return None
        self.print_colored(f"Virtual device {virtual_device} created successfully", Colors.GREEN)
        return virtual_device

    def set_device_format(self, virtual_device, resolution):
        """Set Chrome-compatible capabilities"""
        self.print_colored("Setting Chrome-compatible capabilities...", Colors.YELLOW)
        width, height = resolution.split('x')
        subprocess.run([
            'v4l2-ctl',
            f'--device={virtual_device}',
            f'--set-fmt-video=width={width},height={height},pixelformat=YUYV'
        ], stderr=subprocess.DEVNULL)

    def get_quality_settings(self, quality):
        """Get ffmpeg quality settings based on quality level"""
        settings = {
            "high": {
                "opts": "-b:v 8000k -bufsize 16000k -maxrate 10000k",
                "fps": 30
            },
            "medium": {
                "opts": "-b:v 4000k -bufsize 8000k -maxrate 5000k",
                "fps": 25
            },
            "low": {
                "opts": "-b:v 2000k -bufsize 4000k -maxrate 2500k",
                "fps": 20
            }
        }
        return settings.get(quality, settings["high"])

    def cleanup(self, signum=None, frame=None):
        """Cleanup function"""
        self.print_colored("\nCleaning up...", Colors.YELLOW)
        self.is_streaming = False
        if self.ffmpeg_process:
            self.ffmpeg_process.terminate()
            try:
                self.ffmpeg_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.ffmpeg_process.kill()
        # Note: Removing the module might affect other applications.
        # It's generally safer to leave it loaded.
        # subprocess.run(['sudo', 'rmmod', 'v4l2loopback'], stderr=subprocess.DEVNULL)
        self.print_colored("Cleanup complete", Colors.GREEN)

    def start_streaming(self, device_number=10, resolution="1920x1080", quality="high", target_iso="200"):
        """Main function to start the camera streaming"""
        if self.is_streaming:
            print("Already streaming.")
            return False

        self.print_colored("Sony Camera to Virtual Webcam Setup", Colors.GREEN)
        print("=" * 40)
        # Install dependencies
        if not self.install_dependencies():
            return False

        # Optimize camera settings
        self.optimize_for_streaming(target_iso)
        # Start liveview and get URL
        print("\nStarting liveview...")
        liveview_url = self.start_liveview()
        if not liveview_url:
            self.print_colored("Failed to start liveview", Colors.RED)
            messagebox.showerror("Error", "Failed to start liveview from camera.")
            return False
        print(f"Liveview URL: {liveview_url}")
        # Setup virtual device
        virtual_device = self.setup_virtual_device(device_number)
        if not virtual_device:
            return False
        # Set device format
        self.set_device_format(virtual_device, resolution)
        # Show available video devices
        print("\nAvailable video devices:")
        try:
            result = subprocess.run(['ls', '-la', '/dev/video*'], capture_output=True, text=True)
            if result.stdout:
                print(result.stdout)
            else:
                print("No video devices found")
        except:
            print("Could not list video devices")

        # Get quality settings
        quality_settings = self.get_quality_settings(quality)
        print(f"\nStream URL: {liveview_url}")
        print(f"Virtual Device: {virtual_device}")
        print(f"Resolution: {resolution}")
        print(f"Quality: {quality}")
        print("")
        self.print_colored("Starting stream to virtual camera...", Colors.GREEN)
        print(f"Resolution: {resolution} @ {quality_settings['fps']}fps")
        print(f"Quality: {quality} ({quality_settings['opts']})")
        print("Press Stop Streaming to stop")
        print("")
        print(f"You can now use '{virtual_device}' as a webcam in applications like:")
        print("- Zoom, Teams, Skype")
        print("- OBS Studio")
        print("- Browser video calls")
        print("- Any application that supports V4L2 cameras")
        print("")

        # Build ffmpeg command
        ffmpeg_cmd = [
            'ffmpeg',
            '-f', 'mjpeg',
            '-i', liveview_url,
            '-vf', f'scale={resolution}:flags=lanczos',
            '-r', str(quality_settings['fps'])
        ] + quality_settings['opts'].split() + [
            '-vcodec', 'rawvideo',
            '-pix_fmt', 'yuyv422',
            '-threads', '0',
            '-f', 'v4l2',
            virtual_device
        ]

        # Start ffmpeg stream in a separate thread to keep GUI responsive
        def run_ffmpeg():
            self.is_streaming = True
            try:
                self.ffmpeg_process = subprocess.Popen(ffmpeg_cmd)
                self.ffmpeg_process.wait()
            except Exception as e:
                self.print_colored(f"FFmpeg error: {e}", Colors.RED)
                messagebox.showerror("Error", f"FFmpeg error: {e}")
            finally:
                self.is_streaming = False
                self.print_colored("Streaming stopped.", Colors.YELLOW)

        self.ffmpeg_thread = threading.Thread(target=run_ffmpeg, daemon=True)
        self.ffmpeg_thread.start()
        return True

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

        # Buttons frame
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=5, column=0, columnspan=2, pady=10)

        self.start_button = ttk.Button(button_frame, text="Start Streaming", command=self.start_streaming)
        self.start_button.pack(side=tk.LEFT, padx=5)

        self.stop_button = ttk.Button(button_frame, text="Stop Streaming", command=self.stop_streaming, state='disabled')
        self.stop_button.pack(side=tk.LEFT, padx=5)

        # Output Text Area
        ttk.Label(main_frame, text="Output:").grid(row=6, column=0, sticky=tk.W, pady=(10, 2))
        self.output_text = scrolledtext.ScrolledText(main_frame, width=70, height=20, state='disabled')
        self.output_text.grid(row=7, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=2)

        # Configure grid weights for resizing
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(7, weight=1)

        # Redirect print statements to the text area
        sys.stdout = TextRedirector(self.output_text)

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

        # Run the streaming process in a separate thread to keep the GUI responsive
        def run_streaming():
            try:
                self.camera = SonyCameraWebcam(camera_ip)
                success = self.camera.start_streaming(device_number, resolution, quality, target_iso)
                if not success:
                    # Re-enable start button on failure
                    self.root.after(0, lambda: self.start_button.config(state='normal'))
                    self.root.after(0, lambda: self.stop_button.config(state='disabled'))
            except Exception as e:
                messagebox.showerror("Error", f"An error occurred: {e}")
                self.root.after(0, lambda: self.start_button.config(state='normal'))
                self.root.after(0, lambda: self.stop_button.config(state='disabled'))

        self.streaming_thread = threading.Thread(target=run_streaming, daemon=True)
        self.streaming_thread.start()

    def stop_streaming(self):
        if self.camera and self.camera.is_streaming:
            self.camera.cleanup()
        # Re-enable start button and disable stop button
        self.start_button.config(state='normal')
        self.stop_button.config(state='disabled')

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
