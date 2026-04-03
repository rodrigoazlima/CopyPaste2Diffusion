"""
Deduplication store for CopyPaste2Diffusion.

Tracks processed images by their MD5 hash to avoid duplicate processing.
"""

import hashlib
from pathlib import Path
from typing import Set, Optional
import threading


class DedupStore:
    """Thread-safe deduplication store using in-memory hashing."""
    
    def __init__(self):
        self._hashes: Set[str] = set()
        self._lock = threading.Lock()
        self._processed_count: int = 0
    
    def compute_hash(self, image_bytes: bytes) -> str:
        """Compute MD5 hash of image bytes.
        
        Args:
            image_bytes: Raw image data
            
        Returns:
            32-character hexadecimal MD5 hash string
        """
        return hashlib.md5(image_bytes).hexdigest()
    
    def contains(self, image_hash: str) -> bool:
        """Check if a hash is already in the store.
        
        Args:
            image_hash: The hash to check
            
        Returns:
            True if hash exists, False otherwise
        """
        with self._lock:
            return image_hash in self._hashes
    
    def add(self, image_hash: str) -> bool:
        """Add a hash to the store.
        
        Args:
            image_hash: The hash to add
            
        Returns:
            True if added (was not present), False if already existed
        """
        with self._lock:
            if image_hash in self._hashes:
                return False
            self._hashes.add(image_hash)
            self._processed_count += 1
            return True
    
    def remove(self, image_hash: str) -> bool:
        """Remove a hash from the store.
        
        Args:
            image_hash: The hash to remove
            
        Returns:
            True if removed, False if not found
        """
        with self._lock:
            if image_hash in self._hashes:
                self._hashes.discard(image_hash)
                return True
            return False
    
    def get_count(self) -> int:
        """Get total count of unique hashes stored."""
        with self._lock:
            return len(self._hashes)
    
    def clear(self):
        """Clear all hashes from the store."""
        with self._lock:
            self._hashes.clear()
            self._processed_count = 0
    
    def get_hashes(self) -> Set[str]:
        """Get a copy of all stored hashes."""
        with self._lock:
            return self._hashes.copy()


# Global singleton instance
_dedup_store: Optional[DedupStore] = None


def get_dedup_store() -> DedupStore:
    """Get or create the global dedup store instance.
    
    Returns:
        The global DedupStore instance
    """
    global _dedup_store
    if _dedup_store is None:
        _dedup_store = DedupStore()
    return _dedup_store


if __name__ == "__main__":
    # Test the dedup store
    store = get_dedup_store()
    
    # Create test images with different content
    test_bytes_1 = b"test image 1 content"
    test_bytes_2 = b"test image 2 content"
    test_bytes_3 = b"test image 1 content"  # Same as test_bytes_1
    
    hash1 = store.compute_hash(test_bytes_1)
    hash2 = store.compute_hash(test_bytes_2)
    hash3 = store.compute_hash(test_bytes_3)
    
    print(f"Hash 1: {hash1}")
    print(f"Hash 2: {hash2}")
    print(f"Hash 3 (same as 1): {hash3}")
    
    print(f"\nStore contains hash1? {store.contains(hash1)}")
    print(f"Added hash1: {store.add(hash1)}")
    print(f"Store contains hash1? {store.contains(hash1)}")
    print(f"Added hash1 again: {store.add(hash1)}")
    print(f"Added hash2: {store.add(hash2)}")
    
    print(f"\nTotal unique hashes: {store.get_count()}")