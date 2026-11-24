# NATIVE_RENDER_ENGINE_V2.md

Purpose: design a new native (OBS-free) secondary display engine that avoids every failure recorded for the previous engine, while keeping OBS available as a fallback.

Status: design only. No code is written in this document and no source file is changed. Every number and choice here is a proposal until it is profiled on the target hardware.

Inputs used:
- [ARCHITECTURE_MASTER.md](./ARCHITECTURE_MASTER.md)
- [DISPLAY_SYSTEM.md](./DISPLAY_SYSTEM.md)
- [NATIVE_RENDER_FAILURE_ANALYSIS.md](./NATIVE_RENDER_FAILURE_ANALYSIS.md) (sections 7 to 9 are the baseline)
- [NATIVE_DISPLAY_MIGRATION.md](./NATIVE_DISPLAY_MIGRATION.md)

Evidence key:
- **[CODE]** confirmed in source or git history.
- **[PROPOSAL]** a design choice made in this document.
- **(unverified)** a claim not yet checked by a test or profile.

Hard rules for this design (from the request):
1. No Pillow rendering per frame.
2. No full-screen `PhotoImage` updates.
3. No image regeneration loops.
4. No render-thread explosion (no thread per request).
5. GPU acceleration where it is possible and proven.
6. OBS stays available as the fallback.

---

## 1. Architecture

### 1.1 Goals and non-goals

- Goals: smooth 720p video and static slides on a projector, with the Python UI still responsive while video plays. Low CPU on a Ryzen 3 3200U. OBS stays usable.
- Non-goals: 4K output, a new overlay renderer, a new licence or watermark system, and changes to the saved queue format in `display_bridge.py`.

### 1.2 Process layout [PROPOSAL]

| Process | Owns | Does not own |
|---|---|---|
| Main app process (Tk UI, existing) | Control UI, preview, state, overlay pre-rendering requests, licence watermark text | Any per-frame pixel work for the projector |
| Render worker (thread inside the main process, see section 3) | Building RGBA overlay and static background images through the existing `overlay_layout.py` functions | Video decoding, projector presentation |
| Video child process (one ffmpeg per clip) | Decoding and scaling video to the output size, emitting raw frames | Overlay compositing (done in the presenter, see section 5) |
| Output presenter process (new, separate from the main Tk process) | Owning the projector window, receiving frames, blitting them | Reading settings, licence data, or the installed copy's data |

Why a separate output process [PROPOSAL]: the old engine put the projector window on the same Tk thread as the control UI, so any pixel work stalled the UI (failure analysis section 1, causes 3 and 5). A separate presenter process means a stall in the presenter cannot freeze the control UI, and the reverse is also true.

Open choice (see section 10): whether the presenter uses a Tk `Toplevel` in its own process, or a plain Win32 window with a GDI blit. Both are in section 3.

### 1.3 Backend selection and fallback [PROPOSAL, extends existing code]

- `get_secondary_output_backend` in `mirror.py` (line 67) stays the only selector. Today it always returns OBS and ignores any saved value [CODE].
- A new `native` value is accepted only after the native engine passes a start-up self-test: presenter starts, acknowledges a test frame, and reports a heartbeat.
- Automatic fallback: if the presenter process dies, stops heartbeating for more than 3 seconds, or the video child exits unexpectedly, the controller switches to OBS, logs the reason with `log_exception`, and shows a single notice. Target: the switch completes within 10 seconds (matches the acceptance target in failure analysis section 9).
- OBS stays the default until the native engine passes the test plan in [NATIVE_DISPLAY_MIGRATION.md](./NATIVE_DISPLAY_MIGRATION.md) section 7.
- The callback contract is unchanged. The `MirrorDisplayController` talks to the secondary output only through the callbacks listed in [NATIVE_DISPLAY_MIGRATION.md](./NATIVE_DISPLAY_MIGRATION.md) section 1: `render`, `set_background`, `set_overlay`, `set_content`, `set_hot_backgrounds`, `set_visible`, `close`, `is_alive`, `state_poll_age`, `warm_up`. The V2 engine implements the same set, so `mirror.py` does not need a second rendering path.

### 1.4 Settings and data isolation

- Backend settings stay in `obs_secondary_settings.json`. That file also holds the OBS websocket password, so every save must merge keys, not overwrite the file [CODE: `save_secondary_output_backend`, `mirror.py` lines 77 to 93].
- The presenter reads only the dev `Data\` folder and never the installed copy's `C:\ProgramData\The Light Ministries` [CONTEXT].
- The presenter must not open OBS ports 4455 or 4456. It has no OBS dependency at all.

---

## 2. Rendering pipeline

### 2.1 Layers [PROPOSAL]

The projector image is built from three layers, composited once per change, not once per frame:

1. Background layer: a single RGB image at output size. Built once per (background file, output size). Stored in the presenter as an uncompressed buffer.
2. Video or animation layer: optional. Produced by the video child process (section 4). Only present when the current slide is a video or GIF.
3. Overlay layer: a single RGBA image containing text, the Bible column layout, and the watermark. Built once per content change (section 5). Stored with alpha so it can be placed over the background or video without a Python-side composite per frame.

Composition is done in the presenter. The presenter uses one blend per presented frame at most, and the blend is done by the native GDI or the GPU path (section 3.3), not by Pillow.

Static slide path: render background and overlay once, present once, then idle until the next change. No timer runs while nothing changes [PROPOSAL, based on failure analysis section 8.3].

Video slide path: the child process produces RGB frames at output size. The presenter composites the RGBA overlay on each frame using the presenter blit path. If the slide has no overlay, the frame is shown as-is.

Scroll path: the scroll text is pre-rendered once as a tall RGBA image. The presenter moves a window over it by changing the source offset. Text is not re-rendered during scrolling [PROPOSAL, based on failure analysis section 2 scroll path].

### 2.2 Rules that the pipeline must follow

- No Pillow `ImageOps.fit`, `alpha_composite`, `convert`, or `ImageDraw` call on a per-frame path. Pillow may be used only when a content change builds a new static image, and only on the render worker.
- No `PhotoImage` for the projector. The presenter owns the pixels, not Tk.
- Presents happen only on a dirty flag or a new video frame (section 3.4).

---

## 3. Thread model

### 3.1 Threads and processes [PROPOSAL]

| Name | Kind | Count | Purpose | Blocking allowed? |
|---|---|---|---|---|
| Control UI thread | Main Tk thread of the app | 1 | Clicks, preview, state changes | Must never wait on the presenter or video child |
| Render worker | Thread in main process | 1, persistent | Builds background and overlay images on content change | Yes, it is the only thread allowed to do Pillow work |
| Frame reader | Thread in main process | 1 per active video child | Reads raw frames from the child's stdout into a slot | Yes, it is the only reader of that pipe |
| Presenter main loop | Presenter process main thread | 1 | Receives messages, presents frames, sends heartbeat | Must not do decoding or Pillow work |
| Presenter pacer | Presenter process timer or loop | 1 | Calls present at 30 fps max when a frame is ready | No |
| Video child | Child process (ffmpeg) | 1 per clip, plus at most 1 standby | Decode and scale to output size | Owns its own threads |

Limits:
- Total Python threads in the main process from this engine: at most 3 (render worker, one frame reader, and a prewarm helper that exists only during a clip change). This replaces the per-request thread spawn in the old engine [CODE: `_drain_render_requests`, `native_display.py` old lines 397 to 451 at commit `9d29b52^`].
- Total child processes: at most 2 ffmpeg processes at any time (the active clip and one standby). This matches `LoopingVideoReader` prewarm [CODE: `video_loop.py` lines 130 and 150].

### 3.2 Request handling

- The control UI writes the latest desired state into one slot. Older unhandled states are overwritten ("latest wins"). No queue grows.
- The render worker takes the slot when it is free. It builds the images it needs, and when finished it posts one message to the presenter.
- The render worker never calls Tk. Results go to the presenter through a message channel, not through `after()` on the Tk thread.

### 3.3 Output path

Option A (preferred for a first version) [PROPOSAL]: a Win32 window in the presenter process, created with `ctypes`, using GDI `StretchDIBits`-style blits from a shared buffer. The presenter does one blit per presented frame and no pixel arithmetic in Python. Status: (unverified) whether GDI blits at 1280×720 at 30 fps stay under the frame budget on this CPU.

Option B: a Tk `Toplevel` in its own process with a `Canvas`, drawing a pre-scaled image. Rejected as the default because it reuses the path that failed (failure analysis section 7, rule 2), unless profiling shows Option A is not feasible.

Option C: a GPU presenter using Direct3D or a similar API. Not chosen for version 1. A GPU path is only useful if it is proven on the Vega 3 driver. (unverified) that the Vega 3 driver gives a stable Direct3D path from Python without extra dependencies. Any new dependency must be cleared against the licence question in section 10.

Required output rules, for any option:
- Set window geometry only when the projector bounds change, never per frame [CODE: old comment, `native_display.py` line 509; failure analysis cause 7].
- Use one present per frame, with frame buffers reused (no allocation per frame).

### 3.4 Dirty flag and pacing

- A dirty flag marks that the presenter must redraw. It is set by a new background, overlay, or video frame.
- Static slides: one present after the dirty flag, then no presents until the next change.
- Video: presents are paced to the clip's frame rate, capped at 30 fps. If the next frame is late, the presenter shows the most recent frame and drops the late one. It never waits or restarts the decoder [PROPOSAL, based on failure analysis section 7, rules 1 and 4].
- Scroll: presents at 30 fps while scrolling. Scrolling stops when the dirty flag clears.

---

## 4. Video pipeline

### 4.1 Decode and scale [PROPOSAL]

- One child ffmpeg process per clip. It decodes and scales to the output size inside ffmpeg, so the Python process never resizes a full frame [CODE for the preview case: `video_loop.py` line 43 scales to 480×270 inside ffmpeg; the same technique applies at output size].
- The child writes raw RGB frames to a pipe at the output size. Frame size is fixed for the clip, so the reader can use a fixed-size buffer.
- Output size default: 1280×720. 1920×1080 is opt-in only (open question in section 10).
- Frame rate: capped at 30 fps in the ffmpeg filter chain. Clips at 24 or 25 fps are not up-sampled.

### 4.2 Reader

- One reader thread per active child reads exactly one frame's bytes at a time into one of 3 preallocated buffers (triple buffer). The presenter takes the newest complete buffer.
- Buffers are never allocated per frame. Memory cost is in section 6.
- Late or stalled reads do not restart the child. If the child exits, the controller decides between looping the clip, using the standby child, or falling back (section 1.3).

### 4.3 Loop and swap

- Keep the standby pattern from `LoopingVideoReader`: prewarm the next child on a helper thread, then swap at the loop point [CODE: `video_loop.py` `_maybe_prewarm` line 150, `_swap_to_fresh_reader` line 165, `_wrap` line 179].
- Swap must not re-enter the frame loop or change output size mid-clip.

### 4.4 Behaviour rules

- Never step quality down by restarting the decoder [CODE: old comment `native_display.py` line 1152 explains the freezes]. Quality is chosen once at clip start.
- Audio: the native engine does not play audio in version 1 (unverified: whether the current OBS path plays clip audio; check before the native engine is switched on).
- Close: the presenter asks the child to stop, waits at most 1 second, then terminates it. This mirrors the 1-second join in `LoopingVideoReader.close` (`video_loop.py` line 246).

---

## 5. Overlay pipeline

### 5.1 Single renderer [PROPOSAL]

- All overlays come from the existing shared functions in `overlay_layout.py`: `fit_overlay_layout` (line 1027), `render_overlay_image` (line 1184), and `render_bible_columns_overlay` (line 1418). These are used today by the Library, Display, preview, and OBS paths [CODE: [ARCHITECTURE_MASTER.md](./ARCHITECTURE_MASTER.md) section 5.2].
- Signatures stay unchanged. The native engine calls them from the render worker only.
- No second overlay renderer is added. Failure analysis section 7, rule 8 applies.

### 5.2 Cache

- Cache key: text content, font family, font size, colour set, output size, and section layout. Each key maps to one RGBA image.
- Cache is byte-capped (section 6). It is an LRU with a small number of entries, not the single-entry preview cache used today [CODE: `preview_overlay_cache_key` and `preview_overlay_cache_image` in `mirror.py`]. A single entry causes a full re-render whenever the key changes.
- The watermark text comes from `get_watermark_text()` in `licensing.py` and is part of the overlay. It is drawn into the overlay image once, not on every frame [CODE: `get_watermark_text` is the source per [ARCHITECTURE_MASTER.md](./ARCHITECTURE_MASTER.md)].

### 5.3 Preview and projector sharing (unchanged behaviour)

- Preview size still comes from `get_preview_size_for_bounds` (`main.py` line 1363), the single sizing source. The native engine uses the same aspect rule and does not compute its own size.

---

## 6. Memory management

### 6.1 Arithmetic for the budget

These are simple byte counts, not measurements:

| Buffer | 1280×720 | 1920×1080 |
|---|---|---|
| RGB frame (3 bytes/pixel) | about 2.8 MB | about 6.2 MB |
| RGBA overlay (4 bytes/pixel) | about 3.7 MB | about 8.3 MB |
| Triple-buffered video frames (RGB) | about 8.3 MB | about 18.7 MB |

Old-engine comparison: the GIF cache of 240 full-size frames (`GIF_FRAME_CACHE_LIMIT = 240`) is up to about 1.4 GB at 1080p [CODE for the limit; arithmetic is ours]. V2 must not allow anything close to that.

### 6.2 Limits [PROPOSAL]

- Native engine working set target: under 600 MB at 1280×720, under 900 MB at 1920×1080, including frame buffers, overlay cache, and background cache.
- Overlay cache: byte cap of 64 MB, LRU eviction.
- Background cache: keep the current slide's background and at most 2 hot backgrounds (matches the existing `set_hot_backgrounds` callback). Byte cap of 128 MB.
- GIF: decode and pre-scale each GIF frame to output size once, store only as many frames as the byte cap allows, and loop from the cache. Do not keep a full-size frame cache of 240 entries. (Failure analysis section 7, rule 6.)
- Video: no frame history. Only the 3 triple-buffer slots and the standby child.

### 6.3 Machine budget (16 GB RAM) [PROPOSAL]

- Operating system, the Python app, Tk, and the child processes must fit within 16 GB with room for OBS if OBS is running in parallel (the dev and installed copies can run together, see [ARCHITECTURE_MASTER.md](./ARCHITECTURE_MASTER.md)).
- The native engine's share is capped at about 1 GB working set. If the cap is reached, the controller drops the oldest cache entries first, never a current frame.
- Vega 3 has 512 MB of dedicated memory per the project notes [CONTEXT]. Any GPU-side buffer must fit inside that limit. (unverified: how the 512 MB reservation interacts with shared system RAM on this APU.)

### 6.4 Lifetime rules

- Images that are no longer displayed are released on the render worker, never on the presenter's present path.
- Child processes are closed on slide change only when no clip needs them.
- No object is created per frame. Buffers are reused.

---

## 7. Performance targets

These are the base targets from [NATIVE_RENDER_FAILURE_ANALYSIS.md](./NATIVE_RENDER_FAILURE_ANALYSIS.md) section 9, tightened where the design allows. All are proposals and must be confirmed by a profile run before they become requirements.

| Metric | Target at 1280×720, 30 fps | Stretch target | How to measure |
|---|---|---|---|
| Presenter time per presented frame (median) | under 8 ms | under 5 ms | timing log around present |
| Dropped or late frames in 5 minutes of video | under 1% | under 0.5% | counter in the presenter |
| Control UI max stall while video plays | under 50 ms | under 30 ms | `drain_ui_callback_queue` timing |
| Preview click response while video plays | no visible lag | same | manual test |
| CPU for the whole app, Ryzen 3 3200U, video playing | under 35% of one core | under 25% | Task Manager, 5 minutes |
| Switch to OBS after native failure | within 10 seconds | within 5 seconds | kill the presenter during a test |
| Static slide CPU when idle | near zero, no timers | same | Task Manager, 1 minute idle |
| Memory working set of the engine | under 600 MB | under 400 MB | Task Manager |

Optional 1920×1080 target, opt-in only: 30 fps with median presenter time under 12 ms. It is not a default target for this hardware.

---

## 8. Hardware targets

### 8.1 Primary target

- CPU: AMD Ryzen 3 3200U (mobile, 4 cores, 4 threads per the public spec) (unverified: exact core and boost behaviour on this machine; check with a profile).
- GPU: AMD Radeon Vega 3 integrated graphics. Project notes say 512 MB dedicated VRAM [CONTEXT].
- RAM: 16 GB.
- Display: the projector is an external monitor. Resolution is set by the user through the Windows display bounds that the app already polls [CODE: `poll_display_bounds_changes`, `main.py` around line 4666].

### 8.2 What this means for the design

- Assume the CPU is the bottleneck. Every design rule in sections 2 to 6 avoids per-frame CPU work at output size.
- Assume the GPU cannot be relied on for fast Python-side compositing. GPU use is an option to prove (section 3.3, Option C), not a base assumption.
- Assume the presenter and the control UI compete for the same 4 threads. The separate process layout (section 1.2) keeps them from blocking each other.
- Use 720p as the default projector mode. Make 1080p opt-in only, and state that it may not hold 30 fps on this hardware.

### 8.3 GPU acceleration [PROPOSAL]

- Version 1 is CPU-presented through a blit. GPU acceleration is a later option.
- Prerequisite before any GPU path: a profile on this exact machine showing that the blit is the bottleneck. (unverified: whether the blit is a bottleneck at all.)
- GPU work must not add a dependency whose licence is unresolved (section 10).

---

## 9. Failure handling and testing summary

- Start-up self-test: presenter starts, sends a test frame, receives a heartbeat within 2 seconds, or the backend stays OBS.
- Heartbeat: every second. Missing for more than 3 seconds triggers fallback (section 1.3).
- Child failure: if the video child exits early, the controller uses the standby child once, then falls back to showing the last static frame, then falls back to OBS if it keeps failing. It never restarts the decoder in a loop.
- Test coverage to add (only behaviour this design introduces): latest-wins slot behaviour, fallback trigger on heartbeat loss, merge-save of `obs_secondary_settings.json`, and the byte cap on the overlay cache. Existing tests live in `tests\test_native_display.py` (its name is misleading; it tests OBS-only behaviour) and `tests\test_obs_secondary_display.py`. Do not rename files without asking.
- Release gate: `run_reliability_checks.bat` must keep passing. Do not publish a release from this work unless the user asks.

---

## 10. Open questions for the user

1. Keep OBS as the permanent fallback? Recommended: yes.
2. Default projector mode: 1280×720 (proposed) or 1920×1080?
3. Presenter output: GDI blit (Option A) or a Tk `Toplevel` in its own process (Option B)?
4. Any GPU path (Option C) needs a licence check on any new dependency. Confirm that new dependencies must be GPL-compatible or commercial-free before adding any.
5. Is the "SEB secondary screen" output a separate target from this engine? (It is not mapped to code yet.)
6. Should clip audio play through the native engine in version 1, or stay OBS-only?
7. Should `tests\test_native_display.py` be renamed to match its content? Ask first; do not rename on your own.

## 11. Next steps (design only, nothing done here)

1. Profile the current OBS path on the target hardware to set the real baseline (failure analysis section 10, step 1).
2. Build a timing-only spike in a scratch branch to measure the GDI blit cost at 720p (section 3.3). Do not change the working tree for this.
3. Confirm or reject the GIL-contention cause (failure analysis cause 5).
4. Answer the open questions in section 10 before writing any code.
