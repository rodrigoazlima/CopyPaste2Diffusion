"""
Image utilities module for CopyPaste2Diffusion.

Provides image processing functions including resizing and format conversion.
"""

from PIL import Image
import io
from pathlib import Path
from typing import Tuple, Optional


def resize_image(image: Image.Image, max_width: int = 1024, max_height: int = 1024) -> Image.Image:
    """Resize image while preserving aspect ratio.
    
    Args:
        image: PIL Image to resize
        max_width: Maximum width constraint
        max_height: Maximum height constraint
        
    Returns:
        Resized PIL Image maintaining aspect ratio
    """
    orig_width, orig_height = image.size
    
    # Calculate new dimensions preserving aspect ratio
    if orig_width <= max_width and orig_height <= max_height:
        return image.copy()
    
    ratio = min(max_width / orig_width, max_height / orig_height)
    new_width = int(orig_width * ratio)
    new_height = int(orig_height * ratio)
    
    # Ensure dimensions are multiples of 8 (SD requirement)
    new_width = ((new_width + 7) // 8) * 8
    new_height = ((new_height + 7) // 8) * 8
    
    # Use LANCZOS for best quality downsampling
    resized = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
    
    return resized


def image_to_bytes(image: Image.Image, format: str = "PNG") -> bytes:
    """Convert PIL Image to bytes.
    
    Args:
        image: PIL Image to convert
        format: Output format (PNG, JPEG, WEBP)
        
    Returns:
        Image data as bytes
    """
    buffer = io.BytesIO()
    image.save(buffer, format=format)
    return buffer.getvalue()


def bytes_to_image(image_bytes: bytes) -> Optional[Image.Image]:
    """Convert bytes to PIL Image.
    
    Args:
        image_bytes: Raw image data
        
    Returns:
        PIL Image or None if conversion fails
    """
    try:
        return Image.open(io.BytesIO(image_bytes))
    except Exception as e:
        print(f"Failed to convert bytes to image: {e}")
        return None


def get_image_dimensions(image_bytes: bytes) -> Tuple[int, int]:
    """Get image dimensions from bytes.
    
    Args:
        image_bytes: Raw image data
        
    Returns:
        Tuple of (width, height)
    """
    image = bytes_to_image(image_bytes)
    if image:
        return image.size
    return (0, 0)


def save_image(image: Image.Image, filepath: str, format: Optional[str] = None) -> bool:
    """Save PIL Image to file.
    
    Args:
        image: PIL Image to save
        filepath: Output file path
        format: Image format (auto-detected from extension if None)
        
    Returns:
        True if saved successfully, False otherwise
    """
    try:
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
        
        # Auto-detect format from extension if not specified
        if format is None:
            ext = Path(filepath).suffix.lower()
            if ext in {".png", ".jpg", ".jpeg", ".webp"}:
                format = ext.upper().replace("JPEG", "JPG")
            else:
                format = "PNG"
        
        image.save(filepath, format=format)
        return True
    except Exception as e:
        print(f"Failed to save image: {e}")
        return False


def is_valid_image_file(filepath: str) -> bool:
    """Check if a file is a valid image.
    
    Args:
        filepath: Path to the file
        
    Returns:
        True if file exists and is a valid image
    """
    try:
        with Image.open(filepath) as img:
            img.verify()
            return True
    except Exception:
        return False


if __name__ == "__main__":
    # Test image utilities
    import tempfile
    
    # Create a test image
    test_img = Image.new("RGB", (1920, 1080), color=(255, 0, 0))
    
    print(f"Original size: {test_img.size}")
    
    # Resize to max 1024
    resized = resize_image(test_img, max_width=1024, max_height=1024)
    print(f"Resized size: {resized.size}")
    
    # Test save/load cycle
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        temp_path = f.name
    
    if save_image(resized, temp_path):
        print(f"Image saved to {temp_path}")
        
        loaded = bytes_to_image(image_to_bytes(resized))
        print(f"Round-trip successful: {loaded is not None}")
    
    # Clean up
    Path(temp_path).unlink(missing_ok=True)