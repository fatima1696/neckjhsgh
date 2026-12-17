# Neck Cracking & Vertebral Artery Dissection — Hybrid Blender 4.2 Cycles 3D + Playwright 2D Pipeline (EN + ES)

Combines the exact strengths of **Blender 4.2 LTS Cycles** (true 3D anatomy, lighting, animated cervical spine twist, 3-layer arterial dissection cutaway, tumbling fibrin-wrapped thrombus clot, dimming 3D neuron network) with **Playwright + HTML5 Canvas 2D** (editorial angiogram risk scan, 6-card emergency symptom grid, and transparent word-locked captions), driven by an **audio-first per-beat `timeline.json`**.

## Architecture
1. **Job 1 (`audio`)**: Generates sentence-varied TTS per beat (`edge-tts` with `gTTS`/`espeak-ng` fallback), aligns exact word timestamps with `faster-whisper`, computes non-overlapping frame ranges in `timeline_<lang>.json`, and mixes layered procedural SFX into `master_audio_<lang>.wav`.
2. **Job 2A (`render-blender-3d`)**: 7 parallel GitHub Actions runners each render one 3D Cycles shot (`AgX - Punchy`, `OPENIMAGEDENOISE`, `HORIZONTAL` 9:16 sensor fit).
3. **Job 2B (`render-playwright-2d`)**: Runs in parallel with Blender to render the 2 dedicated 2D editorial shots (`risk_angiogram_2d`, `emergency_symptoms_2d`) plus a single lossless transparent `ui_overlay.mov` (`qtrle` ARGB) containing word-locked captions, progress bar, and lower-third anatomical badges.
4. **Job 3 (`merge`)**: Concatenates all 9 shots in order, composites `ui_overlay.mov` with alpha transparency, and muxes `master_audio_<lang>.wav` into `output/neck-cracking-hybrid-<lang>.mp4`.

## How to Run on GitHub
1. Extract `neck-cracking-hybrid-3d-2d.zip` using **7-Zip / WinRAR / `unzip`** and push via `git push`.
2. Open **Actions → Render Neck Cracking Hybrid (Blender 4.2 Cycles 3D + Playwright 2D) → Run workflow**.
3. Run **`preview`** first (`540×960`, ~3 min) to verify every 3D & 2D shot quickly, then run **`hd`** (`1080×1920`, ~12–15 min) for your final upload.
