"""
Image processor module for CopyPaste2Diffusion.

Handles the core image processing pipeline: deduplication, resizing, and SD enhancement.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from PIL import Image

logger = logging.getLogger(__name__)


class ImageProcessor:
    """Main processor for clipboard images."""
    
    def __init__(self):
        from config import (
            OUTPUT_DIR_CLIPBOARD, OUTPUT_DIR_PROCESSED, OUTPUT_DIR_ENHANCED,
            IMAGE_FORMAT, MAX_CONCURRENT_JOBS
        )
        
        self.clipboard_dir = Path(OUTPUT_DIR_CLIPBOARD)
        self.processed_dir = Path(OUTPUT_DIR_PROCESSED)
        self.enhanced_dir = Path(OUTPUT_DIR_ENHANCED)
        self.image_format = IMAGE_FORMAT
        self.max_workers = MAX_CONCURRENT_JOBS
        
        # Initialize components
        from dedup_store import get_dedup_store
        from sd_api_client import get_sd_client
        from preset_loader import get_preset_loader, create_default_preset_file
        
        self.dedup_store = get_dedup_store()
        self.sd_client = get_sd_client()
        self.preset_loader = get_preset_loader()
        
        # Create default preset if needed
        create_default_preset_file(str(self.preset_loader.presets_dir))
    
    def process_clipboard_image(self) -> Dict:
        """Process a single clipboard image.
        
        Returns:
            Result dict with processing status and output paths
        """
        from clipboard_monitor import get_clipboard_monitor
        from image_utils import resize_image, save_image
        
        monitor = get_clipboard_monitor()
        image = monitor.get_image_from_clipboard()
        
        if not image:
            return {"status": "error", "message": "No image found in clipboard"}
        
        # Convert to bytes for hashing and storage
        from io import BytesIO
        buffer = BytesIO()
        image.save(buffer, format=self.image_format)
        image_bytes = buffer.getvalue()
        
        # Compute hash
        image_hash = self.dedup_store.compute_hash(image_bytes)
        
        # Check deduplication
        if self.dedup_store.contains(image_hash):
            return {
                "status": "skipped",
                "message": f"Image already processed (hash: {image_hash})"
            }
        
        # Save to clipboard directory
        clipboard_path = self.clipboard_dir / f"{image_hash}.png"
        save_image(image, str(clipboard_path))
        
        # Add to dedup store
        self.dedup_store.add(image_hash)
        
        # Resize image
        resized = resize_image(image)
        
        # Save processed versions
        original_path = self.processed_dir / f"{image_hash}_original.png"
        processed_path = self.processed_dir / f"{image_hash}_processed.png"
        
        save_image(image, str(original_path))
        save_image(resized, str(processed_path))
        
        result = {
            "status": "success",
            "hash": image_hash,
            "clipboard_path": str(clipboard_path),
            "original_path": str(original_path),
            "processed_path": str(processed_path)
        }
        
        # Apply SD enhancement if API available
        enhanced_paths = self._apply_sd_enhancement(image_hash, resized)
        if enhanced_paths:
            result["enhanced_paths"] = enhanced_paths
        
        return result
    
    def _apply_sd_enhancement(self, image_hash: str, image: Image.Image) -> List[str]:
        """Apply SD enhancement to an image.
        
        Args:
            image_hash: Hash of the source image
            image: PIL Image to enhance
            
        Returns:
            List of paths to enhanced images
        """
        if not self.sd_client or not self.sd_client.is_available():
            logger.info("SD API not available, skipping enhancement")
            return []
        
        from config import SD_PRESET_NAMES
        
        # Get active presets
        presets = self.preset_loader.get_presets_by_pattern(SD_PRESET_NAMES)
        
        enhanced_paths = []
        
        for preset_name, preset_data in presets.items():
            try:
                payload_template = preset_data.get("payload_template", {})
                
                # Build SD payload with the resized image
                payload = {
                    "prompt": payload_template.get("prompt", ""),
                    "negative_prompt": payload_template.get("negative_prompt", ""),
                    "steps": payload_template.get("steps", 50),
                    "cfg_scale": payload_template.get("cfg_scale", 7.5),
                    "sampler_name": payload_template.get("sampler_name", "DPM++ 2M Karras"),
                    "width": image.width,
                    "height": image.height
                }
                
                # Call SD API
                enhanced_image = self.sd_client.img2img(image, payload)
                
                if enhanced_image:
                    output_path = self.enhanced_dir / f"{image_hash}_enhanced_{preset_name}.png"
                    save_image(enhanced_image, str(output_path))
                    enhanced_paths.append(str(output_path))
                    logger.info(f"Enhanced image saved: {output_path}")
                    
            except Exception as e:
                logger.error(f"Failed to enhance with preset '{preset_name}': {e}")
        
        return enhanced_paths
    
    def process_file(self, filepath: str) -> Dict:
        """Process a single file.
        
        Args:
            filepath: Path to the image file
            
        Returns:
            Result dict with processing status
        """
        from image_utils import bytes_to_image
        
        try:
            # Read and convert image
            with open(filepath, "rb") as f:
                image_bytes = f.read()
            
            image = bytes_to_image(image_bytes)
            if not image:
                return {"status": "error", "message": "Invalid image file"}
            
            # Compute hash
            image_hash = self.dedup_store.compute_hash(image_bytes)
            
            # Check deduplication
            if self.dedup_store.contains(image_hash):
                return {
                    "status": "skipped",
                    "message": f"Image already processed (hash: {image_hash})"
                }
            
            # Save to clipboard directory
            clipboard_path = self.clipboard_dir / f"{image_hash}.png"
            save_image(image, str(clipboard_path))
            
            # Add to dedup store
            self.dedup_store.add(image_hash)
            
            # Resize image
            resized = image
            
            # Save processed versions
            original_path = self.processed_dir / f"{image_hash}_original.png"
            processed_path = self.processed_dir / f"{image_hash}_processed.png"
            
            save_image(image, str(original_path))
            save_image(resized, str(processed_path))
            
            result = {
                "status": "success",
                "hash": image_hash,
                "clipboard_path": str(clipboard_path),
                "original_path": str(original_path),
                "processed_path": str(processed_path)
            }
            
            # Apply SD enhancement
            enhanced_paths = self._apply_sd_enhancement(image_hash, resized)
            if enhanced_paths:
                result["enhanced_paths"] = enhanced_paths
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to process file {filepath}: {e}")
            return {"status": "error", "message": str(e)}
    
    def scan_for_missing_enhancements(self) -> List[str]:
        """Scan clipboard images for missing enhanced outputs.
        
        Returns:
            List of image hashes that need re-processing
        """
        missing = []
        
        if not self.clipboard_dir.exists():
            return missing
        
        # Get all preset names
        presets = self.preset_loader.list_preset_names()
        
        for image_file in self.clipboard_dir.glob("*.png"):
            try:
                image_hash = image_file.stem  # filename without extension
                
                # Check if all enhanced outputs exist
                needs_enhancement = False
                
                for preset_name in presets:
                    enhanced_path = self.enhanced_dir / f"{image_hash}_enhanced_{preset_name}.png"
                    if not enhanced_path.exists():
                        needs_enhancement = True
                        break
                
                if needs_enhancement:
                    missing.append(image_hash)
                    
            except Exception as e:
                logger.error(f"Error scanning {image_file}: {e}")
        
        return missing


def process_single_clipboard() -> Dict:
    """Convenience function to process a single clipboard image.
    
    Returns:
        Result dict from processing
    """
    processor = ImageProcessor()
    return processor.process_clipboard_image()


if __name__ == "__main__":
    import os
    
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )
    
    # Test the processor
    processor = ImageProcessor()
    
    print("Testing clipboard processing...")
    result = process_single_clipboard()
    print(f"Result: {result}")