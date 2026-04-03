"""
Stable Diffusion API client for CopyPaste2Diffusion.

Handles HTTP communication with SD API for image generation and enhancement.
"""

import requests
import logging
from pathlib import Path
from typing import Dict, Optional, List
from PIL import Image

logger = logging.getLogger(__name__)


class StableDiffusionClient:
    """Client for interacting with Stable Diffusion API."""
    
    def __init__(self, base_url: str = "http://127.0.0.1:7860", 
                 connect_timeout: float = 360.0,
                 request_timeout: float = 600.0):
        self.base_url = base_url.rstrip("/")
        self.connect_timeout = connect_timeout
        self.request_timeout = request_timeout
    
    def is_available(self) -> bool:
        """Check if SD API is reachable.
        
        Returns:
            True if API responds successfully, False otherwise
        """
        try:
            response = requests.get(
                f"{self.base_url}/sdapi/v1/options",
                timeout=self.connect_timeout
            )
            return response.status_code == 200
        except (requests.exceptions.ConnectionError, 
                requests.exceptions.Timeout):
            logger.warning("Stable Diffusion API not available")
            return False
    
    def img2img(self, init_image: Image.Image, payload: Dict) -> Optional[Image.Image]:
        """Send image to SD for processing via img2img endpoint.
        
        Args:
            init_image: Source PIL Image
            payload: Generation parameters dict
            
        Returns:
            Processed PIL Image or None if request failed
        """
        try:
            # Convert PIL Image to base64 for API
            import base64
            from io import BytesIO
            
            buffer = BytesIO()
            init_image.save(buffer, format="PNG")
            image_b64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
            
            # Build request payload
            sd_payload = {
                "init_images": [image_b64],
                **payload
            }
            
            response = requests.post(
                f"{self.base_url}/sdapi/v1/img2img",
                json=sd_payload,
                timeout=self.request_timeout
            )
            
            if response.status_code == 200:
                result = response.json()
                
                # Extract first image from results
                if "images" in result and len(result["images"]) > 0:
                    img_b64 = result["images"][0]
                    img_data = base64.b64decode(img_b64)
                    return Image.open(BytesIO(img_data))
            
            logger.error(f"SD API returned status {response.status_code}")
            return None
            
        except requests.exceptions.Timeout:
            logger.error("SD API request timeout")
            return None
        except Exception as e:
            logger.error(f"SD API error: {e}")
            return None
    
    def txt2img(self, payload: Dict) -> Optional[Image.Image]:
        """Generate new image from text via SD API.
        
        Args:
            payload: Generation parameters dict
            
        Returns:
            Generated PIL Image or None if request failed
        """
        try:
            response = requests.post(
                f"{self.base_url}/sdapi/v1/txt2img",
                json=payload,
                timeout=self.request_timeout
            )
            
            if response.status_code == 200:
                result = response.json()
                
                if "images" in result and len(result["images"]) > 0:
                    import base64
                    from io import BytesIO
                    
                    img_b64 = result["images"][0]
                    img_data = base64.b64decode(img_b64)
                    return Image.open(BytesIO(img_data))
            
            logger.error(f"SD API txt2img returned status {response.status_code}")
            return None
            
        except requests.exceptions.Timeout:
            logger.error("SD API request timeout")
            return None
        except Exception as e:
            logger.error(f"SD API txt2img error: {e}")
            return None
    
    def get_sd_options(self) -> Dict:
        """Get current SD options/configuration.
        
        Returns:
            Options dictionary or empty dict on failure
        """
        try:
            response = requests.get(
                f"{self.base_url}/sdapi/v1/options",
                timeout=self.connect_timeout
            )
            
            if response.status_code == 200:
                return response.json()
            
            return {}
        except Exception as e:
            logger.error(f"Failed to get SD options: {e}")
            return {}
    
    def get_samplers(self) -> List[str]:
        """Get list of available samplers.
        
        Returns:
            List of sampler names
        """
        try:
            response = requests.get(
                f"{self.base_url}/sdapi/v1/samplers",
                timeout=self.connect_timeout
            )
            
            if response.status_code == 200:
                data = response.json()
                return [s.get("name", "") for s in data if isinstance(s, dict)]
            
            return []
        except Exception as e:
            logger.error(f"Failed to get samplers: {e}")
            return []
    
    def get_models(self) -> List[str]:
        """Get list of available models.
        
        Returns:
            List of model titles
        """
        try:
            response = requests.get(
                f"{self.base_url}/sdapi/v1/sd-models",
                timeout=self.connect_timeout
            )
            
            if response.status_code == 200:
                data = response.json()
                return [m.get("title", "") for m in data if isinstance(m, dict)]
            
            return []
        except Exception as e:
            logger.error(f"Failed to get models: {e}")
            return []


# Global client instance
_sd_client: Optional[StableDiffusionClient] = None


def get_sd_client() -> StableDiffusionClient | None:
    """Get or create the global SD client instance.
    
    Returns:
        SD client if API available, None otherwise
    """
    global _sd_client
    
    # If already initialized, return existing client
    if _sd_client is not None:
        if not _sd_client.is_available():
            logger.warning("SD API no longer reachable, resetting client")
            _sd_client = None
        return _sd_client
    
    # Create new client
    from config import SD_API_BASE_URL, SD_CONNECT_TIMEOUT, SD_REQUEST_TIMEOUT
    
    client = StableDiffusionClient(
        base_url=SD_API_BASE_URL,
        connect_timeout=SD_CONNECT_TIMEOUT,
        request_timeout=SD_REQUEST_TIMEOUT
    )
    
    if not client.is_available():
        logger.warning(f"SD API at {SD_API_BASE_URL} not reachable")
        return None
    
    _sd_client = client
    return client


if __name__ == "__main__":
    import os
    os.environ["SD_API_BASE_URL"] = "http://127.0.0.1:7860"
    
    client = get_sd_client()
    
    if client:
        print(f"SD API available at {client.base_url}")
        print(f"Samplers: {client.get_samplers()[:5]}...")
    else:
        print("SD API not available - running in resize-only mode")