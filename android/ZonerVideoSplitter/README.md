# Zoner Video Splitter (Android)

Standalone Android project stored inside the existing Zoner Offers Bot repository under `android/ZonerVideoSplitter`. It does not modify the Telegram bot entry points or Python files.

## Build
GitHub Actions workflow `.github/workflows/zoner-video-splitter-android.yml` builds a debug APK and uploads it as an artifact.

## Current alpha scope
- Offline Android app
- Select source video and output folder using Android's Storage Access Framework
- Custom clip duration in seconds
- Foreground service and notification while splitting
- MP4 stream-copy using MediaExtractor/MediaMuxer (no video re-encoding)

## Known limitations (alpha)
- Stream-copy boundaries are keyframe-dependent; clip lengths can vary around the requested duration.
- Pause/resume, cancellation controls, robust crash recovery, and broad device/codec testing are not implemented yet.
- Some source/container/codec combinations may fail. Treat this build as an early test, not production-ready.


## Version 0.5.0 — first feature batch
- Quick duration presets (30, 60, 90, 180 seconds) alongside custom duration.
- Live output-part estimate updates when the duration is edited.
- Custom output filename prefix for both original split and Shorts export.
- Filename prefix is sanitized to avoid invalid path characters.
- Existing offline SAF workflow is retained; no account, cloud upload, or paid API is added.

## 100-feature delivery plan
The requested 100-feature scope will be delivered in tested batches rather than represented by non-working placeholder buttons. This first batch is the foundation. Advanced rendering, batch queue, presets/history, trimming/audio tools, backgrounds, watermark, thumbnail tools, and optional on-device AI remain pending until implemented and tested. Build success alone does not establish compatibility on every phone; physical-device testing is still required.


## Version 0.6.0 — export format controls
- Shorts Maker now supports portrait 9:16, square 1:1, landscape 16:9 and custom output dimensions.
- Output resolution presets: 480p, 720p and 1080p, plus custom dimensions (144–4096 px, even dimensions applied).
- Export frame and overlay bitmap dimensions follow the selected output dimensions.
- These are configurable render options; actual encoder support and speed depend on the source codec and phone hardware.
