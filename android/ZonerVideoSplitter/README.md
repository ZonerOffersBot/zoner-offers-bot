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
