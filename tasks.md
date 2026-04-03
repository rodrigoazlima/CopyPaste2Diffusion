# Tasks - CopyPaste2Diffusion Project

## Project Setup

### PS-001: Project Infrastructure
**Priority:** High  
**Complexity:** Small  
**Status:** Completed  

Create project structure, requirements.txt, and configuration templates.

#### Dependencies:
- Python 3.8+
- pip for dependency management

#### Output Files:
- `requirements.txt` - Core dependencies
- `.env.example` - Configuration template
- `.gitignore` - Git ignore rules

---

## Core Modules (Python)

### CM-001: Configuration Module
**Priority:** High  
**Complexity:** Small  
**Status:** Completed  

#### File: `src/config.py`
**Purpose:** Load and validate environment configuration

#### Implementation Details:
```python
# Key Variables:
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "clipboard_images")
IMAGE_FORMAT = os.getenv("IMAGE_FORMAT", "PNG").upper()
CLIPBOARD_POLL_INTERVAL = max(0.01, float(os.getenv("CLIPBOARD_POLL_INTERVAL", "1.0")))
SD_API_BASE_URL = os.getenv("SD_API_BASE_URL", "http://127.0.0.1:7860")
```

**Functions:** `validate_config()`, `get_output_dir()`

---

### CM-002: Deduplication Store
**Priority:** High  
**Complexity:** Small  
**Status:** Completed  

#### File: `src/dedup_store.py`
**Purpose:** Thread-safe hash-based duplicate detection

#### Implementation Details:
```python
# Uses MD5 hashing from hashlib
image_hash = hashlib.md5(image_bytes).hexdigest()  # 32-char hex string

# Methods:
- compute_hash(bytes) -> str
- contains(hash) -> bool
- add(hash) -> bool (returns True if added, False if duplicate)
- get_count() -> int
```

---

### CM-003: Clipboard Monitor
**Priority:** High  
**Complexity:** Medium  
**Status:** Completed  

#### File: `src/clipboard_monitor.py`
**Purpose:** Cross-platform clipboard image extraction

#### Platform Support:
| Platform | Method | Dependencies |
|----------|--------|--------------|
| Windows (win32) | win32clipboard.CF_DIB | pywin32 |
| macOS (darwin) | osascript | System Events |
| Linux | xclip/xsel | x11 tools |

**Method:** `get_image_from_clipboard() -> PIL.Image | None`

---

### CM-004: Image Utilities
**Priority:** High  
**Complexity:** Small  
**Status:** Completed  

#### File: `src/image_utils.py`
**Purpose:** Image processing utilities

#### Implementation Details:
```python
# Resize logic (SD-compliant):
new_width = ((orig_w + 7) // 8 * 8)  # Multiple of 8
ratio = min(max_width / orig_width, max_height / orig_height)
resized = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

# Methods:
- resize_image(image, max_width=1024, max_height=1024) -> PIL.Image
- image_to_bytes(image, format="PNG") -> bytes
- bytes_to_image(bytes) -> PIL.Image | None
- save_image(image, filepath) -> bool
```

---

### CM-005: SD API Client
**Priority:** High  
**Complexity:** Medium  
**Status:** Completed  

#### File: `src/sd_api_client.py`
**Purpose:** HTTP communication with Stable Diffusion API

#### Endpoints Used:
| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/sdapi/v1/options` | GET | Health check, config retrieval |
| `/sdapi/v1/img2img` | POST | Process image via img2img |
| `/sdapi/v1/txt2img` | POST | Generate from text |

**Methods:**
- `is_available() -> bool` - Check API reachability
- `img2img(image, payload) -> PIL.Image | None`
- `txt2img(payload) -> PIL.Image | None`
- `get_samplers() -> List[str]`
- `get_models() -> List[str]`

---

### CM-006: Preset Loader
**Priority:** Medium  
**Complexity:** Small  
**Status:** Completed  

#### File: `src/preset_loader.py`
**Purpose:** JSON preset configuration loading

#### Preset Format:
```json
{
    "name": "preset_name",
    "payload_template": {
        "prompt": "...",
        "negative_prompt": "...",
        "steps": 50,
        "cfg_scale": 7.5,
        "sampler_name": "..."
    }
}
```

**Methods:**
- `get_preset(name) -> dict | None`
- `get_all_presets() -> Dict[str, dict]`
- `list_preset_names() -> List[str]`
- `get_presets_by_pattern(pattern) -> Dict[str, dict]`
- `reload()` - Re-read presets from disk

---

### CM-007: Image Processor
**Priority:** High  
**Complexity:** Medium  
**Status:** Completed  

#### File: `src/image_processor.py`
**Purpose:** Main processing pipeline orchestrator

#### Pipeline Steps:
1. Get clipboard image or file input
2. Compute MD5 hash
3. Check deduplication (skip if duplicate)
4. Save to `clipboard/{hash}.png`
5. Resize image (SD-compliant dimensions)
6. Save to `processed/` directory
7. If SD API available: call img2img with presets
8. Save enhanced outputs to `enhanced/`

**Methods:**
- `process_clipboard_image() -> Dict`
- `process_file(filepath) -> Dict`
- `scan_for_missing_enhancements() -> List[str]`
- `_apply_sd_enhancement(image_hash, image) -> List[str]`

---

### CM-008: Monitor Daemon
**Priority:** Medium  
**Complexity:** Small  
**Status:** Completed  

#### File: `src/monitor.py`
**Purpose:** Background clipboard monitoring

#### Implementation Details:
```python
# Runs in background thread with configurable interval
while self._running:
    image = monitor.get_image_from_clipboard()
    if image and not duplicate:
        queue.put(job)
    time.sleep(self.poll_interval)
```

---

### CM-009: Main CLI Entry Point
**Priority:** High  
**Complexity:** Small  
**Status:** Completed  

#### File: `src/main.py`
**Purpose:** Command-line interface

#### Commands:
| Command | Description |
|---------|-------------|
| `monitor` | Start clipboard monitoring daemon |
| `process [-f FILE]` | Process image (clipboard or file) once |
| `scan [-r]` | Scan for missing enhancements |
| `info` | Display configuration |

---

### CM-010: CLI Runner
**Priority:** Low  
**Complexity:** Small  
**Status:** Completed  

#### File: `src/runner.py`
**Purpose:** Simple wrapper to execute main.py

#### Implementation:
```python
#!/usr/bin/env python3
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))
from main import main
if __name__ == "__main__":
    sys.exit(main())
```

---

## Bootstrap Scripts

### BS-001: Windows Batch Script
**Priority:** High  
**Complexity:** Small  
**Status:** Completed  

#### File: `start.bat`
```batch
@echo off
python --version >nul 2>&1 || exit /b 1
if not exist .env copy .env.example .env
python -m pip install -q -r requirements.txt 2>nul
python -m src.main %*
```

---

### BS-002: Unix Shell Script
**Priority:** High  
**Complexity:** Small  
**Status:** Completed  

#### File: `start.sh`
```bash
#!/usr/bin/env bash
command -v python &> /dev/null || exit 1
[ ! -f .env ] && cp .env.example .env
pip install -q -r requirements.txt 2>/dev/null || true
python -m src.main "$@"
```

---

## Documentation

### DOC-001: README.md Update
**Priority:** High  
**Complexity:** Small  
**Status:** Completed  

#### Sections:
- Features overview
- Integration modes comparison table
- Installation and usage instructions
- Configuration reference (table format)
- Preset JSON format examples
- Output structure diagram

---

### DOC-002: .gitignore Update
**Priority:** Medium  
**Complexity:** Small  
**Status:** Completed  

#### Added Entries:
```
outputs/
clipboard_images/
*.cache
.env.local
```

---

## Testing Tasks (Future)

### TEST-001: Unit Tests
**Priority:** Medium  
**Complexity:** Medium  
**Status:** Not Started  

Create test file `tests/test_*.py` for each module

### TEST-002: Integration Test
**Priority:** Low  
**Complexity:** Large  
**Status:** Not Started  

End-to-end test with mock SD API

---

## Summary Statistics

| Category | Total Tasks | Completed |
|----------|-------------|-----------|
| Project Setup | 1 | 1 |
| Core Modules | 9 | 9 |
| Bootstrap Scripts | 2 | 2 |
| Documentation | 2 | 2 |
| Testing (Future) | 2 | 0 |
| **Total** | **16** | **14** |

---

*Generated on April 3, 2026*