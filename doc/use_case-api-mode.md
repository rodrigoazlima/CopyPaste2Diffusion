Here's the **updated Use Case Documentation**, fully aligned with the revised architecture and simplified flow. All changes are structural and behavioral — no algorithmic or language-specific details added.

```
# Use Case Documentation - External API Mode

**Project:** copypaste2stablediffusion  
**Version:** 1.1  
**Last Updated:** April 4, 2026
**Mode:** External HTTP API Integration
```

---

> 🔗 **Related Documents:**
> - [Use Case Documentation - Native Plugin Mode](./use_case-plugin-mode.md) - For Stable Diffusion extension developers
> - [Integration Guide: Native Library Mode](./stablediffusion-integration-native-library-mode.md) - Technical integration reference

---

## Table of Contents

1. [Overview](#overview)  
2. [Core Concepts](#core-concepts)  
3. [Primary Use Cases](#primary-use-cases)  
4. [Configuration Constraints](#configuration-constraints)  
5. [Processing Rules](#processing-rules)  
6. [Error Handling & Recovery](#error-handling--recovery)

---

## Overview

`copypaste2stablediffusion` is an intelligent image processing system that:

1. **Monitors clipboard, files, or URLs** for new images using hash-based deduplication  
2. **Normalizes inputs** into a unified job record (id, hash, payload, status)  
3. **Resizes images** to standard resolutions while preserving aspect ratio  
4. **Optionally enhances** images via Stable Diffusion HTTP API integration  
5. **Tracks processing state** to avoid redundant work and support recovery

### Integration Architecture

This document covers the **External API Mode**, where copypaste2stablediffusion runs as a standalone application that communicates with Stable Diffusion via REST API calls.

| Aspect | External API Mode | Native Plugin Mode |
|--------|-------------------|-------------------|
| Execution | Standalone Python process | Inside SD's interpreter |
| Communication | HTTP REST API (`/sdapi/v1/img2img`) | Internal Python hooks (`scripts.Script`, `process_images()`) |
| Latency | Network round-trips | Zero latency (in-process) |
| Dependencies | `requests` library | None (uses SD's existing libs) |

> 🔗 For integration into Stable Diffusion as an extension, see [Use Case Documentation - Native Plugin Mode](./use_case-plugin-mode.md)

### System Architecture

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

### Folder Structure

All output is stored within the `OUTPUT_DIR` directory (default: `clipboard_images/`).
All output sub-directore are defined with custom variables.
`OUTPUT_DIR_PRESET`= `OUTPUT_DIR`/.preset/
`OUTPUT_DIR_CLIPBOARD`= `OUTPUT_DIR`/clipboard/
`OUTPUT_DIR_PROCESSED`= `OUTPUT_DIR`/processed/
`OUTPUT_DIR_ENHANCED`= `OUTPUT_DIR`/enhanced/

* If `OUTPUT_DIR` is null or `DRY_RUN` is true, no image should be stored.

#### Directory Layout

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

#### Folder Naming Details

| Folder | Purpose |
|--------|---------|
| `clipboard/` | Raw images captured with hash-based filenames; source of truth for re-processing |
| `processed/` | Contains `_original.png` and `_processed.png` versions — always generated first |
| `enhanced/` | One file per active preset, named `{hash}_enhanced_{preset_name}.png` (no subdirs) |
| `.preset/` | JSON configuration files defining SD API payloads |

#### Preset Subfolder Structure

Enhanced images are saved directly in the `enhanced/` folder — **not** in preset-specific subfolders.

```
OUTPUT_DIR/enhanced/
├── abc123..._enhanced_high_quality.png
└── def456..._enhanced_high_quality.png
├── abc123..._enhanced_anime_style.png
└── xyz789..._enhanced_anime_style.png
```

**File Naming Pattern:** `{hash}_enhanced_{preset_name}.png`  
- Hash identifies the original image  
- Each active preset creates its own output file  
- All files live in `enhanced/`, flat structure  

#### Preset Configuration Files

Loaded from `OUTPUT_DIR/.preset/`. Must be valid JSON with this structure:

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

**Dynamic Reloading:** 
- Presets can be updated at runtime (no restart needed).
- Configurations can be updated at runtime (no restart needed).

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
| **Enhance (optional)** | Call SD API, generate enhanced versions per preset |

> ✅ No monolithic orchestrator logic — just lightweight routing by job state.

### Processing Modes

| Mode | Trigger | Description |
|------|---------|-------------|
| **Clipboard Monitoring** | Continuous polling | Auto-process clipboard images as they arrive (with dedup) |
| **Missing Enhancement Scan** | Periodic scan (`CHECK_MISSING_ENHANCED=true`) | Finds images missing enhanced outputs; re-runs full pipeline |

---

## Primary Use Cases

### Use Case 1: Clipboard Monitoring (Continuous Mode)

**Description:** Default mode — monitors clipboard for new images and processes them through the updated pipeline.

**Workflow:**

```
1. User copies image to clipboard
2. Polling thread detects content → computes hash
3. Dedup check: if seen, skip; else enqueue as job with status="pending_resize"
4. Orchestrator routes job to ResizerWorker
5. Image resized → updated to status="ready_for_sd", enqueued again
6. Orchestrator routes to SDWorker (if enabled)
7. Enhanced version(s) saved per active preset
8. Final result reported to consumer
```

**Constraints:**

- Clipboard polling interval configurable (`CLIPBOARD_POLL_INTERVAL`)
- Background thread uses bounded, non-blocking queue
- Deduplication is hash-based and happens *before* queuing
- Saves raw image in `clipboard/` folder


**Workflow:**

```
1. Load files → compute hashes → deduplicate
2. Enqueue unique jobs to Input Queue
3. Spawn worker threads (max = `MAX_CONCURRENT_JOBS`)
4. Each worker:
   - Acquires job from queue
   - Processes through pipeline (resize → optional SD)
   - Updates status & enqueues next step as needed
5. Track per-job result; aggregate success/failure counts
```

**Constraints:**

- Concurrent jobs limited by `MAX_CONCURRENT_JOBS`
- Jobs have timeout (`JOB_TIMEOUT_SECONDS`)
- Critical errors abort all pending work  
- Failed jobs go to **Dead Letter Queue (DLQ)** for manual review

### Use Case 4: Re-processing Missing Enhanced Files

**Description:** Scan `clipboard/` for images missing any enhanced output; re-run full pipeline.

**When Used:**
- After SD API comes back online
- After interrupted runs
- When presets change (new or updated `.preset/*.json` files)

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
4. Full pipeline runs: resize → SD (per preset) → final output
```

**Important:**  
- Re-processing is *not* recursive — it starts at `"pending_resize"` and proceeds linearly  
- No feedback loop from `enhanced/` back to input  
- Jobs are deduplicated on hash, even if re-enqueued

### Use Case 5: Preset-Based Enhancement

**Description:** Generate multiple enhanced variations using different SD presets.

**Configuration:**

- Load presets from `.preset/` folder (JSON files)  
- Active presets defined by `SD_PRESET_NAMES=ALL` or comma-separated list  

**Workflow:**

```
1. For each active preset:
   a. Build payload from preset's template
   b. Send resized image to SD API via img2img endpoint
   c. Decode result → save as {hash}_enhanced_{preset_name}.png in enhanced/
2. Return list of all generated paths (one per successful preset)
```

**Constraints:**

- One output file *per active preset*, no subdirectories  
- Filename includes preset name directly  
- Preset names are sanitized for safe filesystem use  

### Dynamic Preset Reloading (Hot Reload)

Presets can be updated at runtime without restart.

**How It Works:**
1. File watcher monitors `.preset/*.json`
2. On change, reloads preset payloads
3. Next image processed uses new configuration

**Requirements:**  
- `watchdog>=2.0.0` for real-time detection (fallback to polling if unavailable)

---

## Configuration Constraints

### Environment Variables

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

### Stable Diffusion Configuration

| Variable | Type | Default | Description |
|---------|------|---------|-------------|
| `SD_API_BASE_URL` | string | `http://127.0.0.1:7860` | URL of running SD Forge instance |
| `SD_CONNECT_TIMEOUT` | float | `360.0` | Connection timeout |
| `SD_REQUEST_TIMEOUT` | float | `600.0` | Request timeout for long generations |
| `SD_PRESET_NAMES` | string | `"high_quality"` | Preset names or `"ALL"` |

---

## Processing Rules

### File Naming Convention

| File Type | Pattern | Example |
|----------|---------|---------|
| Clipboard (input) | `{hash}.png` | `d41d8cd98f00b204e9800998ecf8427e.png` |
| Original (saved) | `{hash}_original.png` | `..._original.png` |
| Processed | `{hash}_processed.png` | `..._processed.png` |
| Enhanced | `{hash}_enhanced_{preset_name}.png` | `..._enhanced_high_quality.png` |

> ✅ All enhanced images reside in `enhanced/`, no subfolders.

### Deduplication Rules

**Two images are duplicates if:**
- They have the **same MD5 hash**
- Hash computed from image bytes after format normalization

**When duplicate detected:**
- Skipped immediately (no enqueue, no output)
- Log at DEBUG level
- No job created

### Processing Flow Rules

```
Input Sources
   ▼
[Ingest] → compute hash → [Dedup Store?]
                  │ yes
                  └───▶ Skip (log debug)
                  │
               no ▼
            [Enqueue to Input Queue with status="pending_resize"]

Orchestrator
   ▼
Read job from queue
   ├─ status = "pending_resize" → ResizerWorker
   │     ↓
   │  Resize → update status="ready_for_sd" → enqueue again
   │
   └─ status = "ready_for_sd" → SDWorker (if enabled)
         ↓
      SD API call(s) → save to enhanced/ → update status="done"
```

> ✅ No loops — every job transitions forward or fails to DLQ.

### Timeout Rules

| Operation | Default Timeout |
|----------|-----------------|
| SD API Connection | 360.0s |
| SD API Request | 600.0s (10 min) |
| Image Processing Job | 600.0s per job |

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
- In-progress jobs given grace period to finish  

### Specific Error Scenarios

| Scenario | Type | Recovery Action |
|---------|------|-----------------|
| Clipboard empty | Non-critical (INFO) | Continue polling |
| Duplicate hash detected | Non-critical (DEBUG) | Skip job |
| SD timeout per preset | Non-critical | Log error, continue with other presets |
| All preset outputs exist | Non-critical (SKIP log) | Return existing path |
| Invalid preset JSON | Critical | Abort |

### Dead Letter Queue (DLQ)

- Jobs that fail *persistently* after max retries → moved to DLQ
- Manual inspection and possible re-ingestion allowed  
- DLQ files include: original job record + last error message

---

---

## Appendix B: Configuration Examples

### Minimal `.env` (Clipboard Only)

```bash
OUTPUT_DIR=clipboard_images
CLIPBOARD_POLL_INTERVAL=1.0
IMAGE_FORMAT=PNG
```

### Full-Featured `.env`

```bash
# Output configuration
OUTPUT_DIR=clipboard_images
IMAGE_FORMAT=PNG

# Clipboard monitoring
CLIPBOARD_POLL_INTERVAL=0.5
CHECK_MISSING_ENHANCED=true
CHECK_INTERVAL=60.0

# Async processing limits
MAX_CONCURRENT_JOBS=5
JOB_TIMEOUT_SECONDS=600

# Stable Diffusion (optional)
SD_API_BASE_URL=http://127.0.0.1:7860
SD_CONNECT_TIMEOUT=360.0
SD_REQUEST_TIMEOUT=600.0
SD_PRESET_NAMES=ALL
```

### Preset Files Format

Each preset in `.preset/` must be valid JSON:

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

**Required fields in `payload_template`:**
- `prompt`, `negative_prompt`
- `steps`, `cfg_scale`, `sampler_name`

---

_This document provides comprehensive use case coverage for the updated copypaste2stablediffusion system._