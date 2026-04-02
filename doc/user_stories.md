# User Stories Documentation

**Project:** copypaste2stablediffusion  
**Version:** 1.0  
**Last Updated:** April 4, 2026  
**Status:** Product Requirements Document (PRD)

---

## Executive Summary

`copypaste2stablediffusion` is an intelligent image processing system that:

- **Monitors clipboard, files, or URLs** for new images using hash-based deduplication
- **Normalizes inputs** into a unified job record (id, hash, payload, status)
- **Resizes images** to standard resolutions while preserving aspect ratio
- **Optionally enhances** images via Stable Diffusion integration
- **Tracks processing state** to avoid redundant work and support recovery

The system processes clipboard images through a pipeline: Ingest → Queue → Route by status → Workers → Output. All outputs are stored in structured folders with hash-based naming, enabling efficient deduplication and reprocessing.

### Integration Modes

This project supports **two integration modes** for Stable Diffusion:

| Mode | Description |
|------|-------------|
| **External API Mode** | Standalone Python process communicating via HTTP REST API (`/sdapi/v1/img2img`) |
| **Native Plugin Mode** | Extension inside SD's interpreter using internal hooks (`scripts.Script`, `process_images()`) |

> 🔗 For detailed integration guides:
> - External API: [Use Case Documentation - API Mode](./use_case-api-mode.md)
> - Native Plugin: [Use Case Documentation - Plugin Mode](./use_case-plugin-mode.md)

---

## User Stories for copypaste2stablediffusion

### 1. Core System & Input Handling

#### US-001 / US-P001: Real-time Clipboard Monitoring
**Priority:** High  
**Complexity:** Medium  

| API Mode | Plugin Mode |
|----------|-------------|
| Polling thread detects clipboard content → computes hash → enqueues job | JS hook detects paste → sends base64 to Python backend |

- **Story Title:** Real-time Clipboard Monitoring
- **User Story:** As a user, I want the system to automatically monitor my clipboard for new images so that I can process them without manual intervention.
- **Acceptance Criteria:**
  - [ ] System polls clipboard at configurable intervals (default 1.0s, min 0.01s)
  - [ ] Detected clipboard images are extracted and converted to standard format
  - [ ] Hash is computed from image bytes after format normalization
  - [ ] Background thread uses bounded, non-blocking queue for jobs
- **Notes:** Requires platform-specific clipboard APIs; polling interval configurable via `CLIPBOARD_POLL_INTERVAL`

#### US-002 / US-P002: File-Based Input Processing
**Priority:** Medium  
**Complexity:** Small  

- **Story Title:** Batch File Input Handling
- **User Story:** As a user, I want to process multiple images from files so that I can batch-process existing image collections.
- **Acceptance Criteria:**
  - [ ] Load files → compute hashes → deduplicate
  - [ ] Enqueue unique jobs to input queue
  - [ ] Spawn worker threads (max = `MAX_CONCURRENT_JOBS`)
  - [ ] Track per-job result; aggregate success/failure counts
- **Notes:** Jobs have timeout (`JOB_TIMEOUT_SECONDS`); failed jobs go to DLQ

#### US-003 / US-P003: URL-Based Image Input
**Priority:** Low  
**Complexity:** Medium  

- **Story Title:** URL Image Fetching
- **User Story:** As a user, I want to provide image URLs for processing so that I can work with remote images.
- **Acceptance Criteria:**
  - [ ] Download image from URL with configurable timeout
  - [ ] Validate downloaded content is a valid image
  - [ ] Compute hash and check deduplication
  - [ ] Enqueue as job if unique
- **Notes:** Requires network connectivity; should handle HTTP errors gracefully

---

### 2. Deduplication & Job Management

#### US-004 / US-P008: Hash-Based Deduplication
**Priority:** High  
**Complexity:** Small  

- **Story Title:** Image Duplicate Detection
- **User Story:** As a user, I want the system to detect duplicate images so that redundant processing is avoided.
- **Acceptance Criteria:**
  - [ ] MD5 hash computed from image content bytes (32-char hex string)
  - [ ] Full hash used in all file naming and identification
  - [ ] Duplicate detection happens before queuing
  - [ ] Duplicates logged at DEBUG level with no job created
- **Notes:** Hash format: `d41d8cd98f00b204e9800998ecf8427e`

#### US-005 / US-P009: Job Queue Management
**Priority:** High  
**Complexity:** Medium  

- **Story Title:** Ordered Job Queue Processing
- **User Story:** As the system, I need a single ordered queue to buffer jobs so that processing can be managed efficiently.
- **Acceptance Criteria:**
  - [ ] Jobs buffered in single ordered queue with fields: `id`, `hash`, `payload`, `status`
  - [ ] Queue is bounded and non-blocking for clipboard monitoring
  - [ ] Job status transitions: `pending_resize` → `ready_for_sd` → `done`
- **Notes:** Jobs flow linearly through states; no loops

---

### 3. Image Processing Pipeline

#### US-006 / US-P010: Input Normalization
**Priority:** High  
**Complexity:** Small  

- **Story Title:** Job Record Normalization
- **User Story:** As the system, I need to normalize inputs into a unified job record so that all processing follows the same workflow.
- **Acceptance Criteria:**
  - [ ] Extract payload from input (clipboard, file, URL)
  - [ ] Compute hash for deduplication
  - [ ] Check against existing hashes
  - [ ] Create normalized job record with status
- **Notes:** Normalized format: `{id, hash, payload, status}`

#### US-007 / US-P011: Image Resizing
**Priority:** High  
**Complexity:** Medium  

- **Story Title:** Aspect-Ratio-Preserving Resize
- **User Story:** As a user, I want images resized to standard resolutions so that they maintain quality while meeting target dimensions.
- **Acceptance Criteria:**
  - [ ] Resize preserves aspect ratio
  - [ ] Standard output sizes supported
  - [ ] Original image saved if `DISABLE_PROCESSED_STORAGE=false`
  - [ ] Processed image saved with `_processed.png` suffix
- **Notes:** Output folders defined by custom variables; format configurable via `IMAGE_FORMAT`

---

### 4. Stable Diffusion Integration

#### US-008 / US-P004: SD API Connection (API Mode) / Internal API Integration (Plugin)
**Priority:** High  
**Complexity:** Medium  

| External API | Native Plugin |
|--------------|---------------|
| Connect via HTTP REST API | Extend `scripts.Script` base class |
| Uses `/sdapi/v1/img2img` endpoint | Uses internal `process_images()` |

- **Story Title:** Stable Diffusion Integration
- **User Story:** As a user, I want to connect to my local Stable Diffusion instance so that image enhancement is possible.
- **Acceptance Criteria:**
  - [ ] External API: Connect to SD Forge at configurable URL (default `http://127.0.0.1:7860`)
  - [ ] Plugin: Extend `scripts.Script` base class for custom processing stage
  - [ ] Configurable connection timeout (`SD_CONNECT_TIMEOUT`, default 360s)
  - [ ] Configurable request timeout for long generations (`SD_REQUEST_TIMEOUT`, default 600s)
  - [ ] Handle connection failures gracefully
- **Notes:** SD integration optional; system works without it (resize only mode)

#### US-009 / US-P012: Preset-Based Enhancement
**Priority:** Medium  
**Complexity:** Large  

| External API | Native Plugin |
|--------------|---------------|
| Send resized image to `/sdapi/v1/img2img` | Call `process_images()` internally |

- **Story Title:** Image Enhancement with SD Presets
- **User Story:** As a user, I want to apply different Stable Diffusion presets to my images so that I can generate multiple variations.
- **Acceptance Criteria:**
  - [ ] Load presets from `.preset/` folder (JSON files)
  - [ ] Support `SD_PRESET_NAMES=ALL` or comma-separated list
  - [ ] One output file per active preset in `enhanced/` folder
  - [ ] Filename pattern: `{hash}_enhanced_{preset_name}.png`
- **Notes:** Preset names sanitized for filesystem; flat directory structure in enhanced/

#### US-010 / US-P013: Dynamic Preset Reloading
**Priority:** Medium  
**Complexity:** Medium  

- **Story Title:** Hot Reload of SD Presets
- **User Story:** As a user, I want to update presets without restarting the system so that configuration changes take effect immediately.
- **Acceptance Criteria:**
  - [ ] File watcher monitors `.preset/*.json` for changes
  - [ ] On change, reload preset payloads from disk
  - [ ] Next image processed uses new configuration
  - [ ] Fallback to polling if `watchdog>=2.0.0` unavailable
- **Notes:** Requires watchdog library for real-time detection

---

### 5. Output Management

#### US-011 / US-P014: Standardized Folder Structure
**Priority:** High  
**Complexity:** Small  

- **Story Title:** Organized Output Directory Layout
- **User Story:** As a user, I want outputs stored in a standardized folder structure so that files are easy to locate and manage.
- **Acceptance Criteria:**
  - [ ] `clipboard/` for raw images (`{hash}.png`)
  - [ ] `processed/` with `_original.png` and `_processed.png`
  - [ ] `enhanced/` with `{hash}_enhanced_{preset_name}.png`
  - [ ] `.preset/` for JSON configurations
- **Notes:** No subdirectories in enhanced/; all files flat structure

#### US-012 / US-P015: DRY Run Mode
**Priority:** Low  
**Complexity:** Small  

- **Story Title:** Dry Run Processing
- **User Story:** As a developer, I want to test the pipeline without saving files so that I can validate configuration safely.
- **Acceptance Criteria:**
  - [ ] When `DRY_RUN=true`, no images are written to disk
  - [ ] All processing steps executed except file writes
  - [ ] Processing results logged for verification
- **Notes:** Useful for testing without consuming storage

---

### 6. Re-processing & Recovery

#### US-013 / US-P016: Missing Enhancement Scan
**Priority:** Medium  
**Complexity:** Medium  

| External API | Native Plugin |
|--------------|---------------|
| Scan via HTTP polling | Scan via SD script hook |

- **Story Title:** Automatic Detection of Missing Enhanced Images
- **User Story:** As a user, I want the system to detect missing enhanced outputs so that interrupted or incomplete processing is recovered automatically.
- **Acceptance Criteria:**
  - [ ] Periodic scan when `CHECK_MISSING_ENHANCED=true`
  - [ ] Scan interval configurable via `CHECK_INTERVAL` (default 60s)
  - [ ] For each clipboard image, check if all preset outputs exist
  - [ ] If any missing, enqueue with status="pending_resize"
- **Notes:** Re-processing starts at "pending_resize"; no feedback loop from enhanced/

#### US-014 / US-P017: Dead Letter Queue (DLQ)
**Priority:** High  
**Complexity:** Medium  

- **Story Title:** Error Handling with DLQ
- **User Story:** As the system, I need to capture permanently failed jobs so that they don't block processing and can be reviewed manually.
- **Acceptance Criteria:**
  - [ ] Jobs failing after max retries moved to DLQ
  - [ ] DLQ files include original job record + last error message
  - [ ] Failed jobs don't cause system-wide failure
- **Notes:** Manual inspection and possible re-ingestion allowed

---

### 7. Error Handling & Reliability

#### US-015 / US-P020: Timeout Management
**Priority:** High  
**Complexity:** Small  

| External API | Native Plugin |
|--------------|---------------|
| SD API Connection: 360s timeout | SD Context: No network timeout needed |

- **Story Title:** Configurable Operation Timeouts
- **User Story:** As a user, I want operations to have configurable timeouts so that slow or hung processes don't freeze the system.
- **Acceptance Criteria:**
  - [ ] External API: SD API connection timeout (default 360s)
  - [ ] External API: SD API request timeout (default 600s)
  - [ ] Job processing timeout per job (default 600s)
  - [ ] Timeout exceeded → error logged, other work continues
- **Notes:** Non-critical errors don't abort entire run

#### US-016 / US-P021: Critical vs Non-Critical Error Classification
**Priority:** High  
**Complexity:** Medium  

- **Story Title:** Graceful Error Handling
- **User Story:** As the system, I need to distinguish critical from non-critical errors so that failures are handled appropriately.
- **Acceptance Criteria:**
  - [ ] Critical error → cancel all pending jobs, raise fatal exception, log full stack trace
  - [ ] Non-critical error → continue processing other items, log error with stack trace
  - [ ] Examples of non-critical: single preset SD failure, network timeout per request
- **Notes:** Critical: unhandled exceptions, resource exhaustion, output directory inaccessible

---

## Recommended Implementation Order

### MVP (Minimum Viable Product)
1. **US-004 / US-P008** Hash-Based Deduplication (foundation for all processing)
2. **US-006 / US-P010** Input Normalization (job record format)
3. **US-007 / US-P011** Image Resizing (core functionality)
4. **US-005 / US-P009** Job Queue Management (orchestration)
5. **US-011 / US-P014** Standardized Folder Structure (output organization)
6. **US-014 / US-P017** Dead Letter Queue (error handling)

### Phase 2: Clipboard Monitoring
7. **US-001 / US-P001** Clipboard Image Monitoring (primary use case)
8. **US-003 / US-P003** URL-Based Image Input (extension of input sources)
9. **US-015 / US-P020** Timeout Management (reliability)

### Phase 3: Stable Diffusion Integration
10. **US-008 / US-P004** SD Integration (enables enhancement)
11. **US-009 / US-P012** Preset-Based Enhancement (main feature)
12. **US-010 / US-P013** Dynamic Preset Reloading (improves UX)

### Phase 4: Recovery & Advanced Features
13. **US-013 / US-P016** Missing Enhancement Scan (recovery mechanism)
14. **US-002 / US-P002** File-Based Input Processing (batch operations)
15. **US-016 / US-P021** Critical/Non-Critical Error Classification (robustness)

### Nice-to-Have (Post-MVP)
16. Advanced monitoring and metrics
17. Web UI for configuration

---

## Dependencies & Technical Notes

| Feature | API Mode Dependencies | Plugin Mode Dependencies |
|---------|----------------------|------------------------|
| Clipboard Monitoring | Platform-specific APIs (Windows: pywin32, macOS: pbcopy/Python, Linux: xclip/xsel) | Same as API mode |
| SD Integration | `requests` library; Stable Diffusion Forge API compatible server | None (uses SD's existing libraries: PIL, numpy, torch) |
| Preset Hot Reload | `watchdog>=2.0.0` for real-time detection, fallback to polling | Same as API mode |

---

## Configuration Reference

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
| `SD_API_BASE_URL` | string | `http://127.0.0.1:7860` | URL of running SD Forge instance |
| `SD_CONNECT_TIMEOUT` | float | `360.0` | Connection timeout |
| `SD_REQUEST_TIMEOUT` | float | `600.0` | Request timeout for long generations |
| `SD_PRESET_NAMES` | string | `"high_quality"` | Preset names or `"ALL"` |

### Plugin-Specific Settings (via SD Settings Tab)

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `copypaste_output_dir` | string | `clipboard_images/` | Base directory for outputs |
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

_This document provides comprehensive user story coverage for both copypaste2stablediffusion integration modes._