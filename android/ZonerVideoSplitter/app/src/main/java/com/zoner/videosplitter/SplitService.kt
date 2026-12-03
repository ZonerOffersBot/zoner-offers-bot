package com.zoner.videosplitter

import android.app.*
import android.content.Intent
import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import android.media.MediaMuxer
import android.net.Uri
import android.os.IBinder
import android.util.Log
import androidx.documentfile.provider.DocumentFile
import java.nio.ByteBuffer

class SplitService : Service() {
    companion object {
        const val ACTION_START = "com.zoner.videosplitter.START"
        const val EXTRA_VIDEO = "video"
        const val EXTRA_FOLDER = "folder"
        const val EXTRA_SECONDS = "seconds"
        const val EXTRA_PREFIX = "file_prefix"
        private const val CHANNEL = "split_progress"
        private const val NOTIFICATION = 41
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        val manager = getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(
            NotificationChannel(CHANNEL, "Video splitting", NotificationManager.IMPORTANCE_LOW)
        )
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action != ACTION_START) {
            stopSelf()
            return START_NOT_STICKY
        }

        startForeground(NOTIFICATION, notification("Preparing video…"))
        val videoValue = intent.getStringExtra(EXTRA_VIDEO)
        val folderValue = intent.getStringExtra(EXTRA_FOLDER)
        val seconds = intent.getLongExtra(EXTRA_SECONDS, 60L)
        val prefix = intent.getStringExtra(EXTRA_PREFIX)?.trim()?.take(32)?.ifBlank { "Part" } ?: "Part"

        if (videoValue.isNullOrBlank() || folderValue.isNullOrBlank() || seconds <= 0L) {
            update("Error: video, folder, or split duration is invalid")
            stopForeground(STOP_FOREGROUND_REMOVE)
            stopSelf(startId)
            return START_NOT_STICKY
        }

        Thread {
            try {
                split(Uri.parse(videoValue), Uri.parse(folderValue), seconds, prefix)
            } catch (e: Exception) {
                Log.e("ZonerSplitter", "Split failed", e)
                update("Error: ${e.message ?: "Unable to split video"}")
            } finally {
                stopForeground(STOP_FOREGROUND_REMOVE)
                stopSelf(startId)
            }
        }.start()
        return START_NOT_STICKY
    }

    private fun notification(message: String): Notification =
        Notification.Builder(this, CHANNEL)
            .setContentTitle("Zoner Video Splitter")
            .setContentText(message)
            .setSmallIcon(android.R.drawable.stat_sys_download)
            .setOngoing(true)
            .build()

    private fun update(message: String) {
        getSystemService(NotificationManager::class.java).notify(NOTIFICATION, notification(message))
    }

    /**
     * Splits by remuxing the original encoded samples. No video/audio re-encoding is performed.
     * Stream-copy boundaries are keyframe-based, so a part may begin slightly before its
     * requested boundary. The original relative audio/video timestamps are retained.
     */
    private fun split(source: Uri, folderUri: Uri, seconds: Long, prefix: String) {
        val extractor = MediaExtractor()
        try {
            extractor.setDataSource(this, source, null)

            val tracks = (0 until extractor.trackCount).filter { index ->
                val mime = extractor.getTrackFormat(index).getString(MediaFormat.KEY_MIME) ?: ""
                mime.startsWith("video/") || mime.startsWith("audio/")
            }
            require(tracks.isNotEmpty()) { "No audio/video tracks found" }

            val formats = tracks.associateWith { extractor.getTrackFormat(it) }
            val durationUs = tracks.mapNotNull { index ->
                formats[index]?.let { format ->
                    if (format.containsKey(MediaFormat.KEY_DURATION)) {
                        format.getLong(MediaFormat.KEY_DURATION)
                    } else null
                }
            }.maxOrNull() ?: 0L
            require(durationUs > 0L) { "Video duration unavailable" }

            val folder = DocumentFile.fromTreeUri(this, folderUri)
                ?: error("Cannot access output folder")

            // IMPORTANT: MediaExtractor returns no samples until tracks are selected.
            tracks.forEach { extractor.selectTrack(it) }

            val maxInputSize = tracks.mapNotNull { index ->
                val format = formats[index] ?: return@mapNotNull null
                if (format.containsKey(MediaFormat.KEY_MAX_INPUT_SIZE)) {
                    format.getInteger(MediaFormat.KEY_MAX_INPUT_SIZE)
                } else null
            }.maxOrNull() ?: 0
            val bufferCapacity = (maxInputSize.toLong() + 1024L * 1024L)
                .coerceAtLeast(16L * 1024L * 1024L)
                .coerceAtMost(64L * 1024L * 1024L)
                .toInt()
            val buffer = ByteBuffer.allocateDirect(bufferCapacity)
            val info = MediaCodec.BufferInfo()

            val segmentLengthUs = Math.multiplyExact(seconds, 1_000_000L)
            var part = 1
            var requestedStartUs = 0L

            while (requestedStartUs < durationUs) {
                val requestedEndUs = minOf(requestedStartUs + segmentLengthUs, durationUs)
                extractor.seekTo(requestedStartUs, MediaExtractor.SEEK_TO_PREVIOUS_SYNC)

                val firstSampleTimeUs = extractor.sampleTime
                if (firstSampleTimeUs < 0L) {
                    break
                }

                val safePrefix = prefix.replace(Regex("[^A-Za-z0-9_-]"), "_").ifBlank { "Part" }
                val fileName = "%s_%03d.mp4".format(safePrefix, part)
                val outputFile = folder.createFile("video/mp4", fileName)
                    ?: error("Cannot create $fileName")
                var wroteSamples = 0
                var muxerStarted = false
                var muxer: MediaMuxer? = null

                try {
                    contentResolver.openFileDescriptor(outputFile.uri, "rw")?.use { pfd ->
                        muxer = MediaMuxer(
                            pfd.fileDescriptor,
                            MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4
                        )
                        val trackMap = tracks.associateWith { index ->
                            muxer!!.addTrack(formats[index]!!)
                        }
                        muxer!!.start()
                        muxerStarted = true

                        while (true) {
                            val trackIndex = extractor.sampleTrackIndex
                            if (trackIndex < 0) break

                            val sampleTimeUs = extractor.sampleTime
                            if (sampleTimeUs < 0L || sampleTimeUs >= requestedEndUs) break

                            if (trackIndex in trackMap) {
                                buffer.clear()
                                val sampleSize = extractor.readSampleData(buffer, 0)
                                if (sampleSize < 0) break
                                require(sampleSize <= buffer.capacity()) {
                                    "A media sample is larger than the safe buffer. Try a lower-resolution source."
                                }

                                // Use one shared segment origin; never clamp negative PTS to zero.
                                // Clamping caused multiple samples to receive identical timestamps,
                                // which can make the resulting MP4 unplayable.
                                val presentationTimeUs = sampleTimeUs - firstSampleTimeUs
                                require(presentationTimeUs >= 0L) { "Invalid media timestamp" }

                                info.set(0, sampleSize, presentationTimeUs, extractor.sampleFlags)
                                muxer!!.writeSampleData(trackMap[trackIndex]!!, buffer, info)
                                wroteSamples++
                            }

                            if (!extractor.advance()) break
                        }

                        if (wroteSamples > 0) {
                            muxer!!.stop()
                        }
                    } ?: error("Cannot open output file descriptor for $fileName")
                } catch (e: Exception) {
                    outputFile.delete()
                    throw e
                } finally {
                    if (muxerStarted && wroteSamples == 0) {
                        // An empty MP4 is not a valid completed clip.
                        outputFile.delete()
                    }
                    try {
                        muxer?.release()
                    } catch (releaseError: Exception) {
                        Log.w("ZonerSplitter", "Muxer release failed", releaseError)
                    }
                }

                if (wroteSamples == 0) {
                    outputFile.delete()
                    break
                }

                update("Created $fileName")
                part++
                requestedStartUs = requestedEndUs
            }

            update("Completed: ${part - 1} playable clip(s) saved")
        } finally {
            extractor.release()
        }
    }
}
