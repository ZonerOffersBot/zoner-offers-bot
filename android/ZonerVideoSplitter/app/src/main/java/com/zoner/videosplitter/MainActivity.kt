package com.zoner.videosplitter

import android.content.Intent
import android.graphics.Color
import android.net.Uri
import android.os.Bundle
import android.text.InputType
import android.view.View
import android.widget.*
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.view.setPadding
import java.util.Locale

class MainActivity : ComponentActivity() {
    private var video: Uri? = null
    private var folder: Uri? = null
    private lateinit var status: TextView
    private lateinit var mode: Spinner
    private lateinit var duration: EditText
    private lateinit var prefix: EditText
    private lateinit var caption: EditText
    private lateinit var filePrefix: EditText
    private lateinit var aspect: Spinner
    private lateinit var resolution: Spinner
    private lateinit var customWidth: EditText
    private lateinit var customHeight: EditText
    private lateinit var showSerial: CheckBox
    private lateinit var preview: VideoView
    private lateinit var estimate: TextView

    private val pickVideo = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) {
            video = uri
            contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
            preview.setVideoURI(uri)
            preview.setOnPreparedListener { player -> player.isLooping = true; preview.start() }
            status.text = "Video selected • " + (uri.lastPathSegment ?: "Ready")
            updateEstimate()
        }
    }
    private val pickFolder = registerForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri ->
        if (uri != null) {
            folder = uri
            contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
            status.text = "Output folder selected"
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = Color.rgb(10, 17, 38)
        window.navigationBarColor = Color.rgb(10, 17, 38)

        val page = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(20, 24, 20, 28)
            setBackgroundColor(Color.rgb(10, 17, 38))
        }
        page.addView(label("ZONER", 13f, 0xFF8EA5FF.toInt()))
        page.addView(label("Video Splitter", 30f, Color.WHITE))
        page.addView(label("Offline video splitting & Shorts maker", 14f, 0xFFB8C3DA.toInt()))

        val scroll = ScrollView(this)
        val content = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        scroll.addView(content)
        page.addView(scroll, LinearLayout.LayoutParams(-1, 0, 1f))

        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(16)
            setBackgroundColor(0xFF17233F.toInt())
        }
        content.addView(card, marginParams(LinearLayout.LayoutParams.MATCH_PARENT, -2, 0, 20, 0, 0))
        card.addView(label("1  •  Choose your video", 18f, Color.WHITE))
        preview = VideoView(this).apply { setBackgroundColor(Color.BLACK) }
        card.addView(preview, LinearLayout.LayoutParams(-1, 190))
        card.addView(actionButton("Choose video") { pickVideo.launch(arrayOf("video/*")) })
        card.addView(actionButton("Choose output folder") { pickFolder.launch(null) })

        val settings = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(16)
            setBackgroundColor(0xFF17233F.toInt())
        }
        content.addView(settings, marginParams(-1, -2, 0, 0, 0, 16))
        settings.addView(label("2  •  Export settings", 18f, Color.WHITE))
        settings.addView(label("Export mode", 13f, 0xFFB8C3DA.toInt()))
        mode = Spinner(this).apply {
            adapter = ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_dropdown_item, listOf("Original Split • No re-encode", "Shorts Maker • 9:16 with text"))
        }
        settings.addView(mode)
        settings.addView(label("Clip duration (seconds)", 13f, 0xFFB8C3DA.toInt()))
        duration = input("60", InputType.TYPE_CLASS_NUMBER)
        settings.addView(duration)
        val presets = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        listOf(30, 60, 90, 180).forEach { seconds ->
            presets.addView(Button(this).apply {
                text = "${seconds}s"
                isAllCaps = false
                setOnClickListener { duration.setText(seconds.toString()); updateEstimate() }
            }, LinearLayout.LayoutParams(0, -2, 1f))
        }
        settings.addView(presets)
        settings.addView(label("Custom output filename prefix", 13f, 0xFFB8C3DA.toInt()))
        filePrefix = input("Part", InputType.TYPE_CLASS_TEXT)
        settings.addView(filePrefix)
        duration.addTextChangedListener(object : android.text.TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) { updateEstimate() }
            override fun afterTextChanged(s: android.text.Editable?) {}
        })
        estimate = label("Choose a video to estimate output parts", 12f, 0xFF9EAFCE.toInt())
        settings.addView(estimate)
        settings.addView(label("Shorts serial prefix", 13f, 0xFFB8C3DA.toInt()))
        prefix = input("PART", InputType.TYPE_CLASS_TEXT)
        settings.addView(prefix)
        showSerial = CheckBox(this).apply {
            text = "Show part number on video"
            isChecked = true
            setTextColor(Color.WHITE)
        }
        settings.addView(showSerial)
        settings.addView(label("Optional caption (bottom overlay)", 13f, 0xFFB8C3DA.toInt()))
        caption = input("", InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE)
        caption.hint = "Write a short caption…"
        settings.addView(caption)
        settings.addView(label("Aspect ratio", 13f, 0xFFB8C3DA.toInt()))
        aspect = Spinner(this).apply {
            adapter = ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_dropdown_item, listOf("9:16 • Shorts / Reels", "1:1 • Square", "16:9 • Landscape", "Custom ratio"))
        }
        settings.addView(aspect)
        settings.addView(label("Output resolution", 13f, 0xFFB8C3DA.toInt()))
        resolution = Spinner(this).apply {
            adapter = ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_dropdown_item, listOf("480p • Fast", "720p • Recommended", "1080p • High", "Custom dimensions"))
            setSelection(2)
        }
        settings.addView(resolution)
        val customDimensions = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        customWidth = input("1080", InputType.TYPE_CLASS_NUMBER)
        customHeight = input("1920", InputType.TYPE_CLASS_NUMBER)
        customWidth.hint = "Width"; customHeight.hint = "Height"
        customDimensions.addView(customWidth, LinearLayout.LayoutParams(0, -2, 1f))
        customDimensions.addView(customHeight, LinearLayout.LayoutParams(0, -2, 1f))
        settings.addView(customDimensions)
        customDimensions.visibility = View.GONE
        resolution.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onNothingSelected(parent: AdapterView<*>?) {}
            override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) {
                customDimensions.visibility = if (position == 3) View.VISIBLE else View.GONE
            }
        }
        aspect.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onNothingSelected(parent: AdapterView<*>?) {}
            override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) {
                if (position == 3) customDimensions.visibility = View.VISIBLE
            }
        }

        val note = label(
            "Shorts Maker exports 1080×1920 MP4, keeps the full frame visible (no crop), and adds a serial/caption overlay. This requires re-encoding and can take longer. Empty canvas areas are black in this build.",
            12f, 0xFFB8C3DA.toInt()
        )
        note.setPadding(4, 12, 4, 12)
        settings.addView(note)

        val run = actionButton("START EXPORT") { startExport() }
        run.setBackgroundColor(0xFF526DFF.toInt())
        run.setTextColor(Color.WHITE)
        content.addView(run, marginParams(-1, 58, 0, 0, 0, 14))

        status = label("Ready • Select a video and output folder", 14f, 0xFFB8C3DA.toInt())
        content.addView(status)
        content.addView(label("Zoner Video Splitter • Files stay on your device", 11f, 0xFF7284A6.toInt()))
        setContentView(page)

        mode.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onNothingSelected(parent: AdapterView<*>?) {}
            override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) {
                val shorts = position == 1
                prefix.visibility = if (shorts) View.VISIBLE else View.GONE
                caption.visibility = if (shorts) View.VISIBLE else View.GONE
                showSerial.visibility = if (shorts) View.VISIBLE else View.GONE
                note.visibility = if (shorts) View.VISIBLE else View.GONE
            }
        }
    }

    private fun startExport() {
        val src = video
        val dest = folder
        val seconds = duration.text.toString().toLongOrNull()
        if (src == null || dest == null || seconds == null || seconds < 1) {
            status.text = "Select a video, output folder and valid duration."
            return
        }
        try {
            if (mode.selectedItemPosition == 0) {
                val intent = Intent(this, SplitService::class.java).apply {
                    action = SplitService.ACTION_START
                    putExtra(SplitService.EXTRA_VIDEO, src.toString())
                    putExtra(SplitService.EXTRA_FOLDER, dest.toString())
                    putExtra(SplitService.EXTRA_SECONDS, seconds)
                    putExtra(SplitService.EXTRA_PREFIX, filePrefix.text.toString())
                }
                startForegroundService(intent)
                status.text = "Original split started • Stream-copy mode"
            } else {
                val intent = Intent(this, ShortsExportService::class.java).apply {
                    action = ShortsExportService.ACTION_EXPORT
                    putExtra(ShortsExportService.EXTRA_VIDEO, src.toString())
                    putExtra(ShortsExportService.EXTRA_FOLDER, dest.toString())
                    putExtra(ShortsExportService.EXTRA_SECONDS, seconds)
                    putExtra(ShortsExportService.EXTRA_PREFIX, prefix.text.toString())
                    putExtra(ShortsExportService.EXTRA_CAPTION, caption.text.toString())
                    putExtra(ShortsExportService.EXTRA_SHOW_PART, showSerial.isChecked)
                    putExtra(ShortsExportService.EXTRA_FILE_PREFIX, filePrefix.text.toString())
                    putExtra(ShortsExportService.EXTRA_ASPECT, aspect.selectedItemPosition)
                    putExtra(ShortsExportService.EXTRA_RESOLUTION, resolution.selectedItemPosition)
                    putExtra(ShortsExportService.EXTRA_WIDTH, customWidth.text.toString().toIntOrNull() ?: 1080)
                    putExtra(ShortsExportService.EXTRA_HEIGHT, customHeight.text.toString().toIntOrNull() ?: 1920)
                }
                startForegroundService(intent)
                status.text = "Shorts export started • 9:16 render in progress"
            }
        } catch (e: Exception) {
            status.text = "Could not start export: ${e.message ?: "Unknown error"}"
        }
    }

    private fun updateEstimate() {
        val src = video ?: return
        val seconds = duration.text.toString().toLongOrNull()?.coerceAtLeast(1) ?: 60L
        try {
            val retriever = android.media.MediaMetadataRetriever()
            retriever.setDataSource(this, src)
            val ms = retriever.extractMetadata(android.media.MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() ?: 0L
            retriever.release()
            val count = if (ms > 0) (ms + seconds * 1000 - 1) / (seconds * 1000) else 0
            estimate.text = if (count > 0) String.format(Locale.US, "Estimated output: %d parts", count) else "Duration unavailable"
        } catch (_: Exception) {
            estimate.text = "Duration estimate unavailable"
        }
    }

    private fun input(value: String, type: Int) = EditText(this).apply {
        setText(value)
        inputType = type
        setTextColor(Color.WHITE)
        setHintTextColor(0xFF8293B2.toInt())
        setPadding(12, 8, 12, 8)
        setBackgroundColor(0xFF243454.toInt())
    }

    private fun label(textValue: String, size: Float, color: Int) = TextView(this).apply {
        text = textValue
        textSize = size
        setTextColor(color)
        setPadding(0, 6, 0, 10)
    }

    private fun actionButton(textValue: String, click: () -> Unit) = Button(this).apply {
        text = textValue
        isAllCaps = false
        setOnClickListener { click() }
    }

    private fun marginParams(w: Int, h: Int, l: Int, t: Int, r: Int, b: Int) =
        LinearLayout.LayoutParams(w, h).apply { setMargins(l, t, r, b) }
}
