import requests
import time
import subprocess
import os
import threading
from tkinter import  messagebox

from libsonyapi.actions import Actions
from libsonyapi.camera import Camera

class Colors:
    RED = '\033[0;31m'
    GREEN = '\033[0;32m'
    YELLOW = '\033[1;33m'
    NC = '\033[0m'  # No Color

class SonyCameraWebcam(Camera):
    def __init__(self, local_ip):
        super().__init__(local_ip)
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
        result = self.do(Actions.getAvailableIsoSpeedRate)
        if result and 'result' in result:
            return result['result'][1]  # Available values
        return []

    def get_current_iso(self):
        """Get current ISO setting"""
        result = self.do(Actions.getIsoSpeedRate)
        if result and 'result' in result:
            return result['result'][0]
        return None

    def set_iso(self, iso_value):
        """Set ISO value"""
        result = self.do(Actions.setIsoSpeedRate, [iso_value])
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
        result = self.do(Actions.getAvailableShootMode)
        if result and 'result' in result:
            return result['result'][1]
        return []

    def set_shoot_mode(self, mode):
        """Set shooting mode (e.g., 'still', 'movie')"""
        result = self.do(Actions.setShootMode, [mode])
        if result and 'result' in result:
            print(f"Shoot mode set to: {mode}")
            return True
        return False

    def get_available_exposure_modes(self):
        """Get available exposure modes"""
        result = self.do(Actions.getAvailableExposureMode)
        if result and 'result' in result:
            return result['result'][1]
        return []

    def set_exposure_mode(self, mode):
        """Set exposure mode (Manual, Auto, etc.)"""
        result = self.do(Actions.setExposureMode, [mode])
        if result and 'result' in result:
            print(f"Exposure mode set to: {mode}")
            return True
        return False

    def get_liveview_size(self):
        """Get available liveview sizes"""
        result = self.do(Actions.getAvailableLiveviewSize)
        if result and 'result' in result:
            return result['result'][1]
        return []

    def set_liveview_size(self, size):
        """Set liveview size (e.g., 'L', 'M', 'S')"""
        result = self.do(Actions.setLiveviewSize, [size])
        if result and 'result' in result:
            print(f"Liveview size set to: {size}")
            return True
        return False

    def start_liveview(self):
        """Start liveview and return URL"""
        result = self.do(Actions.startLiveview)
        if result and 'result' in result:
            return result['result'][0]
        return None

    def zoom_step(self, direction):
        """
        Perform a single zoom step in the specified direction.
        direction: 'in' or 'out'
        """
        result = self.do(Actions.actZoom, [direction, 'start'])
        result = self.do(Actions.actZoom, [direction, 'stop'])
        if result and 'result' in result:
            print(f"Zoomed {direction} one step")
            return True
        else:
            print(f"Failed to zoom {direction} one step")
            if result and 'error' in result:
                print(f"Error: {result['error']}")
            return False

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
