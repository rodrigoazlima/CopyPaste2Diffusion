# User Stories Documentation - Native Plugin Mode

**Project:** copypaste2stablediffusion  
**Version:** 1.0  
**Last Updated:** April 4, 2026  
**Status:** Product Requirements Document (PRD) - Plugin Mode

---

## Executive Summary

The **copypaste2stablediffusion plugin** embeds image processing functionality directly into Stable Diffusion's execution stack as a native extension. Unlike the external API mode:

- Runs inside SD's process—no network latency, no serialization overhead
- Uses internal Python hooks instead of HTTP REST API calls
- Maintains full compatibility with existing extensions, presets, and workflows
- All generation logic respects SD's internal state management

The plugin operates as both a **preprocessor** (intercepts inputs before img2img/inpainting) and **postprocessor** (enhances images after base generation).

---

## User Stories for copypaste2stablediffusion - Plugin Mode

### 1. Core System & Input Handling

#### US-P001: Real-time Clipboard Monitoring (Plugin)
**Priority:** High  
**Complexity:** Medium  

- **Story Title:** Real-time Clipboard Monitoring in SD
- **User Story:** As a user, I want the plugin to automatically detect images copied to my clipboard while working in Stable Diffusion so that I can process them without leaving the UI.
- **Acceptance Criteria:**
  - [ ] Plugin injects hidden clipboard listener into WebUI's JS context via `before_component()` hook
  - [ ] Detected clipboard images are extracted and converted to standard format
  - [ ] Hash computed from image bytes after format normalization
  - [ ] Background thread uses bounded, non-blocking queue for jobs
- **Notes:** Requires platform-specific clipboard APIs; polling interval configurable via SD Settings tab

#### US-P002: File-Based Input Processing (Plugin)
**Priority:** Medium  
**Complexity:** Small  

- **Story Title:** Batch File Input Handling (Plugin Mode)
- **User Story:** As a user, I want to process multiple images from files using the plugin so that I can batch-process existing collections within SD's workflow.
- **Acceptance Criteria:**
  - [ ] Load files → compute hashes → deduplicate
  - [ ] Enqueue unique jobs to input queue
  - [ ] Spawn worker threads (max = `MAX_CONCURRENT_JOBS`)
  - [ ] Track per-job result; aggregate success/failure counts
- **Notes:** Jobs have timeout (`JOB_TIMEOUT_SECONDS`); failed jobs go to DLQ

#### US-P003: URL-Based Image Input (Plugin)
**Priority:** Low  
**Complexity:** Medium  

- **Story Title:** URL Image Fetching (Plugin Mode)
- **User Story:** As a user, I want to provide image URLs for processing within SD so that I can work with remote images without downloading manually.
- **Acceptance Criteria:**
  - [ ] Download image from URL with configurable timeout
  - [ ] Validate downloaded content is a valid image
  - [ ] Compute hash and check deduplication
  - [ ] Enqueue as job if unique
- **Notes:** Requires network connectivity; should handle HTTP errors gracefully

---

### 2. SD Integration & Pipeline Control

#### US-P004: Internal API Integration (No External Calls)
**Priority:** High  
**Complexity:** Medium  

- **Story Title:** Stable Diffusion Native Library Integration
- **User Story:** As a developer, I want the plugin to use SD's internal Python APIs instead of HTTP requests so that processing is fast and compatible with all extensions.
- **Acceptance Criteria:**
  - [ ] Extend `scripts.Script` base class for custom processing stage
  - [ ] Wrap `process_images()` with pre-checks (dedup, resize, hash validation)
  - [ ] Augment `Processed.images`, `info` metadata with enhancement details
  - [ ] Override `images.save_image()` hook to store enhanced files
- **Notes:** No new endpoints, no HTTP server—everything stays within Python interpreter

#### US-P005: SD Pipeline State Preservation
**Priority:** High  
**Complexity:** Medium  

- **Story Title:** Preserve User's SD Settings During Enhancement
- **User Story:** As a user, I want enhancements to respect my current SD settings (seeds, prompts, CFG, samplers, VAEs) so that output matches my intended workflow.
- **Acceptance Criteria:**
  - [ ] Use identical resolution constraints: `w = (orig_w + 7) // 8 * 8`, etc.
  - [ ] Pass resized PIL Images directly to img2img (no base64 conversion)
  - [ ] Presets define overrides to user's current settings
  - [ ] Preserve active modules (VAE/Hypernetwork/ControlNet) without resetting
- **Notes:** Respect SD's `opts` and `state` management

#### US-P006: Preprocess / Input Hook Integration
**Priority:** High  
**Complexity:** Medium  

- **Story Title:** Intercept Inputs Before SD Pipeline
- **User Story:** As the plugin, I need to intercept input images before they enter img2img/inpainting so that I can prepare candidate images using SD's own constraints.
- **Acceptance Criteria:**
  - [ ] Use `before_component()` hook to inject hidden clipboard listener
  - [ ] Normalize, resize, and hash check via internal methods
  - [ ] Save to `OUTPUT_DIR/clipboard/{hash}.png`
- **Notes:** Do not block user's current generation workflow

#### US-P007: Postprocessor / Enhancer Integration
**Priority:** High  
**Complexity:** Large  

- **Story Title:** Run Enhancement After Base Generation
- **User Story:** As the plugin, I need to run enhancements after base generation as a dedicated "refiner" step so that users can apply multiple variations without re-running SD.
- **Acceptance Criteria:**
  - [ ] `postprocess_image()` applies enhancements using configured presets
  - [ ] Preset overrides inherit from user's current settings or use explicit values
  - [ ] Store enhanced files in `OUTPUT_DIR/enhanced/{hash}_enhanced_{preset}.png`
- **Notes:** Enhancement can run inline with user's generation—no separate worker needed

---

### 3. Deduplication & Job Management

#### US-P008: Hash-Based Deduplication (Plugin)
**Priority:** High  
**Complexity:** Small  

- **Story Title:** Image Duplicate Detection (Plugin Mode)
- **User Story:** As the plugin, I want to detect duplicate images so that redundant processing is avoided.
- **Acceptance Criteria:**
  - [ ] MD5 hash computed from image content bytes (32-char hex string)
  - [ ] Full hash used in all file naming and identification
  - [ ] Duplicate detection happens before queuing
  - [ ] Duplicates logged at DEBUG level with no job created
- **Notes:** Hash format: `d41d8cd98f00b204e9800998ecf8427e`

#### US-P009: Job Queue Management (Plugin)
**Priority:** High  
**Complexity:** Medium  

- **Story Title:** Ordered Job Queue Processing (Plugin Mode)
- **User Story:** As the plugin, I need a single ordered queue to buffer jobs so that processing can be managed efficiently within SD's execution context.
- **Acceptance Criteria:**
  - [ ] Jobs buffered in single ordered queue with fields: `id`, `hash`, `payload`, `status`
  - [ ] Queue is bounded and non-blocking for clipboard monitoring
  - [ ] Job status transitions: `pending_resize` → `ready_for_sd` → `done`
- **Notes:** Jobs flow linearly through states; no loops

---

### 4. Image Processing Pipeline (Plugin)

#### US-P010: Input Normalization (Plugin)
**Priority:** High  
**Complexity:** Small  

- **Story Title:** Job Record Normalization (Plugin Mode)
- **User Story:** As the plugin, I need to normalize inputs into a unified job record so that all processing follows the same workflow inside SD.
- **Acceptance Criteria:**
  - [ ] Extract payload from input (clipboard, file, URL)
  - [ ] Compute hash for deduplication
  - [ ] Check against existing hashes
  - [ ] Create normalized job record with status
- **Notes:** Normalized format: `{id, hash, payload, status}`

#### US-P011: SD-Compliant Image Resizing (Plugin)
**Priority:** High  
**Complexity:** Medium  

- **Story Title:** Aspect-Ratio-Preserving Resize Using SD Constraints
- **User Story:** As the plugin, I want images resized to SD-compliant dimensions so that they maintain quality while meeting target dimensions.
- **Acceptance Criteria:**
  - [ ] Resize preserves aspect ratio
  - [ ] Dimensions are multiples of 8 using SD's logic: `w = (orig_w + 7) // 8 * 8`
  - [ ] Original image saved if `DISABLE_PROCESSED_STORAGE=false`
  - [ ] Processed image saved with `_processed.png` suffix
- **Notes:** Output folders defined by custom variables; format configurable via `IMAGE_FORMAT`

---

### 5. Preset Management

#### US-P012: Preset-Based Enhancement (Plugin)
**Priority:** Medium  
**Complexity:** Large  

- **Story Title:** Image Enhancement with SD Presets (Plugin Mode)
- **User Story:** As a user, I want to apply different Stable Diffusion presets via the plugin so that I can generate multiple variations without leaving the UI.
- **Acceptance Criteria:**
  - [ ] Load presets from `.preset/` folder (JSON files) inside extension directory
  - [ ] Support `SD_PRESET_NAMES=ALL` or comma-separated list
  - [ ] One output file per active preset in `enhanced/` folder
  - [ ] Filename pattern: `{hash}_enhanced_{preset_name}.png`
- **Notes:** Preset names sanitized for filesystem; flat directory structure

#### US-P013: Dynamic Preset Reloading (Plugin)
**Priority:** Medium  
**Complexity:** Medium  

- **Story Title:** Hot Reload of SD Presets (Plugin Mode)
- **User Story:** As a user, I want to update presets without restarting Stable Diffusion so that configuration changes take effect immediately.
- **Acceptance Criteria:**
  - [ ] File watcher monitors `.preset/*.json` for changes
  - [ ] On change, reload preset payloads from disk
  - [ ] Next image processed uses new configuration
  - [ ] Fallback to polling if `watchdog>=2.0.0` unavailable
- **Notes:** Requires watchdog library for real-time detection

---

### 6. Output Management (Plugin)

#### US-P014: Standardized Folder Structure (Plugin)
**Priority:** High  
**Complexity:** Small  

- **Story Title:** Organized Output Directory Layout (Plugin Mode)
- **User Story:** As a user, I want outputs stored in a standardized folder structure so that files are easy to locate and manage within SD.
- **Acceptance Criteria:**
  - [ ] `clipboard/` for raw images (`{hash}.png`)
  - [ ] `processed/` with `_original.png` and `_processed.png`
  - [ ] `enhanced/` with `{hash}_enhanced_{preset_name}.png`
  - [ ] `.preset/` for JSON configurations
- **Notes:** No subdirectories in enhanced/; all files flat structure

#### US-P015: DRY Run Mode (Plugin)
**Priority:** Low  
**Complexity:** Small  

- **Story Title:** Dry Run Processing (Plugin Mode)
- **User Story:** As a developer, I want to test the plugin without saving files so that I can validate configuration safely.
- **Acceptance Criteria:**
  - [ ] When `DRY_RUN=true`, no images are written to disk
  - [ ] All processing steps executed except file writes
  - [ ] Processing results logged for verification
- **Notes:** Useful for testing without consuming storage

---

### 7. Re-processing & Recovery (Plugin)

#### US-P016: Missing Enhancement Scan (Plugin)
**Priority:** Medium  
**Complexity:** Medium  

- **Story Title:** Automatic Detection of Missing Enhanced Images (Plugin Mode)
- **User Story:** As a user, I want the plugin to detect missing enhanced outputs so that interrupted or incomplete processing is recovered automatically.
- **Acceptance Criteria:**
  - [ ] Periodic scan when `CHECK_MISSING_ENHANCED=true`
  - [ ] Scan interval configurable via `CHECK_INTERVAL` (default 60s)
  - [ ] For each clipboard image, check if all preset outputs exist
  - [ ] If any missing, enqueue with status="pending_resize"
- **Notes:** Re-processing starts at "pending_resize"; no feedback loop from enhanced/

#### US-P017: Dead Letter Queue (DLQ) (Plugin)
**Priority:** High  
**Complexity:** Medium  

- **Story Title:** Error Handling with DLQ (Plugin Mode)
- **User Story:** As the plugin, I need to capture permanently failed jobs so that they don't block processing and can be reviewed manually.
- **Acceptance Criteria:**
  - [ ] Jobs failing after max retries moved to DLQ
  - [ ] DLQ files include original job record + last error message
  - [ ] Failed jobs don't cause system-wide failure
- **Notes:** Manual inspection and possible re-ingestion allowed

---

### 8. UI & User Experience (Plugin)

#### US-P018: Inline Script Integration
**Priority:** Medium  
**Complexity:** Small  

- **Story Title:** No New Windows—Inline Script Integration
- **User Story:** As a user, I want enhancements to appear as an inline script under SD's Scripts tab so that the plugin feels natural and doesn't create UI clutter.
- **Acceptance Criteria:**
  - [ ] Plugin extends `scripts.Script` base class
  - [ ] Appears in Scripts dropdown without creating new windows
  - [ ] Presets displayed as radio buttons or dropdown
  - [ ] Status panel shows last processed hash and counts

#### US-P019: Manual Reprocess Button (Plugin)
**Priority:** Medium  
**Complexity:** Small  

- **Story Title:** Manual Reprocessing Trigger (Plugin Mode)
- **User Story:** As a user, I want to manually trigger reprocessing of clipboard images so that I can recover from interrupted runs.
- **Acceptance Criteria:**
  - [ ] Toggle in script options: "Check for missing enhancements on run"
  - [ ] Button to force full re-scan
  - [ ] Status panel updates with scan results

---

### 9. Error Handling & Reliability (Plugin)

#### US-P020: Timeout Management (Plugin)
**Priority:** High  
**Complexity:** Small  

- **Story Title:** Configurable Operation Timeouts (Plugin Mode)
- **User Story:** As a user, I want operations to have configurable timeouts so that slow or hung processes don't freeze the UI.
- **Acceptance Criteria:**
  - [ ] SD API connection timeout (default 360s)
  - [ ] SD API request timeout (default 600s)
  - [ ] Job processing timeout per job (default 600s)
  - [ ] Timeout exceeded → error logged, other work continues
- **Notes:** Non-critical errors don't abort entire run

#### US-P021: Critical vs Non-Critical Error Classification (Plugin)
**Priority:** High  
**Complexity:** Medium  

- **Story Title:** Graceful Error Handling (Plugin Mode)
- **User Story:** As the plugin, I need to distinguish critical from non-critical errors so that failures are handled appropriately within SD.
- **Acceptance Criteria:**
  - [ ] Critical error → cancel all pending jobs, raise fatal exception, log full stack trace
  - [ ] Non-critical error → continue processing other items, log error with stack trace
  - [ ] Examples of non-critical: single preset SD failure, network timeout per request
- **Notes:** Critical: unhandled exceptions, resource exhaustion, output directory inaccessible

---

## Recommended Implementation Order

### MVP (Minimum Viable Product)
1. **US-P008** Hash-Based Deduplication (foundation for all processing)
2. **US-P010** Input Normalization (job record format)
3. **US-P011** SD-Compliant Image Resizing (core functionality)
4. **US-P009** Job Queue Management (orchestration)
5. **US-P014** Standardized Folder Structure (output organization)
6. **US-P017** Dead Letter Queue (error handling)

### Phase 2: SD Integration
7. **US-P004** Internal API Integration (no external calls—core to plugin mode)
8. **US-P005** Pipeline State Preservation (ensures compatibility)
9. **US-P018** Inline Script Integration (UI discoverability)

### Phase 3: Clipboard Monitoring & Enhancement
10. **US-P001** Clipboard Image Monitoring (primary use case)
11. **US-P007** Postprocessor/Enhancer Integration (main feature)
12. **US-P012** Preset-Based Enhancement (enables variation generation)

### Phase 4: Recovery & Advanced Features
13. **US-P016** Missing Enhancement Scan (recovery mechanism)
14. **US-P003** URL-Based Image Input (extension of input sources)
15. **US-P021** Critical/Non-Critical Error Classification (robustness)

### Nice-to-Have (Post-MVP)
16. Advanced monitoring and metrics
17. Web UI for configuration

---

## Dependencies & Technical Notes

| Feature | Dependencies |
|---------|--------------|
| Clipboard Monitoring | Platform-specific APIs (Windows: pywin32, macOS: pbcopy/Python, Linux: xclip/xsel) |
| SD Integration | None (uses SD's existing libraries: PIL, numpy, torch) |
| Preset Hot Reload | `watchdog>=2.0.0` for real-time detection, fallback to polling |

**Note:** Plugin mode requires **no additional Python packages** if relying only on SD's existing dependencies.

---

## Configuration Reference

### Environment Variables (for headless/Forge setups)

| Variable | Type | Default | Description |
|---------|------|---------|-------------|
| `OUTPUT_DIR` | string | `clipboard_images/` | Base directory for all outputs |
| `CLIPBOARD_POLL_INTERVAL` | float | `1.0` | Seconds between clipboard checks (min: 0.01) |
| `IMAGE_FORMAT` | string | `PNG` | Output format (PNG, JPEG, WEBP) |
| `CHECK_MISSING_ENHANCED` | boolean | `false` | Enable scanning for missing enhancements |
| `CHECK_INTERVAL` | float | `60.0` | Seconds between scans |
| `MAX_CONCURRENT_JOBS` | int | `10` | Max parallel jobs |
| `JOB_TIMEOUT_SECONDS` | float | `600.0` | Timeout per job |
| `SD_API_BASE_URL` | string | `http://127.0.0.1:7860` | URL of running SD Forge instance (fallback) |
| `SD_PRESET_NAMES` | string | `"high_quality"` | Preset names or `"ALL"` |

### Plugin-Specific Settings (via SD Settings Tab)

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `copypaste_output_dir` | string | `clipboard_images/` | Base directory for outputs |
| `copypaste_poll_interval` | float | `1.0` | Seconds between clipboard checks |
| `copypaste_check_missing` | boolean | `false` | Enable scanning for missing enhancements |
| `copypaste_check_interval` | float | `60.0` | Seconds between scans |

---

_This document provides user story coverage specifically for the copypaste2stablediffusion native plugin integration into Stable Diffusion._