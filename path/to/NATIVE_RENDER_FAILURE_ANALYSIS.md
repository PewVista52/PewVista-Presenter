# NATIVE_RENDER_FAILURE_ANALYSIS.md

Purpose: explain why the previous native (OBS-free) secondary display engine lagged, buffered, and paused, and propose a minimal replacement that keeps OBS as a fallback.

Status: analysis and design only. No source code was changed.

Evidence key:
- **[CODE]** confirmed in source code or git history.
- **[HYPOTHESIS]** plausible from the design, not measured. Needs a profiling run before it is trusted.

---

## 0. What the previous engine was

- File: `native_display.py` (1230 lines at commit `9d29b52^`). Deleted in commit `9d29b52`. A live test script, `scripts/native_display_live_test.py`, was also deleted in that commit. [CODE]
- Class: `NativeDisplayController` (`native_display.py`, line 71 in the old file). It was created by `MirrorDisplayController` when the Secondary Screen backend was `"native"`. [CODE]
- Threads it used: a render worker thread per request (`_drain_render_requests` and `_render_worker`, old file lines 397–451), a video pump thread (`NativeVideoPump`, line 1106), hot-image and default-background warm-up threads (lines 243, 262), and the Tk thread for the output window. [CODE]
- Current state: `mirror.py` line 60 sets `SECONDARY_BACKEND_OBS`. `get_secondary_output_backend` (line 67) always returns OBS, and a saved `"native"` value resolves to OBS. [CODE]

The deleted commit message was only the agent-session label, so the history does not explain the removal in words. The reasons below are inferred from the code. [HYPOTHESIS for the removal reason]

---

## 1. Most likely causes (ranked)

| Rank | Cause | Evidence | Symptom it produces |
|---|---|---|---|
| 1 | Full-resolution per-frame compositing in Python for video | Video pump composes every frame at output size: `Image.fromarray`, `ImageOps.fit` BILINEAR to monitor size, `alpha_composite` for overlay, watermark draw, then `convert("RGB")`. Lines ~1110–1170 and ~615–657 of the old file. [CODE] | Frame drops, uneven timing, pauses |
| 2 | Decoder output scaled in Pillow, not in ffmpeg | `LoopingVideoReader` scales in ffmpeg to 480×270 for previews (`video_loop.py` line 43 onward). The native path used the reader's native frame and then Pillow-resized it to the monitor size. [CODE] | CPU spike every frame |
| 3 | Pixel upload to Tk on the UI thread every frame | `_present_image` (old file line ~845) reuses a `PhotoImage` and calls `photo.paste(image)` on the Tk thread at full output resolution. The code comment says this avoids allocating a new 1080p image 24 times a second. [CODE] | UI thread stalls, tkinter freezes, input lag |
| 4 | Automatic quality step-down that restarted the pump | Old file line 1152: "Automatic step-downs restart the pump and caused repeated freezes; playback stays at native quality." Steps were `(None, (1280,720), (960,540))`, and `log_exception("native_display.video_stepdown")` was logged. [CODE] | Repeated freezes, then stuck at native quality |
| 5 | GIL contention between worker threads and Tk | Python-level work (Pillow resize, alpha composite, `tobytes`) runs on daemon threads in the same process as the Tk event loop. Only the C-level Pillow calls release the GIL. [HYPOTHESIS, needs measurement] | Main UI and Preview lag while video plays |
| 6 | Thread churn on every render request | `_drain_render_requests` starts a new `threading.Thread` for each render (old file line 418). [CODE] | Extra latency and short bursts of CPU |
| 7 | Frequent Windows window moves | The old file comment (line 509): "Setting geometry on every frame forces a Windows window move 24 times a second." It was later fixed by only setting geometry when bounds change. [CODE] | Visible stutter on the projector |
| 8 | Hardware: Ryzen 3 3200U with Vega 3 (512 MB VRAM) | Stated in project notes. Tk and Pillow run on the CPU, so every full-size frame costs CPU time. [CODE/CONTEXT] | Lower headroom at 1080p and 24 fps |

Overall: the engine did all the frame work at projector resolution in Python, on the same process as the UI, and then pushed each frame through Tk. Any slow frame stalled everything.

---

## 2. CPU bottlenecks

- Video path: per frame at 24 fps, the old code did one `fromarray`, one `ImageOps.fit` BILINEAR to output size (line 1134), one `alpha_composite` (line 651), one watermark draw (`_draw_watermark`, line 809), and one `convert("RGB")`. That is about 24 full-frame image operations per second. [CODE]
- Scroll path: the scroll tick ran at `SCROLL_FRAME_MS = 40` (25 fps) through `label.after` (old file ~line 938), redrawing the full frame each tick. [CODE]
- Static path: the static background was cached (`_static_cache_key`). Text overlays were re-rendered when text changed. [CODE]
- Watchdog and polling run on the same UI loop (`drain_ui_callback_queue` every 15 ms in `main.py`, plus the 10 s mirror watchdog and the 2 s display bounds poll). [CODE]

Rule: never do a full-resolution Pillow operation per frame on a shared-process thread.

## 3. Rendering bottlenecks

- Tk `PhotoImage` is a CPU-side bitmap in tkinter. Each `paste` copies the full 1920×1080 RGB buffer through the Tk thread. [CODE for the paste, CONTEXT for the cost]
- `label.configure(image=...)` triggers a Tk redraw of a full-screen label on each update. [HYPOTHESIS: not measured]
- The output window is a Tk `Toplevel` with a `Label`. Tk does not use GPU compositing. On Vega 3 with 512 MB VRAM this is a CPU-bound path. [CONTEXT]

## 4. Overlay bottlenecks

- The overlay is a transparent PNG rendered in Python and then alpha-composited onto the background for each frame (`_compose_overlay`, old file line 716; `_compose_frame`, line 615; `alpha_composite`, line 651). [CODE]
- Overlay rendering is shared with the Library, Display, preview, and OBS paths (`overlay_layout.py`: `fit_overlay_layout`, `render_overlay_image`, `render_bible_columns_overlay`). A change in those functions affects all four. [CODE; `ARCHITECTURE_MASTER.md` section 5.2]
- The preview overlay cache is single-entry (`preview_overlay_cache_key` / `preview_overlay_cache_image` in `mirror.py`). Any change to the cache key re-renders the whole overlay. [CODE]

## 5. Image-generation bottlenecks

- `ImageOps.fit` with LANCZOS in `mirror.py` `render_preview_pil_image` (around line 1096–1244) runs on every cache miss. The old native engine used BILINEAR for video and LANCZOS for static images, both at output size. [CODE]
- Static images were cached per size (`_static_cache_key`, old file line 702–712), but a size change or a new background forced a fresh fit and a full copy (`.copy()`). [CODE]
- GIF frames were cached up to `GIF_FRAME_CACHE_LIMIT = 240` frames at full size. At 1080p that is about 240 × 6 MB ≈ 1.4 GB of RGB data in the worst case. [CODE for the limit, arithmetic is ours]

## 6. OBS advantages (why OBS stayed the default)

- OBS renders and encodes on its own process, with its own GPU/CPU scheduling. Python does not touch the projector frame. [CODE: `obs_secondary_display.py`, `SecondaryStateServer` at line 884 sends pre-encoded PNG and JSON state]
- The OBS browser source displays PNG overlays and video through Chromium, which handles decoding and scaling. [CODE: `_ensure_browser_source` at line 2166]
- Python only publishes state (`/state.json`, pre-encoded bytes per commit `ea4d67a`) and PNG overlays. The projector stays responsive even when the Python UI is busy. [CODE]
- Projector windows can be closed reliably via WM_CLOSE (`_close_projector_windows`, line 2502). [CODE]
- Fallback: `_close_projectors_via_websocket` (line 2477) toggles a scene collection. [CODE]
- Trade-off: OBS needs a separate install, a websocket connection, and port management. Two installs on one PC must not share ports (4455 installed, 4456 dev). [CODE/CONTEXT]

## 7. Design choices that must not be repeated

1. Do not composite video frames at projector resolution in Python on a background thread that shares the UI process. Keep the scaler and decoder in ffmpeg, or in a separate process.
2. Do not call `photo.paste(image)` or create new `PhotoImage` objects on the Tk thread for every video frame. Tk is not built for 24 fps full-screen bitmaps.
3. Do not start a new `threading.Thread` per render request (old `_drain_render_requests`). Use one persistent worker with a single-slot "latest wins" queue.
4. Do not step video quality down automatically by restarting the pump. Either play at a fixed resolution chosen at start, or drop frames without restarting the decoder.
5. Do not call `window.geometry()` on each frame. Set it only when bounds change.
6. Do not keep up to 240 full-size GIF frames in memory. Scale GIFs to the output size once and cap the cache by bytes.
7. Do not use `after()` loops at 25 fps to drive a full-screen label. Use a fixed cadence only when content changes, or cap at the projector refresh rate you can actually sustain.
8. Do not add a second in-process render path that duplicates OBS rendering. Keep one overlay renderer shared by the preview, Library, Display, OBS, and the native engine.

---

## 8. Minimal native engine design (proposal)

Goal: beat the previous engine on smoothness and CPU, while keeping OBS as the fallback. The design is deliberately smaller than the old 1230-line module.

### 8.1 Frame budget

- Target: 1920×1080 at 30 fps. Budget per frame: 33 ms total, of which at most 8 ms is Python work on the UI process.
- Video: 1280×720 at 30 fps as the default projector mode. Keep 1080p as an opt-in setting, since the Vega 3 is a low-spec target. [PROPOSAL]
- Static content: render once per (content, size) and then hold. Do not re-render while nothing changes.

### 8.2 Process and thread split

- Decode and scale in a child ffmpeg process (`imageio_ffmpeg`, as in `video_loop.py`). ffmpeg writes raw RGB frames at the output size to stdout. No Pillow resize per frame. [PROPOSAL]
- Overlay compositing: keep the overlay as a pre-rendered RGBA image, rendered by the existing `overlay_layout.py` functions. Cache by (text, font, size, sections). Do not re-render it per video frame. [PROPOSAL]
- The output window runs in a separate process, or a separate Tk root that receives frames over a shared memory buffer. A Tk main loop must not do pixel work. [PROPOSAL]
- A single render worker takes the latest state from a one-slot queue. Older requests are discarded. No thread is created per request. [PROPOSAL]

### 8.3 Dirty-flag update model

- Each content change sets a `dirty` flag. The output loop presents only when the flag is set, or when a video/scroll source supplies a new frame.
- Static content: one present, then idle.
- Video: one present per decoded frame, paced to the clip's fps and capped at 30 fps.
- Scroll: present at a fixed cadence, but compose the scroll window from the pre-rendered tall text image, not by redrawing the text.

### 8.4 Video reader

- A single reader per clip. Keep the standby prewarm from `LoopingVideoReader` (`_maybe_prewarm`, `_swap_to_fresh_reader`). [CODE]
- Scale in ffmpeg to the output size. Use nearest/bilinear as ffmpeg allows. [PROPOSAL]
- Late frames are dropped, not queued. Never restart the decoder to change quality. [PROPOSAL, based on causes 1 and 4]

### 8.5 Backend selection and fallback

- Keep `get_secondary_output_backend` (`mirror.py` line 67) as the single selector. Add a `native` value that is used only when the native engine passes a self-test at startup.
- If the native window fails (exception, child process dies, watchdog timeout), fall back to OBS automatically and log it.
- OBS remains the default until the native engine has passed the test plan below. [PROPOSAL]

### 8.6 Save path

- Backend settings are stored in `obs_secondary_settings.json`, which also holds the OBS websocket password. Any save must merge keys, not overwrite the file. [CODE: `save_secondary_output_backend`, mirror.py ~77–93]

---

## 9. Measurable acceptance targets

| Metric | Target | How to measure |
|---|---|---|
| Video frame cost on Python side | under 8 ms median at 1280×720 | `log_timing` around present |
| Dropped frames over 5 min video | under 1% | counter in the pump |
| UI loop max stall while video plays | under 50 ms | `drain_ui_callback_queue` timing |
| Preview responsiveness while video plays | no visible lag when clicking | manual test |
| CPU, Ryzen 3 3200U, 1280×720 video | under 35% of one core | Task Manager, 5 min |
| Fallback to OBS | automatic within 10 s when native dies | kill child process test |

Numbers are proposals. Confirm them with a profiling run before treating them as requirements.

---

## 10. Next steps (not done in this task)

1. Run a profile of the current OBS path and of the old native path, if the old code can be restored in a scratch branch. Do not change the working tree.
2. Confirm or reject cause 5 (GIL contention) with a timing log.
3. Decide Tk child process vs. separate Tk root for the output window.
4. Decide whether `tests/test_native_display.py` should be renamed. It now tests OBS-only behaviour. Ask before renaming.

## 11. Open questions for the user

- Keep OBS as the permanent fallback? (Recommended: yes.)
- Default projector resolution: 1280×720 or 1920×1080?
- Is the "SEB secondary screen" output a separate target from this engine?
