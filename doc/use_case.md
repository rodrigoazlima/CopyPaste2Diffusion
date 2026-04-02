# Use Case Documentation

**Project:** copypaste2stablediffusion  
**Version:** 1.0  
**Last Updated:** April 4, 2026
**Status:** Product Requirements Document (PRD)

---

## Table of Contents

1. [Overview](#overview)  
2. [Integration Modes](#integration-modes)  
3. [Core Concepts](#core-concepts)  
4. [External API Mode Use Cases](#external-api-mode-use-cases)  
5. [Native Plugin Mode Use Cases](#native-plugin-mode-use-cases)  
6. [Configuration Constraints](#configuration-constraints)  
7. [Processing Rules](#processing-rules)  
8. [Error Handling & Recovery](#error-handling--recovery)

---

## Overview

`copypaste2stablediffusion` is an intelligent image processing system that:

1. **Monitors clipboard, files, or URLs** for new images using hash-based deduplication  
2. **Normalizes inputs** into a unified job record (id, hash, payload, status)  
3. **Resizes images** to standard resolutions while preserving aspect ratio  
4. **Optionally enhances** images via Stable Diffusion integration  
5. **Tracks processing state** to avoid redundant work and support recovery

The system processes clipboard images through a pipeline: Ingest → Queue → Route by status → Workers → Output. All outputs are stored in structured folders with hash-based naming, enabling efficient deduplication and reprocessing.

### Integration Modes

This project supports **two integration modes** for Stable Diffusion:

| Mode | Description | Best For |
|------|-------------|----------|
| **External API Mode** | Standalone Python process communicating via HTTP REST API | Users without SD installation, or running on different machines |
| **Native Plugin Mode** | Extension inside SD's interpreter using internal hooks | Direct UI integration, zero latency, full pipeline control |

> 🔗 For detailed integration guides:
> - External API: [Use Case Documentation - API Mode](./use_case-api-mode.md)
> - Native Plugin: [Use Case Documentation - Plugin Mode](./use_case-plugin-mode.md)

---

## Integration Modes

### External API Mode Architecture

```
    ┌────────────────┐      
    │ Input Sources  │
    │ (Clipboard,    │      
    │  File, URL)    │      
    └────────┬───────┘      
             ▼
    ┌────────────────────┐
    │ Ingest & Normalize │
    │ - Extract payload  │
    │ - Compute hash     │
    │ - Check dedup      │
    └────────┬───────────┘
             ▼
    ┌────────────────┐
    │ Input Queue    │
    │ {id,hash,      │
    │ payload,status}|
    └────────┬───────┘
             ▼
    ┌─────────────────┐
    │ Orchestrator    │
    │ (simple router) │
    └────────┬────────┘
             ▼
    ┌───────────────────────┐
    │ Worker Pool           │
    ├───────────────────────┤
    │ • ResizerWorker       │
    │   → status=pending_   │
    │     resize            │
    ├───────────────────────┤
    │ • SDWorker            │
    │   → status=ready_     │
    │     for_sd            │
    └────────┬──────────────┘
             ▼
    ┌───────────────────┐
    │ Final Output Queue│
    │ (generated assets)│
    └────────┬──────────┘
             ▼
    ┌─────────────────┐
    │ Consumer/Output │
    │ e.g., API reply,│
    │ store to DB     │
    └─────────────────┘

on persistent failure → Dead Letter Queue (DLQ)
```

### Native Plugin Mode Architecture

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

---

## Core Concepts

### Image Hashing

Images are identified by **MD5 hash** of their content bytes.

#### Hash Value Format

The MD5 hash is generated as a 32-character hexadecimal string:

```text
Example: "d41d8cd98f00b204e9800998ecf8427e"
```

**Important:** Full 32-character hash used in all naming.

- Prevents duplicate processing of identical images  
- Enables consistent file naming across runs  
- Used for both input detection and output file identification  

### Processing Pipeline Stages

| Stage | Responsibility |
|-------|----------------|
| **Ingest** | Detect new inputs, normalize to job record, deduplicate via hash |
| **Queue** | Buffer jobs in a single ordered queue |
| **Orchestrate** | Route jobs based on `status` field (e.g., `"pending_resize"`, `"ready_for_sd"`) |
| **Process** | Resize image if needed; update status and enqueue for next step |
| **Enhance (optional)** | Call SD API/plugin, generate enhanced versions per preset |

---

## Folder Structure

All output is stored within the `OUTPUT_DIR` directory (default: `clipboard_images/`).

```
OUTPUT_DIR/
├── .preset/            # SD preset configurations (JSON files)
│   ├── high_quality.json
│   ├── anime_style.json
│   └── ...             # One JSON file per preset
├── clipboard/          # Raw images captured from clipboard
│   └── {hash}.png      # Input source (new images)
├── processed/          # After resize processing
│   ├── {hash}_original.png    # Original image (if enabled)
│   └── {hash}_processed.png   # Resized/processed image
└── enhanced/           # After SD enhancement
    └── {hash}_enhanced_{preset_name}.png
```

> All jobs flow linearly:  
> *Ingest* → *Queue* → *Route by status* → *Workers* → *Output*.  
> Deduplication happens before queuing.

---

## External API Mode Use Cases

### UC-A1: Clipboard Monitoring (Continuous Mode)

**Description:** Default mode — monitors clipboard for new images and processes them through the updated pipeline via HTTP API calls.

**Workflow:**

```
1. User copies image to clipboard
2. Polling thread detects content → computes hash
3. Dedup check: if seen, skip; else enqueue as job with status="pending_resize"
4. Orchestrator routes job to ResizerWorker
5. Image resized → updated to status="ready_for_sd", enqueued again
6. Orchestrator routes to SDWorker (if enabled)
7. Enhanced version(s) saved per active preset via HTTP API calls
8. Final result reported to consumer
```

**Constraints:**

- Clipboard polling interval configurable (`CLIPBOARD_POLL_INTERVAL`)
- Background thread uses bounded, non-blocking queue
- Deduplication is hash-based and happens *before* queuing
- Saves raw image in `clipboard/` folder

---

### UC-A2: Batch File Input Processing

**Description:** Process multiple images from files via API.

**Workflow:**

```
1. Load files → compute hashes → deduplicate
2. Enqueue unique jobs to Input Queue
3. Spawn worker threads (max = `MAX_CONCURRENT_JOBS`)
4. Each worker:
   - Acquires job from queue
   - Processes through pipeline (resize → optional SD via API)
   - Updates status & enqueues next step as needed
5. Track per-job result; aggregate success/failure counts
```

**Constraints:**

- Concurrent jobs limited by `MAX_CONCURRENT_JOBS`
- Jobs have timeout (`JOB_TIMEOUT_SECONDS`)
- Critical errors abort all pending work  
- Failed jobs go to **Dead Letter Queue (DLQ)** for manual review

---

### UC-A3: Re-processing Missing Enhanced Files

**Description:** Scan `clipboard/` for images missing any enhanced output; re-run full pipeline via API.

**Activation:**

```bash
CHECK_MISSING_ENHANCED=true
```

**Workflow:**

```
1. At startup and interval (`CHECK_INTERVAL`), scan `clipboard/` for images
2. For each image, check if `{hash}_enhanced_{preset_name}.png` exists in `enhanced/`
   — across *all* configured presets
3. If any preset is missing → enqueue job with status="pending_resize"
4. Full pipeline runs: resize → SD API call(s) per preset → final output
```

---

## Native Plugin Mode Use Cases

### UC-P1: Clipboard Monitoring (Native Plugin)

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

### UC-P2: Batch Enhancement from Folder (Plugin)

**Description:** Scan clipboard images and enhance missing outputs within SD.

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

### UC-P3: Preset-Based Enhancement (Plugin Mode)

**Description:** Generate multiple enhanced variations using plugin-configured presets.

**Configuration:** Load presets from `.preset/` folder (JSON files) inside extension directory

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

### UC-P4: Dynamic Preset Reloading (Hot Reload)

**Description:** Update presets at runtime without restart.

**How It Works:**
1. File watcher monitors `.preset/*.json` using `watchdog>=2.0.0`
2. On change, reload preset payloads from disk
3. Next image processed uses new configuration

---

## Configuration Constraints

### Environment Variables (External API Mode)

| Variable | Type | Default | Description |
|---------|------|---------|-------------|
| `OUTPUT_DIR` | string | `clipboard_images/` | Base directory for all outputs |
| `CLIPBOARD_POLL_INTERVAL` | float | `1.0` | Seconds between clipboard checks (min: 0.01) |
| `IMAGE_FORMAT` | string | `PNG` | Output format (PNG, JPEG, WEBP) |
| `CHECK_MISSING_ENHANCED` | boolean | `false` | Enable scanning for missing enhancements |
| `CHECK_INTERVAL` | float | `60.0` | Seconds between scans |
| `MAX_CONCURRENT_JOBS` | int | `10` | Max parallel jobs |
| `JOB_TIMEOUT_SECONDS` | float | `600.0` | Timeout per job |
| `DISABLE_PROCESSED_STORAGE` | boolean | `false` | Skip saving processed/original files |

### Stable Diffusion Configuration (External API Mode)

| Variable | Type | Default | Description |
|---------|------|---------|-------------|
| `SD_API_BASE_URL` | string | `http://127.0.0.1:7860` | URL of running SD Forge instance |
| `SD_CONNECT_TIMEOUT` | float | `360.0` | Connection timeout |
| `SD_REQUEST_TIMEOUT` | float | `600.0` | Request timeout for long generations |
| `SD_PRESET_NAMES` | string | `"high_quality"` | Preset names or `"ALL"` |

### Plugin-Specific Configuration (via SD Settings Tab)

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

### Deduplication Rules

**Two images are duplicates if:**
- They have the **same MD5 hash**
- Hash computed from image bytes after format normalization

**When duplicate detected:**
- Skipped immediately (no enqueue, no output)
- Log at DEBUG level
- No job created

---

## Error Handling & Recovery

### Error Categories

#### 1. Non-Critical Errors (Continue Processing)

Examples:
- Single preset fails in SD (others may succeed)
- Temporary network issue during resize or API call
- Disk write permission denied for *one* file (but not others)

Behavior:
- Logged as ERROR + stack trace  
- Remaining work continues  
- Failed item recorded but system unaffected  

#### 2. Critical Errors (Abort)

A critical error is one where **any** of the following apply:
- Exception escapes orchestrator without handling
- System resources exhausted (memory, disk)
- Output directory inaccessible
- All SD endpoints completely unreachable

Behavior:
- Cancel all pending jobs immediately  
- Raise fatal exception  
- Log full stack trace  

---

_This document provides comprehensive use case coverage for both copypaste2stablediffusion integration modes._