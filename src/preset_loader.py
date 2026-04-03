"""
Preset loader module for CopyPaste2Diffusion.

Handles loading and watching of SD preset configuration files.
"""

import json
import os
from pathlib import Path
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class PresetLoader:
    """Loader for Stable Diffusion preset configurations."""
    
    def __init__(self, presets_dir: str):
        self.presets_dir = Path(presets_dir)
        self._presets: Dict[str, dict] = {}
        self._load_presets()
    
    def _load_presets(self) -> None:
        """Load all presets from the presets directory."""
        if not self.presets_dir.exists():
            logger.warning(f"Presets directory does not exist: {self.presets_dir}")
            return
        
        for preset_file in self.presets_dir.glob("*.json"):
            try:
                with open(preset_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    
                if self._validate_preset(data):
                    name = data.get("name", preset_file.stem)
                    self._presets[name] = data
                    
                    logger.debug(f"Loaded preset: {name} from {preset_file}")
            except (json.JSONDecodeError, IOError) as e:
                logger.error(f"Failed to load preset {preset_file}: {e}")
    
    def _validate_preset(self, data: dict) -> bool:
        """Validate preset structure.
        
        Args:
            data: Preset data from JSON
            
        Returns:
            True if valid, False otherwise
        """
        required_fields = ["payload_template"]
        payload_required = ["prompt", "negative_prompt", "steps", "cfg_scale", "sampler_name"]
        
        if not isinstance(data, dict):
            return False
        
        for field in required_fields:
            if field not in data:
                logger.warning(f"Missing required field '{field}' in preset")
                return False
        
        payload = data.get("payload_template", {})
        for field in payload_required:
            if field not in payload:
                logger.warning(f"Missing required payload field '{field}' in preset")
                return False
        
        return True
    
    def reload(self) -> None:
        """Reload presets from disk."""
        self._presets.clear()
        self._load_presets()
    
    def get_preset(self, name: str) -> Optional[dict]:
        """Get a specific preset by name.
        
        Args:
            name: Preset name
            
        Returns:
            Preset data dict or None if not found
        """
        return self._presets.get(name)
    
    def get_all_presets(self) -> Dict[str, dict]:
        """Get all loaded presets.
        
        Returns:
            Dictionary of preset name to preset data
        """
        return self._presets.copy()
    
    def list_preset_names(self) -> List[str]:
        """Get list of available preset names.
        
        Returns:
            List of preset names
        """
        return list(self._presets.keys())
    
    def get_presets_by_pattern(self, pattern: str) -> Dict[str, dict]:
        """Get presets matching a comma-separated pattern.
        
        Args:
            pattern: Comma-separated preset names or "ALL"
            
        Returns:
            Dictionary of matching presets
        """
        if pattern.upper() == "ALL":
            return self.get_all_presets()
        
        names = [n.strip() for n in pattern.split(",")]
        return {name: self._presets[name] for name in names if name in self._presets}


# Global instance
_preset_loader: Optional[PresetLoader] = None


def get_preset_loader(presets_dir: Optional[str] = None) -> PresetLoader:
    """Get or create the global preset loader instance.
    
    Args:
        presets_dir: Path to presets directory (uses config if not provided)
        
    Returns:
        The PresetLoader instance
    """
    global _preset_loader
    
    if _preset_loader is not None:
        return _preset_loader
    
    # Use provided dir or default from config
    if presets_dir is None:
        from config import OUTPUT_DIR_PRESET
        presets_dir = OUTPUT_DIR_PRESET
    
    _preset_loader = PresetLoader(presets_dir)
    return _preset_loader


def get_default_preset() -> dict:
    """Get the default high_quality preset configuration.
    
    Returns:
        Default preset payload template
    """
    return {
        "prompt": "masterpiece, best quality, highres, 8k",
        "negative_prompt": "low quality, worst quality, normal quality, lowres, blurry, grainy",
        "steps": 50,
        "cfg_scale": 7.5,
        "sampler_name": "DPM++ 2M Karras"
    }


def create_default_preset_file(presets_dir: str) -> None:
    """Create default preset file if it doesn't exist.
    
    Args:
        presets_dir: Path to presets directory
    """
    presets_path = Path(presets_dir)
    presets_path.mkdir(parents=True, exist_ok=True)
    
    default_preset_file = presets_path / "high_quality.json"
    
    if not default_preset_file.exists():
        preset_data = {
            "name": "high_quality",
            "payload_template": get_default_preset()
        }
        
        with open(default_preset_file, "w", encoding="utf-8") as f:
            json.dump(preset_data, f, indent=2)
        
        logger.info(f"Created default preset file: {default_preset_file}")


if __name__ == "__main__":
    import os
    from config import OUTPUT_DIR_PRESET
    
    logging.basicConfig(level=logging.INFO)
    
    # Create default preset if needed
    create_default_preset_file(OUTPUT_DIR_PRESET)
    
    loader = get_preset_loader()
    
    print(f"Presets directory: {loader.presets_dir}")
    print(f"Loaded presets: {loader.list_preset_names()}")
    
    for name, preset in loader.get_all_presets().items():
        print(f"\n{name}:")
        print(json.dumps(preset, indent=2))