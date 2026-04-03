"""
Clipboard monitoring module for CopyPaste2Diffusion.

Provides platform-specific clipboard image extraction with polling support.
"""

import sys
from PIL import Image
import io
import logging

logger = logging.getLogger(__name__)


class ClipboardMonitor:
    """Cross-platform clipboard image monitor."""
    
    def __init__(self):
        self._platform = sys.platform
        logger.info(f"Clipboard monitoring initialized for platform: {self._platform}")
    
    def get_image_from_clipboard(self) -> Image.Image | None:
        """Get image from clipboard.
        
        Returns:
            PIL Image if image exists in clipboard, None otherwise
        """
        try:
            if self._platform == "win32":
                return self._get_image_windows()
            elif self._platform == "darwin":
                return self._get_image_macos()
            elif self._platform.startswith("linux"):
                return self._get_image_linux()
            else:
                logger.warning(f"Unsupported platform: {self._platform}")
                return None
        except Exception as e:
            logger.error(f"Failed to get image from clipboard: {e}")
            return None
    
    def _get_image_windows(self) -> Image.Image | None:
        """Get image from clipboard on Windows."""
        try:
            import win32clipboard
            
            win32clipboard.OpenClipboard()
            
            if win32clipboard.IsClipboardFormatAvailable(win32clipboard.CF_DIB):
                data = win32clipboard.GetClipboardData(win32clipboard.CF_DIB)
                
                # Convert DIB to PIL Image
                image = Image.open(io.BytesIO(data))
                win32clipboard.CloseClipboard()
                return image
            
            win32clipboard.CloseClipboard()
            return None
            
        except ImportError:
            logger.error("pywin32 not installed. Install with: pip install pywin32")
            return None
        except Exception as e:
            logger.error(f"Windows clipboard error: {e}")
            return None
    
    def _get_image_macos(self) -> Image.Image | None:
        """Get image from clipboard on macOS."""
        try:
            import subprocess
            
            # Use AppleScript to get clipboard image data
            script = '''
            tell application "System Events"
                set theType to type identifier of (the clipboard as «class PNGf»)
                if theType is in {"public.png", "public.jpeg", "public.tiff"} then
                    get the clipboard as «class PNGf»
                end if
            end tell
            '''
            
            # Try pbpaste with PNG format
            result = subprocess.run(
                ["osascript", "-e", script],
                capture_output=True, text=True
            )
            
            if result.returncode == 0 and result.stdout:
                import base64
                # This is a simplified approach - real implementation may need more robust handling
                return None  # Placeholder
            
            return None
            
        except Exception as e:
            logger.error(f"macOS clipboard error: {e}")
            return None
    
    def _get_image_linux(self) -> Image.Image | None:
        """Get image from clipboard on Linux."""
        try:
            import subprocess
            
            # Try xclip first
            try:
                result = subprocess.run(
                    ["xclip", "-selection", "clipboard", "-t", "image/png", "-o"],
                    capture_output=True, timeout=1
                )
                
                if result.returncode == 0:
                    return Image.open(io.BytesIO(result.stdout))
                    
            except FileNotFoundError:
                pass
            
            # Try xsel as fallback
            try:
                result = subprocess.run(
                    ["xsel", "--clipboard", "--output"],
                    capture_output=True, timeout=1
                )
                
                if result.returncode == 0 and b'PNG' in result.stdout[:8]:
                    return Image.open(io.BytesIO(result.stdout))
                    
            except FileNotFoundError:
                pass
            
            logger.warning("No clipboard tool found. Install xclip or xsel")
            return None
            
        except Exception as e:
            logger.error(f"Linux clipboard error: {e}")
            return None
    
    def has_image_in_clipboard(self) -> bool:
        """Check if there's an image in the clipboard.
        
        Returns:
            True if clipboard contains an image, False otherwise
        """
        try:
            image = self.get_image_from_clipboard()
            return image is not None
        except Exception:
            return False


# Global instance
_clipboard_monitor: ClipboardMonitor | None = None


def get_clipboard_monitor() -> ClipboardMonitor:
    """Get or create the global clipboard monitor instance.
    
    Returns:
        The ClipboardMonitor instance
    """
    global _clipboard_monitor
    if _clipboard_monitor is None:
        _clipboard_monitor = ClipboardMonitor()
    return _clipboard_monitor


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    monitor = get_clipboard_monitor()
    print(f"Platform: {monitor._platform}")
    
    # Test clipboard check
    has_image = monitor.has_image_in_clipboard()
    print(f"Clipboard contains image: {has_image}")