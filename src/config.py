"""
Configuration module for CopyPaste2Diffusion.

Handles loading and parsing of environment variables with validation.
"""

import os
from pathlib import Path
from typing import Optional

# Base directory configuration
OUTPUT_DIR: str = os.getenv("OUTPUT_DIR", "clipboard_images")
IMAGE_FORMAT: str = os.getenv("IMAGE_FORMAT", "PNG").upper()

# Clipboard monitoring settings
CLIPBOARD_POLL_INTERVAL: float = max(0.01, float(os.getenv("CLIPBOARD_POLL_INTERVAL", "1.0")))
CHECK_MISSING_ENHANCED: bool = os.getenv("CHECK_MISSING_ENHANCED", "false").lower() in ("true", "1", "yes")
CHECK_INTERVAL: float = max(1.0, float(os.getenv("CHECK_INTERVAL", "60.0")))

# Async processing limits
MAX_CONCURRENT_JOBS: int = max(1, int(os.getenv("MAX_CONCURRENT_JOBS", "10")))
JOB_TIMEOUT_SECONDS: float = max(1.0, float(os.getenv("JOB_TIMEOUT_SECONDS", "600.0")))

# Stable Diffusion API configuration
SD_API_BASE_URL: str = os.getenv("SD_API_BASE_URL", "http://127.0.0.1:7860")
SD_CONNECT_TIMEOUT: float = max(1.0, float(os.getenv("SD_CONNECT_TIMEOUT", "360.0")))
SD_REQUEST_TIMEOUT: float = max(1.0, float(os.getenv("SD_REQUEST_TIMEOUT", "600.0")))
SD_PRESET_NAMES: str = os.getenv("SD_PRESET_NAMES", "high_quality")

# Output paths (derived from OUTPUT_DIR)
OUTPUT_DIR_PRESET: str = str(Path(OUTPUT_DIR) / ".preset")
OUTPUT_DIR_CLIPBOARD: str = str(Path(OUTPUT_DIR) / "clipboard")
OUTPUT_DIR_PROCESSED: str = str(Path(OUTPUT_DIR) / "processed")
OUTPUT_DIR_ENHANCED: str = str(Path(OUTPUT_DIR) / "enhanced")

# Runtime configuration
DRY_RUN: bool = os.getenv("DRY_RUN", "false").lower() in ("true", "1", "yes")


def validate_config() -> bool:
    """Validate configuration values."""
    required_dirs = [OUTPUT_DIR_PRESET, OUTPUT_DIR_CLIPBOARD, OUTPUT_DIR_PROCESSED, OUTPUT_DIR_ENHANCED]
    
    if not DRY_RUN and not os.path.exists(OUTPUT_DIR):
        try:
            for dir_path in required_dirs:
                Path(dir_path).mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise RuntimeError(f"Failed to create output directories: {e}")
    
    # Validate SD API timeout values
    if SD_REQUEST_TIMEOUT < SD_CONNECT_TIMEOUT:
        raise ValueError("SD_REQUEST_TIMEOUT must be >= SD_CONNECT_TIMEOUT")
    
    return True


def get_output_dir() -> str:
    """Get the base output directory path."""
    return OUTPUT_DIR


if __name__ == "__main__":
    # Test configuration
    print(f"Output Directory: {OUTPUT_DIR}")
    print(f"Clipboard Poll Interval: {CLIPBOARD_POLL_INTERVAL}s")
    print(f"Max Concurrent Jobs: {MAX_CONCURRENT_JOBS}")
    print(f"SD API Base URL: {SD_API_BASE_URL}")