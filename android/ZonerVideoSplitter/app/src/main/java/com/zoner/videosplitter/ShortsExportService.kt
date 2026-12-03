package com.zoner.videosplitter

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.net.Uri
import android.os.IBinder
import android.os.Handler
import android.os.Looper
import android.util.Log
import androidx.documentfile.provider.DocumentFile
import androidx.media3.common.MediaItem
import androidx.media3.common.util.UnstableApi
import androidx.media3.effect.BitmapOverlay
import androidx.media3.effect.OverlayEffect
import androidx.media3.effect.Presentation
import androidx.media3.transformer.Composition
import androidx.media3.transformer.EditedMediaItem
import androidx.media3.transformer.Effects
import androidx.media3.transformer.ExportException
import androidx.media3.transformer.ExportResult
import androidx.media3.transformer.Transformer
import java.io.File
import java.io.FileInputStream
import java.util.Locale

@UnstableApi
class ShortsExportService : Service() {
    companion object {
        const val ACTION_EXPORT = "com.zoner.videosplitter.SHORTS_EXPORT"
        const val EXTRA_VIDEO = "video"
        const val EXTRA_FOLDER = "folder"
        const val EXTRA_SECONDS = "seconds"
        const val EXTRA_PREFIX = "prefix"
        const val EXTRA_CAPTION = "caption"
        const val EXTRA_SHOW_PART = "show_part"
        const val EXTRA_FILE_PREFIX = "file_prefix"
        const val EXTRA_ASPECT = "aspect"
        const val EXTRA_RESOLUTION = "resolution"
        const val EXTRA_WIDTH = "width"
        const val EXTRA_HEIGHT = "height"
        private const val CHANNEL = "zoner_shorts_export"
        private const val NOTIFICATION_ID = 72
    }

    private val main = Handler(Looper.getMainLooper())
    private var source: Uri? = null
    private var destination: DocumentFile? = null
    private var durationMs = 0L
    private var clipMs = 60_000L
    private var nextStartMs = 0L
    private var part = 1
    private var totalParts = 1
    private var prefix = "PART"
    private var filePrefix = "Part"
    private var outputWidth = 1080
    private var outputHeight = 1920
    private var caption = ""
    private var showPart = true
    private var activeTransformer: Transformer? = null
    private var cancelled = false

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        getSystemService(NotificationManager::class.java).createNotificationChannel(
            NotificationChannel(CHANNEL, "Shorts export", NotificationManager.IMPORTANCE_LOW)
        )
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action != ACTION_EXPORT) {
            stopSelf()
            return START_NOT_STICKY
        }
        startForeground(NOTIFICATION_ID, notification("Preparing Shorts export…"))
        try {
            source = Uri.parse(intent.getStringExtra(EXTRA_VIDEO) ?: error("Video missing"))
            val folderUri = Uri.parse(intent.getStringExtra(EXTRA_FOLDER) ?: error("Folder missing"))
            destination = DocumentFile.fromTreeUri(this, folderUri) ?: error("Output folder unavailable")
            clipMs = intent.getLongExtra(EXTRA_SECONDS, 60L).coerceAtLeast(1L) * 1000L
            prefix = intent.getStringExtra(EXTRA_PREFIX)?.trim()?.take(18)?.ifBlank { "PART" } ?: "PART"
            caption = intent.getStringExtra(EXTRA_CAPTION)?.trim()?.take(100) ?: ""
            showPart = intent.getBooleanExtra(EXTRA_SHOW_PART, true)
            filePrefix = intent.getStringExtra(EXTRA_FILE_PREFIX)?.trim()?.take(32)?.ifBlank { "Part" } ?: "Part"
            val aspectMode = intent.getIntExtra(EXTRA_ASPECT, 0)
            val resolutionMode = intent.getIntExtra(EXTRA_RESOLUTION, 2)
            val base = when (resolutionMode) { 0 -> 480; 1 -> 720; else -> 1080 }
            val dimensions = when (aspectMode) {
                1 -> base to base
                2 -> (base * 16 / 9) to base
                3 -> intent.getIntExtra(EXTRA_WIDTH, 1080) to intent.getIntExtra(EXTRA_HEIGHT, 1920)
                else -> base to (base * 16 / 9)
            }
            outputWidth = if (resolutionMode == 3 || aspectMode == 3) intent.getIntExtra(EXTRA_WIDTH, dimensions.first) else dimensions.first
            outputHeight = if (resolutionMode == 3 || aspectMode == 3) intent.getIntExtra(EXTRA_HEIGHT, dimensions.second) else dimensions.second
            require(outputWidth in 144..4096 && outputHeight in 144..4096) { "Custom dimensions must be between 144 and 4096 pixels" }
            if (outputWidth % 2 != 0) outputWidth--
            if (outputHeight % 2 != 0) outputHeight--
            cancelled = false
            Thread {
                try {
                    val retriever = android.media.MediaMetadataRetriever()
                    retriever.setDataSource(this, source)
                    durationMs = retriever.extractMetadata(android.media.MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull()
                        ?: error("Cannot read video duration")
                    retriever.release()
                    totalParts = ((durationMs + clipMs - 1) / clipMs).toInt().coerceAtLeast(1)
                    main.post { exportNext() }
                } catch (e: Exception) {
                    Log.e("ZonerShorts", "Unable to prepare export", e)
                    main.post { fail(e.message ?: "Unable to read video") }
                }
            }.start()
        } catch (e: Exception) {
            fail(e.message ?: "Invalid export settings")
        }
        return START_NOT_STICKY
    }

    private fun exportNext() {
        if (cancelled) return
        if (nextStartMs >= durationMs) {
            finish("Export complete • $totalParts video(s) saved")
            return
        }
        val start = nextStartMs
        val end = minOf(start + clipMs, durationMs)
        val label = String.format(Locale.US, "%s %03d", prefix, part)
        val overlayBitmap = Bitmap.createBitmap(outputWidth, outputHeight, Bitmap.Config.ARGB_8888)
        val sx = outputWidth / 1080f
        val sy = outputHeight / 1920f
        val scale = minOf(sx, sy)
        val canvas = Canvas(overlayBitmap)
        canvas.scale(sx, sy)
        val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.WHITE
            textAlign = Paint.Align.CENTER
            textSize = 66f
            setShadowLayer(8f, 2f, 3f, Color.BLACK)
            typeface = android.graphics.Typeface.create("sans-serif-bold", android.graphics.Typeface.BOLD)
        }
        if (showPart) {
            val bounds = RectF(290f, 70f, 790f, 190f)
            paint.color = 0x99000000.toInt()
            canvas.drawRoundRect(bounds, 34f, 34f, paint)
            paint.color = Color.WHITE
            canvas.drawText(label, 540f, 150f, paint)
        }
        if (caption.isNotBlank()) {
            paint.textSize = 52f
            paint.color = 0xB9000000.toInt()
            canvas.drawRoundRect(RectF(65f, 1650f, 1015f, 1845f), 28f, 28f, paint)
            paint.color = Color.WHITE
            val words = caption.split(" ")
            var line = ""
            var y = 1730f
            for (word in words) {
                val candidate = if (line.isEmpty()) word else "$line $word"
                if (paint.measureText(candidate) > 850f && line.isNotEmpty()) {
                    canvas.drawText(line, 540f, y, paint)
                    y += 62f
                    line = word
                } else line = candidate
            }
            if (line.isNotEmpty() && y < 1830f) canvas.drawText(line, 540f, y, paint)
        }
        val overlay = BitmapOverlay.createStaticBitmapOverlay(overlayBitmap)
        val clip = MediaItem.ClippingConfiguration.Builder()
            .setStartPositionMs(start)
            .setEndPositionMs(end)
            .build()
        val item = MediaItem.Builder().setUri(source!!).setClippingConfiguration(clip).build()
        val effects = Effects(
            emptyList(),
            listOf(
                Presentation.createForWidthAndHeight(outputWidth, outputHeight, Presentation.LAYOUT_SCALE_TO_FIT),
                OverlayEffect(listOf(overlay))
            )
        )
        val edited = EditedMediaItem.Builder(item).setEffects(effects).build()
        val temp = File(cacheDir, "zoner_part_%03d.mp4".format(part))
        if (temp.exists()) temp.delete()
        update("Rendering $label • $part of $totalParts")
        activeTransformer = Transformer.Builder(this)
            .addListener(object : Transformer.Listener {
                override fun onCompleted(composition: Composition, exportResult: ExportResult) {
                    try {
                        val safePrefix = filePrefix.replace(Regex("[^A-Za-z0-9_-]"), "_").ifBlank { "Part" }
                        val name = "%s_%03d.mp4".format(safePrefix, part)
                        val output = destination?.createFile("video/mp4", name) ?: error("Cannot create $name")
                        contentResolver.openOutputStream(output.uri, "w")?.use { out ->
                            FileInputStream(temp).use { input -> input.copyTo(out) }
                        } ?: error("Cannot write output clip")
                        temp.delete()
                        overlayBitmap.recycle()
                        nextStartMs = end
                        part++
                        update("Saved $name • ${part - 1} of $totalParts")
                        exportNext()
                    } catch (e: Exception) {
                        temp.delete()
                        fail(e.message ?: "Could not save exported clip")
                    }
                }

                override fun onError(composition: Composition, exportResult: ExportResult, exportException: ExportException) {
                    temp.delete()
                    overlayBitmap.recycle()
                    Log.e("ZonerShorts", "Transformer export failed", exportException)
                    fail(exportException.message ?: "Video export failed on this device")
                }
            })
            .build()
        activeTransformer!!.start(edited, temp.absolutePath)
    }

    private fun notification(message: String): Notification =
        Notification.Builder(this, CHANNEL)
            .setContentTitle("Zoner Video Splitter")
            .setContentText(message)
            .setSmallIcon(android.R.drawable.stat_sys_download)
            .setOngoing(true)
            .build()

    private fun update(message: String) {
        getSystemService(NotificationManager::class.java).notify(NOTIFICATION_ID, notification(message))
    }

    private fun finish(message: String) {
        update(message)
        stopForeground(STOP_FOREGROUND_DETACH)
        stopSelf()
    }

    private fun fail(message: String) {
        update("Export failed: $message")
        stopForeground(STOP_FOREGROUND_DETACH)
        stopSelf()
    }

    override fun onDestroy() {
        cancelled = true
        try { activeTransformer?.cancel() } catch (_: Exception) {}
        super.onDestroy()
    }
}
