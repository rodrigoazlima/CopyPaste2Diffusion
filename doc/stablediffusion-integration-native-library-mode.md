# Integration Guide: Stable Diffusion Plugin (Native Library Mode)  
**Target Platforms:** AUTOMATIC1111 WebUI (v1.6+), SD Forge (latest stable)  
**Goal:** Embed the `copypaste2stablediffusion` image processing pipeline *as a plugin*—no external API calls, full control over generation pipeline, and seamless integration with existing UI/module infrastructure.

---

## 1. Overview

This document describes how to integrate the copypaste2stablediffusion functionality **directly into Stable Diffusion’s execution stack**, using native library hooks—not HTTP API calls—so that:

- The system runs *inside* the same process as the UI (no network latency, no serialization overhead)
- All generation logic respects SD’s internal state management (seeds, prompts, CFG, samplers, VAEs, etc.)
- Existing extensions, presets, and scripts remain compatible
- Users can trigger image enhancements from UI, CLI, or background tasks—without re-launching

---

## 2. Integration Points

The plugin operates at **two key layers** of the SD execution stack:

| Layer | Role | Plugin Responsibility |
|-------|------|------------------------|
| **Preprocess / Input Hook** | Intercept input images before they enter the img2img / inpainting pipeline | Normalize, resize, and prepare candidate images using SD’s *own* resolution constraints (multiples of 8) and orientation logic |
| **Postprocessor / Enhancer** | Run after base generation — or as a dedicated “refiner” step | Apply optional enhancements using configured presets *without* altering original image reference; preserve hash-to-output mapping |

> 🔍 **Key Principle**: Do not rewrite SD’s core—leverage its abstractions (`scripts.Script`, `processing.Processed`, `images.save_image`, etc.)

---

## 3. Required Architectural Adaptations

### 3.1 Replace External API with Internal Pipeline Calls

Instead of calling `/sdapi/v1/img2img`, integrate via:

| Existing SD Concept | Plugin Use |
|---------------------|------------|
| `scripts.Script` base class | Extend for custom processing stage (e.g., `EnhancementScript`) |
| `process_images()` wrapper | Wrap with pre-checks: dedup, resize, hash validation |
| `Processed.images`, `info` metadata | Augment with enhancement metadata (`preset_name`, `source_hash`, `status`) |
| `images.save_image()` hook | Intercept to store enhanced files in `enhanced/{hash}_enhanced_{preset}.png` |

> ✅ **No new endpoints, no HTTP server** — all calls stay within Python interpreter.

### 3.2 Align with SD’s Image Pipeline Semantics

Ensure compatibility by respecting:

| SD Constraint | Plugin Behavior |
|---------------|-----------------|
| Dimensions must be multiples of 8 | Use *identical* resizing logic: `w = (orig_w + 7) // 8 * 8`, etc. — no padding overrides |
| img2img accepts `init_images` list (PIL or base64) | Pass resized PIL Images directly (no conversion) |
| CFG, sampler, steps, prompt override support | Presets define these as *overrides* to user’s current settings (or inherit from main pipeline) |
| VAE / Hypernetwork / ControlNet context | Preserve active modules — do not reset unless explicitly requested |

---

## 4. Plugin Module Structure

Place plugin files under:

```
extensions/copypaste2stablediffusion/
├── scripts/
│   └── copypaste2sd.py          # Main extension script (extends Script class)
├── lib/
│   ├── dedup_store.py           # In-memory or Redis-backed hash set (configurable)
│   ├── image_utils.py           # Resize, orientation detection (mirrors SD’s utils if possible)
│   └── preset_loader.py         # JSON preset parser + hot reload (via watchdog fallback)
├── ui/
│   ├── copypaste_tab.html       # Optional: new tab in UI for monitoring / reprocess controls
│   └── script.js                # JS hooks to trigger background scans or clipboard paste
└── .preset/                     # Preset configs shipped with extension
```

> ✅ **No requirements.txt required** if relying only on SD’s existing dependencies (PIL, numpy, etc.)

---

## 5. Execution Flow in Plugin Mode

### 5.1 Trigger Paths

| Source | Integration Method |
|--------|-------------------|
| **Clipboard paste (UI)** | Use `script.py`’s `before_component()` hook to inject a hidden clipboard listener into the WebUI’s JS context; on new image, enqueue via shared queue |
| **Batch from folder** | Extend “Run” button with “Enhance missing files” option → triggers scan of `clipboard/`, re-runs full pipeline for unresolved entries |
| **CLI (Forge only)** | Add custom command: `--copypaste-enhance` — scans and enhances |
| **Manual "Reprocess"** | UI toggle in script options: "Check for missing enhancements on run" |

### 5.2 Job Lifecycle (Native)

```
User pastes image or triggers batch scan
         ▼
[Plugin dedup store] → skip if seen, else proceed
         ▼
Resized to SD-compliant dimensions using SD’s resolution helper (if available)
         ▼
Saved to `OUTPUT_DIR/clipboard/{hash}.png`
         ▼
If img2img context active:
   • Pass resized image as `init_image` into current pipeline → enhancement applied
Else:
   • Run standalone generation: clone current model state, inject prompt/preset, generate → save
```

> ✅ Enhancement can run *inline* with user’s current generation — no separate worker needed.

---

## 6. State & Persistence

| Concern | Strategy |
|--------|----------|
| **Hash tracking** | Use SD’s `shared.state.job_no` or a small in-memory LRU cache; fall back to file-backed SQLite if persistent dedup across restarts is required |
| **Preset hot reload** | Attach file watcher to `.preset/` (watchdog); on change, notify active scripts to refresh presets |
| **Output paths** | Respect `opts.outpath_samples`, but override subpaths:  
 → `/enhanced` (for generated images)  
 → `/clipboard` (raw inputs) |

> ⚠️ Avoid hardcoding paths — use `shared.opts.data.get("copypaste_output_dir", "clipboard_images")`

---

## 7. Compatibility Safeguards

| Risk | Mitigation |
|------|------------|
| SD version mismatch | Use dynamic method resolution:  
 - Check for `p.init_images` or `p.image_mask` before use  
 - Gracefully degrade if `processing.Processed` API differs |
| Multi-GPU / half-precision | Preserve model dtype — do not cast to float32 unless necessary |
| Concurrent jobs (batch + clipboard) | Use semaphore or queue bounded by `opts.batch_size`; prioritize clipboard over batch if latency-sensitive |
| UI freezes (long SD calls) | Run enhancements in background thread, update status bar via `shared.total_tqdm` or custom progress callback |

---

## 8. User Experience & UX Extensions

- **No new windows**: Enhance as *inline script* (appears under Scripts tab)
- **Presets dropdown**: Load from `.preset/`, show active presets as radio buttons
- **Status panel**: Mini table in footer: `Last processed: abc123..., 2 enhanced, 0 failed`
- **Manual reprocess button**: "Re-scan for missing enhancements"
- **Clipboard paste icon** (optional): Overlay on canvas when monitoring enabled

> ✅ Plugin should feel *natural* — like any other img2img postprocessor.

---

## 9. Deployment & Installation

1. Clone or copy `extensions/copypaste2stablediffusion/` into SD’s extension directory  
2. Restart UI (or use dev reload if supported)  
3. Enable script in Scripts dropdown: `copypaste2sd`  
4. Configure via:
   - WebUI Settings tab → new section "Clipboard to Stable Diffusion"  
   - OR environment variables (for headless/Forge-only setups)

> ✅ No manual Python path edits needed — all modules auto-imported.

---

## 10. Future-Proofing

- **Avoid internal SD imports** like `modules.sd_models.model_data`, use public APIs (`shared.sd_model`, `processing.process_images`)
- **Defer heavy logic to optional lib** — if user disables SD, plugin gracefully falls back to resize-only mode
- **Support multiple modes**:  
 • *Enhance only* (img2img-style)  
 • *Generate new from resized* (txt2img + img2img hybrid)

---

_This integration ensures the copypaste2stablediffusion functionality becomes a first-class citizen in the Stable Diffusion ecosystem—no API, no duplication, full fidelity to existing workflows._