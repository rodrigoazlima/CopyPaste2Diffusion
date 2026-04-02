# Use Case Documentation - Native Plugin Mode

**Project:** copypaste2stablediffusion  
**Version:** 1.0  
**Last Updated:** April 4, 2026
**Mode:** Stable Diffusion Native Library (Extension) Integration

---

## Table of Contents

1. [Overview](#overview)  
2. [Architecture](#architecture)  
3. [Integration Points](#integration-points)  
4. [Plugin Module Structure](#plugin-module-structure)  
5. [Primary Use Cases](#primary-use-cases)  
6. [Configuration Constraints](#configuration-constraints)  
7. [Processing Rules](#processing-rules)  
8. [Error Handling & Recovery](#error-handling--recovery)

---

## Overview

The **copypaste2stablediffusion plugin** embeds image processing functionality directly into Stable Diffusion's execution stack as a native extension (script). Unlike the external API mode, this version:

- Runs inside the same process as AUTOMATIC1111 WebUI or SD Forge
- Uses internal Python hooks instead of HTTP API calls
- Maintains full compatibility with existing extensions, presets, and workflows
- Provides zero-latency access to generation pipeline internals

### Key Principles

| Principle | Description |
|-----------|-------------|
| **No External Calls** | All processing uses SD's internal APIs (`scripts.Script`, `process_images()`) |
| **Pipeline Integration** | Works as both preprocessor (input hook) and postprocessor (enhancer) |
| **State Respect** | Preserves user's current settings: seeds, prompts, CFG, samplers, VAEs |
| **Zero Overhead** | No serialization, no network latency, in-process execution |

---

## Architecture

```
    ┌──────────────────────┐
    │  Stable Diffusion    │
    │   Execution Stack    │
    ├──────────────────────┤
    │                      │
    │  User Action         │
    │  (Clipboard Paste /  │
    │   Run Button Click)  │
    └────────┬─────────────┘
             ▼
    ┌──────────────────────┐
    │  Plugin Entry Point  │
    │ copypaste2sd.py      │
    │ - scripts.Script     │
    │ - pre/ post hooks    │
    └────────┬─────────────┘
             ▼
    ┌──────────────────────┐
    │   Processing Layer   │
    │                      │
    │  • Dedup Store       │
    │  • Image Utils       │
    │  • Preset Loader     │
    └────────┬─────────────┘
             ▼
    ┌──────────────────────┐
    │   SD Pipeline Hook   │
    │                      │
    │  • img2img wrapper   │
    │  • Processed.images  │
    │  • save_image hook   │
    └────────┬─────────────┘
             ▼
    ┌──────────────────────┐
    │     Output Layer     │
    │                      │
    │ clipboard/           │
    │ processed/           │
    │ enhanced/            │
    └──────────────────────┘
```

### Integration Architecture Comparison

| Aspect | API Mode | Plugin Mode |
|--------|----------|-------------|
| **Execution** | External Python process | In-Process (SD's interpreter) |
| **Communication** | HTTP REST API | Internal function calls |
| **Latency** | Network round-trips | Zero latency |
| **Dependencies** | `requests` library | SD's existing deps (PIL, numpy) |
| **Configuration** | Environment variables | SD Settings tab / `.preset/` files |

---

## Integration Points

The plugin operates at **two key layers** of the SD execution stack:

### 1. Preprocess / Input Hook

Responsible for intercepting input images before they enter img2img/inpainting pipeline.

| Component | Responsibility |
|-----------|----------------|
| `before_component()` hook | Inject clipboard listener into WebUI JS context |
| `process_images_pre()` | Normalize, resize, hash check before SD processing |

### 2. Postprocessor / Enhancer

Runs after base generation or as dedicated "refiner" step.

| Component | Responsibility |
|-----------|----------------|
| `postprocess_image()` | Apply enhancements using configured presets |
| `save_image()` override | Store enhanced files in `enhanced/{hash}_enhanced_{preset}.png` |

> 🔍 **Key Principle**: Do not rewrite SD's core—leverage its abstractions (`scripts.Script`, `processing.Processed`, `images.save_image`)

---

## Plugin Module Structure

```
extensions/copypaste2stablediffusion/
├── scripts/
│   └── copypaste2sd.py          # Main extension script (extends Script class)
├── lib/
│   ├── dedup_store.py           # In-memory or Redis-backed hash set
│   ├── image_utils.py           # Resize, orientation detection
│   └── preset_loader.py         # JSON preset parser + hot reload
├── ui/
│   ├── copypaste_tab.html       # Optional: new tab for monitoring/reprocess
│   └── script.js                # JS hooks to trigger scans or clipboard paste
└── .preset/                     # Preset configs shipped with extension
    ├── high_quality.json
    ├── anime_style.json
    └── ...
```

> ✅ **No requirements.txt required** if relying only on SD's existing dependencies

---

## Primary Use Cases

### Use Case 1: Clipboard Monitoring (Native Plugin)

**Description:** Monitor clipboard for new images and process them via SD's internal pipeline.

**Workflow:**

```
1. User copies image to clipboard
2. JS hook detects paste → sends base64 to Python backend
3. Dedup check: if seen, skip; else save as clipboard/{hash}.png
4. If img2img context active:
   • Pass resized PIL Image as init_image → enhancement applied inline
5. Else:
   • Clone model state, inject preset config → generate → save enhanced/
```

**Integration Method:** `before_component()` hook to inject hidden clipboard listener

---

### Use Case 2: Batch Enhancement from Folder

**Description:** Scan clipboard images and enhance missing outputs.

**When Used:**
- After SD comes back online
- After interrupted runs
- When presets change

**Activation:** Extend "Run" button with "Enhance missing files" option

**Workflow:**

```
1. User clicks enhanced run option
2. Plugin scans clipboard/ for images
3. For each image, check if {hash}_enhanced_{preset}.png exists
4. If any preset missing → enqueue with status="pending_resize"
5. Full pipeline runs via SD's img2img: resize → enhancement per preset
```

---

### Use Case 3: Manual Reprocess from UI

**Description:** User manually triggers reprocessing of clipboard images.

**UI Integration:** Toggle in script options: "Check for missing enhancements on run"

**Workflow:**

```
1. User enables toggle
2. Each SD run first checks clipboard/ for missing enhanced outputs
3. Re-process pipeline as needed
```

---

### Use Case 4: Preset-Based Enhancement (Plugin Mode)

**Description:** Generate multiple enhanced variations using plugin-configured presets.

**Configuration:** Load presets from `.preset/` folder (JSON files)

**Workflow:**

```python
# Inside SD's processing context:
for preset in active_presets:
    # Build payload from preset template
    img2img_payload = preset.payload_template.copy()
    img2img_payload['init_image'] = resized_pil_image  # PIL, no base64
    
    # Call SD's internal img2img (not HTTP)
    result_image = process_images(img2img_payload)
    
    # Save to enhanced/{hash}_enhanced_{preset_name}.png
    images.save_image(result_image, ...)
```

**Constraints:**
- One output file per active preset in `enhanced/` folder
- Filename pattern: `{hash}_enhanced_{preset_name}.png`
- No subdirectories—flat structure

---

### Use Case 5: Dynamic Preset Reloading (Hot Reload)

**Description:** Update presets at runtime without restart.

**How It Works:**
1. File watcher monitors `.preset/*.json` using `watchdog>=2.0.0`
2. On change, reload preset payloads from disk
3. Next image processed uses new configuration

**Fallback:** Polling if watchdog unavailable

---

## Configuration Constraints

### Plugin-Specific Configuration (via SD Settings)

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `copypaste_output_dir` | string | `clipboard_images/` | Base directory for outputs (relative to SD root) |
| `copypaste_poll_interval` | float | `1.0` | Seconds between clipboard checks |
| `copypaste_check_missing` | boolean | `false` | Enable scanning for missing enhancements |
| `copypaste_check_interval` | float | `60.0` | Seconds between scans |

### Preset JSON Structure

```json
{
    "name": "preset_name",
    "payload_template": {
        "prompt": "description of desired output",
        "negative_prompt": "what to avoid",
        "steps": 50,
        "cfg_scale": 7.5,
        "sampler_name": "DPM++ 2M Karras"
    }
}
```

**Required fields in `payload_template`:**
- `prompt`, `negative_prompt`
- `steps`, `cfg_scale`, `sampler_name`

---

## Processing Rules

### File Naming Convention

| File Type | Pattern | Example |
|----------|---------|---------|
| Clipboard (input) | `{hash}.png` | `d41d8cd98f00b204e9800998ecf8427e.png` |
| Original (saved) | `{hash}_original.png` | `..._original.png` |
| Processed | `{hash}_processed.png` | `..._processed.png` |
| Enhanced | `{hash}_enhanced_{preset_name}.png` | `..._enhanced_high_quality.png` |

### SD-Compliant Resizing

```python
# Use SD's own resolution logic (multiples of 8):
width = (orig_w + 7) // 8 * 8
height = (orig_h + 7) // 8 * 8
```

**No padding overrides**—use SD's constraints exactly.

### Processing Flow Rules

```
User Action (paste / run)
   ▼
[Plugin Entry] → compute hash → [Dedup Store?]
                  │ yes
                  └───▶ Skip (log debug)
                  │
               no ▼
            [Save to clipboard/{hash}.png]

If img2img active:
   ▼
Resize to SD-compliant dimensions
   ▼
Call SD's process_images with resized PIL → save enhanced/
   ▼
Done

Else (standalone):
   ▼
Clone current model state
   ▼
Apply preset config (prompts, CFG, sampler, etc.)
   ▼
Generate image → save to enhanced/
   ▼
Done
```

> ✅ No loops—every job transitions forward or fails

---

## Error Handling & Recovery

### Error Categories

#### 1. Non-Critical Errors (Continue Processing)

Examples:
- Single preset fails in img2img (others may succeed)
- Temporary SD timeout per request
- Disk write permission denied for one file

Behavior:
- Logged as ERROR + stack trace
- Remaining work continues
- Failed item recorded but system unaffected

#### 2. Critical Errors (Abort)

Critical if any apply:
- Exception escapes plugin without handling
- System resources exhausted (memory, disk)
- Output directory inaccessible
- All SD endpoints unreachable (should not happen in plugin mode)

Behavior:
- Cancel all pending work immediately
- Raise fatal exception
- Log full stack trace

---

## Plugin Installation & Deployment

1. Clone or copy `extensions/copypaste2stablediffusion/` into SD's extension directory
2. Restart UI (or use dev reload if supported)
3. Enable script in Scripts dropdown: `copypaste2sd`
4. Configure via WebUI Settings tab → "Clipboard to Stable Diffusion" section

> ✅ No manual Python path edits needed—modules auto-imported by SD's extension loader

---

## Compatibility Safeguards

| Risk | Mitigation |
|------|------------|
| SD version mismatch | Dynamic method resolution: check for `p.init_images` or `p.image_mask` before use; gracefully degrade if API differs |
| Multi-GPU / half-precision | Preserve model dtype—do not cast to float32 unless necessary |
| Concurrent jobs (batch + clipboard) | Use semaphore or queue bounded by batch size |
| UI freezes | Run enhancements in background thread, update status via `shared.total_tqdm` |

---

## Future-Proofing

- **Avoid internal SD imports** like `modules.sd_models.model_data`, use public APIs (`shared.sd_model`, `processing.process_images`)
- **Defer heavy logic to optional lib**—if user disables SD, plugin gracefully falls back to resize-only mode
- **Support multiple modes:** enhance only (img2img-style) OR generate new from resized (txt2img + img2img hybrid)

---

_This document provides use case coverage for the copypaste2stablediffusion native plugin integration into Stable Diffusion._