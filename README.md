# CopyPaste2Diffusion

Clipboard image to Stable Diffusion in one paste. Instantly send screenshots, photos or copied images from your clipboard directly to any Stable Diffusion API. Fast, minimal, zero hassle.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)

---

## Features

- **Real-time Clipboard Monitoring** - Continuously monitors clipboard for new images
- **Hash-based Deduplication** - MD5 hash prevents duplicate processing
- **Smart Image Resizing** - Maintains aspect ratio, SD-compliant dimensions (multiples of 8)
- **Stable Diffusion Enhancement** - Optional img2img enhancement with preset support
- **Flexible Input Sources** - Clipboard, local files, or URLs
- **Dynamic Preset Reloading** - Update SD presets at runtime without restart

---

## Integration Modes

| Mode | Description | Best For |
|------|-------------|----------|
| **External API** | Standalone Python process via HTTP REST API | Users without SD installation |
| **Native Plugin** | Extension inside SD's interpreter | Direct UI integration, zero latency |

> 📚 See [Integration Guide](doc/stablediffusion-integration-native-library-mode.md) for plugin mode details

---

## Quick Start (External API Mode)

### Prerequisites

- Python 3.8 or higher
- Stable Diffusion Forge/WEBUI running (optional - without it, works as image processor only)

### Installation

```bash
# Clone the repository
git clone https://github.com/rodrigoazlima/CopyPaste2Diffusion.git
cd CopyPaste2Diffusion

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# or: .venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
```

### Configuration

Copy `.env.example` to `.env` and customize:

```bash
cp .env.example .env
# Edit .env with your preferences
```

Key settings:
- `OUTPUT_DIR=clipboard_images/` - Base output directory
- `SD_API_BASE_URL=http://127.0.0.1:7860` - SD API endpoint (optional)
- `CLIPBOARD_POLL_INTERVAL=1.0` - Seconds between clipboard checks

### Usage

```bash
# Start clipboard monitoring daemon
python src/runner.py monitor

# Process current clipboard image once
python src/runner.py process

# Process a file
python src/runner.py process -f /path/to/image.png

# Scan for missing enhancements
python src/runner.py scan

# Show configuration info
python src/runner.py info
```

---

## Project Structure

```
CopyPaste2Diffusion/
├── src/
│   ├── main.py              # CLI entry point
│   ├── runner.py            # Simple runner script
│   ├── config.py            # Configuration parsing
│   ├── clipboard_monitor.py # Platform-specific clipboard monitoring
│   ├── dedup_store.py       # Hash-based deduplication
│   ├── image_utils.py       # Image processing utilities
│   ├── sd_api_client.py     # Stable Diffusion API client
│   ├── preset_loader.py     # Preset configuration loader
│   └── image_processor.py   # Main processing pipeline
├── outputs/                 # Default output directory (ignored by git)
│   ├── clipboard/           # Raw images from clipboard
│   ├── processed/           # Resized and original versions
│   ├── enhanced/            # SD-enhanced outputs
│   └── .preset/             # JSON preset configurations
├── doc/
├── requirements.txt
└── .env.example
```

---

## Preset Configuration

Presets are stored in `outputs/.preset/` as JSON files:

```json
{
    "name": "high_quality",
    "payload_template": {
        "prompt": "masterpiece, best quality, highres, 8k",
        "negative_prompt": "low quality, worst quality, normal quality, lowres, blurry, grainy",
        "steps": 50,
        "cfg_scale": 7.5,
        "sampler_name": "DPM++ 2M Karras"
    }
}
```

**Active presets**: Set via `SD_PRESET_NAMES=high_quality` or `SD_PRESET_NAMES=ALL`

---

## Output Structure

All outputs are stored within the `OUTPUT_DIR` directory:

```
clipboard_images/
├── clipboard/           # Raw images with hash-based naming
│   └── {hash}.png
├── processed/           # After resize processing
│   ├── {hash}_original.png
│   └── {hash}_processed.png
└── enhanced/            # SD-enhanced versions
    ├── {hash}_enhanced_preset1.png
    └── {hash}_enhanced_preset2.png
```

---

## Configuration Reference

| Variable | Type | Default | Description |
|---------|------|---------|-------------|
| `OUTPUT_DIR` | string | `clipboard_images/` | Base output directory |
| `IMAGE_FORMAT` | string | `PNG` | Output format (PNG, JPEG, WEBP) |
| `CLIPBOARD_POLL_INTERVAL` | float | `1.0` | Clipboard check interval (min: 0.01s) |
| `CHECK_MISSING_ENHANCED` | boolean | `false` | Enable missing enhancement scanning |
| `CHECK_INTERVAL` | float | `60.0` | Scan interval in seconds |
| `MAX_CONCURRENT_JOBS` | int | `10` | Maximum parallel jobs |
| `JOB_TIMEOUT_SECONDS` | float | `600.0` | Job timeout per operation |
| `SD_API_BASE_URL` | string | `http://127.0.0.1:7860` | Stable Diffusion API URL |
| `SD_CONNECT_TIMEOUT` | float | `360.0` | Connection timeout |
| `SD_REQUEST_TIMEOUT` | float | `600.0` | Request timeout for long generations |
| `SD_PRESET_NAMES` | string | `"high_quality"` | Preset names or `ALL` |

---

## Development

### Running Tests

```bash
# Test individual modules
python -m src.config
python -m src.dedup_store
python -m src.image_utils
```

### Requirements

- Python 3.8+
- PIL/Pillow >= 10.0.0
- requests >= 2.31.0
- python-dotenv >= 1.0.0
- watchdog >= 2.0.0 (for preset hot reload)

Windows users also need: `pywin32`

---

## License

MIT License - see [LICENSE](LICENSE) for details.

---

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

---

## Acknowledgments

- Built for use with [AUTOMATIC1111 WebUI](https://github.com/AUTOMATIC1111/stable-diffusion-webui) and [SD Forge](https://github.com/lllyasviel/stability-ai)

---

_This project provides an intelligent clipboard-to-Stable-Diffusion pipeline with hash-based deduplication, smart resizing, and optional AI enhancement._