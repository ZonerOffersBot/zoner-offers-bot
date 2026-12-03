package com.zoner.videosplitter

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.widget.*
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts

class MainActivity : ComponentActivity() {
    private var video: Uri? = null
    private var folder: Uri? = null
    private lateinit var status: TextView
    private val pickVideo = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) { video = uri; contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION); status.text = "Video selected" }
    }
    private val pickFolder = registerForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri ->
        if (uri != null) { folder = uri; contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION); status.text = "Output folder selected" }
    }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(28,36,28,24); setBackgroundColor(0xFFF5F7FB.toInt()) }
        root.addView(TextView(this).apply { text = "ZONER VIDEO SPLITTER"; textSize = 24f; setTextColor(0xFF172554.toInt()) })
        root.addView(TextView(this).apply { text = "Split videos offline • Original streams"; textSize = 14f; setPadding(0,8,0,28) })
        status = TextView(this).apply { text = "Choose a video and destination folder"; textSize = 15f; setPadding(0,12,0,16) }; root.addView(status)
        root.addView(Button(this).apply { text = "1. Select video"; setOnClickListener { pickVideo.launch(arrayOf("video/*")) } })
        root.addView(Button(this).apply { text = "2. Select output folder"; setOnClickListener { pickFolder.launch(null) } })
        val duration = EditText(this).apply { hint = "Clip duration in seconds (e.g. 60)"; inputType = 2; setText("60") }; root.addView(duration)
        root.addView(Button(this).apply {
            text = "Start splitting"
            setOnClickListener {
                val src = video; val dest = folder; val seconds = duration.text.toString().toLongOrNull()
                if (src == null || dest == null || seconds == null || seconds < 1) { status.text = "Select video, folder and a valid duration."; return@setOnClickListener }
                val intent = Intent(this@MainActivity, SplitService::class.java).apply {
                    action = SplitService.ACTION_START; putExtra(SplitService.EXTRA_VIDEO, src.toString()); putExtra(SplitService.EXTRA_FOLDER, dest.toString()); putExtra(SplitService.EXTRA_SECONDS, seconds)
                }
                startForegroundService(intent); status.text = "Splitting started. Keep notification visible for progress."
            }
        })
        root.addView(TextView(this).apply { text = "Note: stream-copy cuts may move to the nearest keyframe, so clip lengths can vary slightly. No re-encoding is performed."; textSize = 12f; setPadding(0,22,0,0) })
        setContentView(root)
    }
}
