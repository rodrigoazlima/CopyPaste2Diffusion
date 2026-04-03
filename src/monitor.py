"""
Clipboard monitoring daemon for CopyPaste2Diffusion.

Continuously monitors clipboard and processes new images.
"""

import time
import logging
import threading
from queue import Queue
from typing import Optional

logger = logging.getLogger(__name__)


class ClipboardMonitorDaemon:
    """Background daemon for continuous clipboard monitoring."""
    
    def __init__(self, poll_interval: float = 1.0):
        self.poll_interval = max(0.01, poll_interval)
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._job_queue: Queue = Queue(maxsize=100)
        
        # Initialize components
        from config import OUTPUT_DIR_CLIPBOARD
        from clipboard_monitor import get_clipboard_monitor
        from dedup_store import get_dedup_store
        
        self.monitor = get_clipboard_monitor()
        self.dedup_store = get_dedup_store()
        self.clipboard_dir = OUTPUT_DIR_CLIPBOARD
    
    def _poll_clipboard(self) -> None:
        """Poll clipboard and queue new images for processing."""
        while self._running:
            try:
                # Check if clipboard contains an image
                image = self.monitor.get_image_from_clipboard()
                
                if image:
                    from io import BytesIO
                    
                    buffer = BytesIO()
                    image.save(buffer, format="PNG")
                    image_bytes = buffer.getvalue()
                    
                    # Compute hash for deduplication
                    image_hash = self.dedup_store.compute_hash(image_bytes)
                    
                    if not self.dedup_store.contains(image_hash):
                        # Queue the job for processing
                        job = {
                            "type": "clipboard",
                            "hash": image_hash,
                            "image_bytes": image_bytes
                        }
                        self._job_queue.put(job, block=False)
                        
                        logger.debug(f"Queued clipboard image: {image_hash}")
                    else:
                        logger.debug(f"Duplicate image skipped: {image_hash}")
                
                # Wait before next poll
                time.sleep(self.poll_interval)
                
            except Exception as e:
                logger.error(f"Error in clipboard polling: {e}")
                time.sleep(self.poll_interval)  # Avoid tight error loop
    
    def _process_job(self, job: dict) -> None:
        """Process a single job.
        
        Args:
            job: Job dict from queue
        """
        try:
            from image_utils import save_image
            
            image_hash = job["hash"]
            image_bytes = job["image_bytes"]
            
            # Save to clipboard directory
            import os
            clipboard_path = os.path.join(self.clipboard_dir, f"{image_hash}.png")
            save_image(job.get("image"), clipboard_path)
            
            # Add to dedup store
            self.dedup_store.add(image_hash)
            
            logger.info(f"Saved clipboard image: {clipboard_path}")
            
        except Exception as e:
            logger.error(f"Error processing job: {e}")
    
    def start(self) -> None:
        """Start the monitoring daemon."""
        if self._running:
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._poll_clipboard, daemon=True)
        self._thread.start()
        
        logger.info("Clipboard monitor daemon started")
    
    def stop(self) -> None:
        """Stop the monitoring daemon."""
        self._running = False
        
        if self._thread:
            self._thread.join(timeout=5.0)
        
        logger.info("Clipboard monitor daemon stopped")
    
    def get_pending_jobs(self) -> int:
        """Get count of pending jobs in queue.
        
        Returns:
            Number of jobs waiting in queue
        """
        return self._job_queue.qsize()


def run_monitor(poll_interval: float = 1.0, duration: Optional[float] = None) -> None:
    """Run the clipboard monitor for a specified duration.
    
    Args:
        poll_interval: Seconds between clipboard checks
        duration: How long to run (None = infinite)
    """
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )
    
    daemon = ClipboardMonitorDaemon(poll_interval=poll_interval)
    
    try:
        daemon.start()
        
        if duration:
            logger.info(f"Monitoring for {duration} seconds...")
            time.sleep(duration)
            daemon.stop()
        else:
            logger.info("Monitoring indefinitely (Ctrl+C to stop)...")
            while True:
                time.sleep(1)
                
    except KeyboardInterrupt:
        logger.info("Received interrupt, shutting down...")
        daemon.stop()


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Clipboard monitor daemon")
    parser.add_argument(
        "--interval", "-i",
        type=float,
        default=1.0,
        help="Poll interval in seconds (default: 1.0)"
    )
    parser.add_argument(
        "--duration", "-d",
        type=float,
        default=None,
        help="Run duration in seconds (default: infinite)"
    )
    
    args = parser.parse_args()
    
    run_monitor(poll_interval=args.interval, duration=args.duration)