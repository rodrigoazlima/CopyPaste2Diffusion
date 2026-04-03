#!/usr/bin/env python3
"""
Simple CLI runner for CopyPaste2Diffusion.

Usage:
    python runner.py [command] [options]

Commands:
    monitor     Start clipboard monitoring daemon
    process     Process clipboard or file image once
    scan        Scan for missing enhancements
    info        Show configuration info

Examples:
    python runner.py monitor      # Start clipboard monitoring
    python runner.py process      # Process current clipboard image
    python runner.py process -f /path/to/image.png
    python runner.py scan         # Check for missing enhancements
"""

import sys
import os

# Add src directory to Python path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from main import main

if __name__ == "__main__":
    sys.exit(main())