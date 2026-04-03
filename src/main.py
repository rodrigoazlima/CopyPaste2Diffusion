"""
Main entry point for CopyPaste2Diffusion.

Provides command-line interface for running the clipboard monitor and processor.
"""

import argparse
import logging
import sys

from config import (
    OUTPUT_DIR,
    CLIPBOARD_POLL_INTERVAL,
    IMAGE_FORMAT,
    MAX_CONCURRENT_JOBS,
    SD_API_BASE_URL
)


def setup_logging(level: str = "INFO") -> None:
    """Configure logging format and level.
    
    Args:
        level: Logging level string (DEBUG, INFO, WARNING, ERROR)
    """
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )


def cmd_monitor(args) -> int:
    """Run the clipboard monitoring daemon.
    
    Args:
        args: Parsed command line arguments
        
    Returns:
        Exit code (0 for success, non-zero for error)
    """
    from monitor import ClipboardMonitorDaemon
    
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )
    
    daemon = ClipboardMonitorDaemon(poll_interval=args.interval)
    
    try:
        daemon.start()
        print(f"Clipboard monitoring started (interval: {args.interval}s)")
        print(f"Output directory: {OUTPUT_DIR}")
        print("Press Ctrl+C to stop")
        
        # Keep running until interrupted
        while True:
            pending = daemon.get_pending_jobs()
            if pending > 0:
                logging.info(f"Pending jobs: {pending}")
            daemon.stop()
            return 0
            
    except KeyboardInterrupt:
        print("\nShutting down...")
        daemon.stop()
        return 0
    except Exception as e:
        logging.error(f"Fatal error: {e}")
        return 1


def cmd_process(args) -> int:
    """Process clipboard or file image once.
    
    Args:
        args: Parsed command line arguments
        
    Returns:
        Exit code (0 for success, non-zero for error)
    """
    from image_processor import ImageProcessor
    
    try:
        processor = ImageProcessor()
        
        if args.file:
            result = processor.process_file(args.file)
        else:
            result = processor.process_clipboard_image()
        
        # Print result summary
        print(f"Status: {result.get('status', 'unknown')}")
        
        if result.get("status") == "skipped":
            print(result.get("message", ""))
        elif result.get("status") == "success":
            print(f"Hash: {result.get('hash', '')}")
            print(f"Clipboard: {result.get('clipboard_path', '')}")
            print(f"Original: {result.get('original_path', '')}")
            print(f"Processed: {result.get('processed_path', '')}")
            
            enhanced = result.get("enhanced_paths", [])
            if enhanced:
                print(f"Enhanced ({len(enhanced)} files):")
                for path in enhanced:
                    print(f"  - {path}")
        
        return 0
        
    except Exception as e:
        logging.error(f"Processing error: {e}")
        return 1


def cmd_scan(args) -> int:
    """Scan for missing enhancements.
    
    Args:
        args: Parsed command line arguments
        
    Returns:
        Exit code (0 for success, non-zero for error)
    """
    from image_processor import ImageProcessor
    
    try:
        processor = ImageProcessor()
        
        missing = processor.scan_for_missing_enhancements()
        
        if not missing:
            print("No missing enhancements found.")
        else:
            print(f"Found {len(missing)} images missing enhancements:")
            for hash_val in missing:
                print(f"  - {hash_val}")
            
            # Re-process missing
            if args.reprocess:
                print("\nRe-processing...")
                for hash_val in missing:
                    clipboard_path = f"{processor.clipboard_dir}/{hash_val}.png"
                    result = processor.process_file(clipboard_path)
                    print(f"  {hash_val}: {result.get('status', 'error')}")
        
        return 0
        
    except Exception as e:
        logging.error(f"Scan error: {e}")
        return 1


def cmd_info(args) -> int:
    """Display configuration and system info.
    
    Args:
        args: Parsed command line arguments (unused)
        
    Returns:
        Exit code
    """
    print("CopyPaste2Diffusion Configuration:")
    print(f"  Output Directory: {OUTPUT_DIR}")
    print(f"  Image Format: {IMAGE_FORMAT}")
    print(f"  Clipboard Poll Interval: {CLIPBOARD_POLL_INTERVAL}s")
    print(f"  Max Concurrent Jobs: {MAX_CONCURRENT_JOBS}")
    print(f"  SD API URL: {SD_API_BASE_URL}")
    
    return 0


def main() -> int:
    """Main entry point.
    
    Returns:
        Exit code (0 for success, non-zero for error)
    """
    parser = argparse.ArgumentParser(
        description="CopyPaste2Diffusion - Clipboard to Stable Diffusion processor",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m src.main monitor      # Start clipboard monitoring daemon
  python -m src.main process      # Process current clipboard image once
  python -m src.main process -f /path/to/image.png  # Process a file
  python -m src.main scan         # Scan for missing enhancements
  python -m src.main info         # Show configuration
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Monitor command
    monitor_parser = subparsers.add_parser("monitor", help="Start clipboard monitoring daemon")
    monitor_parser.add_argument(
        "--interval", "-i",
        type=float,
        default=None,
        help="Poll interval in seconds"
    )
    monitor_parser.set_defaults(func=cmd_monitor)
    
    # Process command
    process_parser = subparsers.add_parser("process", help="Process clipboard or file image")
    process_parser.add_argument(
        "--file", "-f",
        type=str,
        default=None,
        help="Path to image file (if not specified, uses clipboard)"
    )
    process_parser.set_defaults(func=cmd_process)
    
    # Scan command
    scan_parser = subparsers.add_parser("scan", help="Scan for missing enhancements")
    scan_parser.add_argument(
        "--reprocess", "-r",
        action="store_true",
        help="Re-process missing images"
    )
    scan_parser.set_defaults(func=cmd_scan)
    
    # Info command
    info_parser = subparsers.add_parser("info", help="Show configuration info")
    info_parser.set_defaults(func=cmd_info)
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 0
    
    setup_logging("INFO")
    
    try:
        return args.func(args)
    except Exception as e:
        logging.error(f"Fatal error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())