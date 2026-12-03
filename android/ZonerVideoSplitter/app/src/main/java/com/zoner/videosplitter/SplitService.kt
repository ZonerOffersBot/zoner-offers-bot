package com.zoner.videosplitter

import android.app.*
import android.content.Intent
import android.media.MediaExtractor
import android.media.MediaFormat
import android.media.MediaMuxer
import android.net.Uri
import android.os.IBinder
import android.provider.DocumentsContract
import android.util.Log
import androidx.documentfile.provider.DocumentFile
import java.nio.ByteBuffer

class SplitService : Service() {
    companion object {
        const val ACTION_START = "com.zoner.videosplitter.START"
        const val EXTRA_VIDEO = "video"
        const val EXTRA_FOLDER = "folder"
        const val EXTRA_SECONDS = "seconds"
        private const val CHANNEL = "split_progress"
        private const val NOTIFICATION = 41
    }
    override fun onBind(intent: Intent?): IBinder? = null
    override fun onCreate() {
        super.onCreate()
        val manager = getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(NotificationChannel(CHANNEL, "Video splitting", NotificationManager.IMPORTANCE_LOW))
    }
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action != ACTION_START) { stopSelf(); return START_NOT_STICKY }
        startForeground(NOTIFICATION, notification("Preparing video…"))
        val input = Uri.parse(intent.getStringExtra(EXTRA_VIDEO)!!)
        val folder = Uri.parse(intent.getStringExtra(EXTRA_FOLDER)!!)
        val seconds = intent.getLongExtra(EXTRA_SECONDS, 60L)
        Thread {
            try { split(input, folder, seconds) }
            catch (e: Exception) { Log.e("ZonerSplitter", "Split failed", e); update("Error: ${e.message}") }
            finally { stopForeground(STOP_FOREGROUND_REMOVE); stopSelf() }
        }.start()
        return START_NOT_STICKY
    }
    private fun notification(message: String): Notification =
        Notification.Builder(this, CHANNEL).setContentTitle("Zoner Video Splitter").setContentText(message)
            .setSmallIcon(android.R.drawable.stat_sys_download).setOngoing(true).build()
    private fun update(message: String) { getSystemService(NotificationManager::class.java).notify(NOTIFICATION, notification(message)) }

    private fun split(source: Uri, folderUri: Uri, seconds: Long) {
        val extractor = MediaExtractor()
        extractor.setDataSource(this, source, null)
        val tracks = (0 until extractor.trackCount).filter { i ->
            val mime = extractor.getTrackFormat(i).getString(MediaFormat.KEY_MIME) ?: ""
            mime.startsWith("video/") || mime.startsWith("audio/")
        }
        require(tracks.isNotEmpty()) { "No audio/video tracks found" }
        val formats = tracks.associateWith { extractor.getTrackFormat(it) }
        val durationUs = tracks.mapNotNull { formats[it]?.let { f -> if (f.containsKey(MediaFormat.KEY_DURATION)) f.getLong(MediaFormat.KEY_DURATION) else null } }.maxOrNull() ?: 0L
        require(durationUs > 0) { "Video duration unavailable" }
        val folder = DocumentFile.fromTreeUri(this, folderUri) ?: error("Cannot access output folder")
        val buffer = ByteBuffer.allocate(4 * 1024 * 1024)
        val info = android.media.MediaCodec.BufferInfo()
        var part = 1
        var startUs = 0L
        while (startUs < durationUs) {
            val endUs = minOf(startUs + seconds * 1_000_000L, durationUs)
            val file = folder.createFile("video/mp4", "Part_%03d.mp4".format(part)) ?: error("Cannot create output file")
            val pfd = contentResolver.openFileDescriptor(file.uri, "rw") ?: error("Cannot open output file")
            val muxer = MediaMuxer(pfd.fileDescriptor, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4)
            val map = tracks.associateWith { muxer.addTrack(formats[it]!!) }
            muxer.start()
            extractor.seekTo(startUs, MediaExtractor.SEEK_TO_PREVIOUS_SYNC)
            while (true) {
                val track = extractor.sampleTrackIndex
                if (track < 0) break
                val time = extractor.sampleTime
                if (time >= endUs) break
                if (track in map) {
                    buffer.clear()
                    val size = extractor.readSampleData(buffer, 0)
                    if (size < 0) break
                    info.set(0, size, (time - startUs).coerceAtLeast(0L), extractor.sampleFlags)
                    muxer.writeSampleData(map[track]!!, buffer, info)
                }
                if (!extractor.advance()) break
            }
            muxer.stop(); muxer.release(); pfd.close()
            update("Created Part_%03d.mp4".format(part))
            part++; startUs = endUs
        }
        extractor.release()
        update("Completed: ${part - 1} clips saved")
    }
}
