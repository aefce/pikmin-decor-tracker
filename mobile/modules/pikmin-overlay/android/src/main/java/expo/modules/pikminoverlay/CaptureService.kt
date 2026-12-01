package expo.modules.pikminoverlay

import android.annotation.SuppressLint
import android.app.Activity
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.drawable.GradientDrawable
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.ImageReader
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.os.IBinder
import android.os.Looper
import android.util.TypedValue
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.widget.LinearLayout
import android.widget.TextView
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import java.io.File
import java.io.FileOutputStream
import kotlin.math.abs

/**
 * 前景服務：持有螢幕擷取（MediaProjection），並在遊戲上方顯示懸浮泡泡。
 *
 * 泡泡操作：點一下開始擷取 → 玩家慢慢捲動皮克敏清單 → 再點一下「完成」。
 * 擷取時每隔一段時間取一張畫面，畫面有明顯變化才存檔，最多 20 張（後端 BR-02 上限）。
 * 只讀取畫面，不會點擊或操作遊戲。
 */
class CaptureService : Service() {
  companion object {
    const val EXTRA_RESULT_CODE = "resultCode"
    const val EXTRA_RESULT_DATA = "resultData"
    const val ACTION_STOP = "expo.modules.pikminoverlay.STOP"

    private const val CHANNEL_ID = "pikmin_capture"
    private const val NOTIFICATION_ID = 4201
    private const val MAX_FRAMES = 20
    private const val CAPTURE_INTERVAL_MS = 700L
    // 縮圖平均亮度差超過這個值，才視為「畫面已捲動」而存一張新截圖。
    private const val CHANGE_THRESHOLD = 6f

    @Volatile
    var isRunning = false
      private set
  }

  private val mainHandler = Handler(Looper.getMainLooper())
  private lateinit var captureThread: HandlerThread
  private lateinit var captureHandler: Handler

  private var projection: MediaProjection? = null
  private var virtualDisplay: VirtualDisplay? = null
  private var imageReader: ImageReader? = null
  private var screenWidth = 0
  private var screenHeight = 0

  private var windowManager: WindowManager? = null
  private var bubble: LinearLayout? = null
  private var bubbleLabel: TextView? = null
  private var bubbleCount: TextView? = null

  @Volatile
  private var capturing = false
  private val frames = mutableListOf<String>()
  private var lastSignature: FloatArray? = null
  private var sessionDir: File? = null
  private var finished = false

  override fun onBind(intent: Intent?): IBinder? = null

  override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
    if (intent?.action == ACTION_STOP) {
      finish(deliver = false)
      return START_NOT_STICKY
    }
    if (isRunning) return START_NOT_STICKY

    // Android 14+：必須先以 mediaProjection 類型進入前景，才能取得 MediaProjection。
    ServiceCompat.startForeground(
      this,
      NOTIFICATION_ID,
      buildNotification(),
      if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION else 0
    )

    val resultCode = intent?.getIntExtra(EXTRA_RESULT_CODE, Activity.RESULT_CANCELED) ?: Activity.RESULT_CANCELED
    val data: Intent? = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
      intent?.getParcelableExtra(EXTRA_RESULT_DATA, Intent::class.java)
    } else {
      @Suppress("DEPRECATION")
      intent?.getParcelableExtra(EXTRA_RESULT_DATA)
    }
    if (resultCode != Activity.RESULT_OK || data == null) {
      finish(deliver = false)
      return START_NOT_STICKY
    }

    captureThread = HandlerThread("pikmin-capture").apply { start() }
    captureHandler = Handler(captureThread.looper)

    val manager = getSystemService(MediaProjectionManager::class.java)
    val mp = manager.getMediaProjection(resultCode, data)
    if (mp == null) {
      finish(deliver = false)
      return START_NOT_STICKY
    }
    projection = mp
    // 必須在 createVirtualDisplay 之前註冊；使用者停止分享或螢幕上鎖時會呼叫 onStop。
    mp.registerCallback(object : MediaProjection.Callback() {
      override fun onStop() {
        mainHandler.post { finish(deliver = frames.isNotEmpty()) }
      }
    }, mainHandler)

    windowManager = getSystemService(WindowManager::class.java)
    readScreenSize()
    val reader = ImageReader.newInstance(screenWidth, screenHeight, PixelFormat.RGBA_8888, 2)
    imageReader = reader
    // 一次同意只能建立一個 VirtualDisplay，整個服務期間重複使用。
    virtualDisplay = mp.createVirtualDisplay(
      "pikmin-capture",
      screenWidth,
      screenHeight,
      resources.displayMetrics.densityDpi,
      DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR,
      reader.surface,
      null,
      captureHandler
    )

    showBubble()
    isRunning = true
    return START_NOT_STICKY
  }

  override fun onDestroy() {
    finish(deliver = false)
    super.onDestroy()
  }

  // ---------- 擷取 ----------

  private fun startCapturing() {
    frames.clear()
    lastSignature = null
    sessionDir = File(cacheDir, "pikmin-captures/${System.currentTimeMillis()}").apply { mkdirs() }
    capturing = true
    updateBubble()
    captureHandler.post(captureTick)
  }

  private val captureTick: Runnable = object : Runnable {
    override fun run() {
      if (!capturing) return
      try {
        captureFrameIfChanged()
      } catch (e: Exception) {
        // 結束擷取時 ImageReader 可能已關閉；略過這一張即可。
        return
      }
      if (synchronized(frames) { frames.size } >= MAX_FRAMES) {
        mainHandler.post { finish(deliver = true, reachedLimit = true) }
        return
      }
      captureHandler.postDelayed(this, CAPTURE_INTERVAL_MS)
    }
  }

  private fun captureFrameIfChanged() {
    val reader = imageReader ?: return
    val image = try {
      reader.acquireLatestImage()
    } catch (e: IllegalStateException) {
      null
    } ?: return

    val bitmap = try {
      val plane = image.planes[0]
      val pixelStride = plane.pixelStride
      val rowPadding = plane.rowStride - pixelStride * image.width
      // rowStride 可能大於寬度，先建立含填充的 Bitmap 再裁切。
      val padded = Bitmap.createBitmap(image.width + rowPadding / pixelStride, image.height, Bitmap.Config.ARGB_8888)
      padded.copyPixelsFromBuffer(plane.buffer)
      if (rowPadding == 0) padded else Bitmap.createBitmap(padded, 0, 0, image.width, image.height).also { padded.recycle() }
    } finally {
      image.close()
    }

    val signature = signatureOf(bitmap)
    val previous = lastSignature
    if (previous == null || difference(signature, previous) > CHANGE_THRESHOLD) {
      val dir = sessionDir ?: return
      val file = File(dir, String.format("frame-%02d.jpg", frames.size + 1))
      FileOutputStream(file).use { bitmap.compress(Bitmap.CompressFormat.JPEG, 85, it) }
      synchronized(frames) { frames.add("file://${file.absolutePath}") }
      lastSignature = signature
      mainHandler.post { updateBubble() }
    }
    bitmap.recycle()
  }

  /** 把畫面縮成 16×32 的灰階數值，用來判斷畫面是否已經捲動。 */
  private fun signatureOf(bitmap: Bitmap): FloatArray {
    val small = Bitmap.createScaledBitmap(bitmap, 16, 32, true)
    val pixels = IntArray(16 * 32)
    small.getPixels(pixels, 0, 16, 0, 0, 16, 32)
    small.recycle()
    return FloatArray(pixels.size) { i ->
      val c = pixels[i]
      (Color.red(c) * 0.299f + Color.green(c) * 0.587f + Color.blue(c) * 0.114f)
    }
  }

  private fun difference(a: FloatArray, b: FloatArray): Float {
    var sum = 0f
    for (i in a.indices) sum += abs(a[i] - b[i])
    return sum / a.size
  }

  // ---------- 結束 ----------

  private fun finish(deliver: Boolean, reachedLimit: Boolean = false) {
    if (finished) return
    finished = true
    capturing = false
    isRunning = false

    if (::captureHandler.isInitialized) captureHandler.removeCallbacksAndMessages(null)
    virtualDisplay?.release()
    virtualDisplay = null
    imageReader?.close()
    imageReader = null
    projection?.stop()
    projection = null
    if (::captureThread.isInitialized) captureThread.quitSafely()
    removeBubble()

    val captured = synchronized(frames) { frames.toList() }
    if (deliver && captured.isNotEmpty()) {
      CaptureBus.publish(CaptureResult(captured, reachedLimit))
      openApp()
    }

    ServiceCompat.stopForeground(this, ServiceCompat.STOP_FOREGROUND_REMOVE)
    stopSelf()
  }

  /** 擷取完成後回到小幫手，讓 App 上傳截圖並顯示建議。 */
  private fun openApp() {
    val launch = packageManager.getLaunchIntentForPackage(packageName) ?: return
    launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_REORDER_TO_FRONT)
    startActivity(launch)
  }

  // ---------- 懸浮泡泡 ----------

  @SuppressLint("ClickableViewAccessibility")
  private fun showBubble() {
    val wm = windowManager ?: return
    val size = dp(64)

    val view = LinearLayout(this).apply {
      orientation = LinearLayout.VERTICAL
      gravity = Gravity.CENTER
      background = GradientDrawable().apply {
        shape = GradientDrawable.OVAL
        setColor(Color.parseColor("#2F7D3A"))
      }
      elevation = dp(6).toFloat()
    }
    val label = TextView(this).apply {
      setTextColor(Color.WHITE)
      setTextSize(TypedValue.COMPLEX_UNIT_SP, 13f)
      gravity = Gravity.CENTER
    }
    val count = TextView(this).apply {
      setTextColor(Color.parseColor("#CFE8CB"))
      setTextSize(TypedValue.COMPLEX_UNIT_SP, 10f)
      gravity = Gravity.CENTER
    }
    view.addView(label)
    view.addView(count)

    val params = WindowManager.LayoutParams(
      size,
      size,
      WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
      WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS,
      PixelFormat.TRANSLUCENT
    ).apply {
      gravity = Gravity.TOP or Gravity.START
      x = screenWidth - size - dp(12)
      y = screenHeight / 2
    }

    // 拖曳移動泡泡；移動距離很小時視為點擊。
    var downX = 0f
    var downY = 0f
    var startX = 0
    var startY = 0
    var dragged = false
    view.setOnTouchListener { v, event ->
      when (event.action) {
        MotionEvent.ACTION_DOWN -> {
          downX = event.rawX; downY = event.rawY
          startX = params.x; startY = params.y
          dragged = false
          true
        }
        MotionEvent.ACTION_MOVE -> {
          val dx = event.rawX - downX
          val dy = event.rawY - downY
          if (abs(dx) > dp(6) || abs(dy) > dp(6)) dragged = true
          if (dragged) {
            params.x = startX + dx.toInt()
            params.y = startY + dy.toInt()
            wm.updateViewLayout(v, params)
          }
          true
        }
        MotionEvent.ACTION_UP -> {
          if (!dragged) onBubbleTapped()
          true
        }
        else -> false
      }
    }

    wm.addView(view, params)
    bubble = view
    bubbleLabel = label
    bubbleCount = count
    updateBubble()
  }

  private fun onBubbleTapped() {
    if (capturing) {
      finish(deliver = frames.isNotEmpty())
    } else {
      startCapturing()
    }
  }

  private fun updateBubble() {
    val view = bubble ?: return
    val bg = view.background as? GradientDrawable
    if (capturing) {
      bubbleLabel?.text = "完成"
      bubbleCount?.text = "${frames.size}/$MAX_FRAMES"
      bg?.setStroke(dp(4), Color.parseColor("#F2C230"))
    } else {
      bubbleLabel?.text = "整理"
      bubbleCount?.text = "點我開始"
      bg?.setStroke(0, Color.TRANSPARENT)
    }
  }

  private fun removeBubble() {
    val view = bubble ?: return
    try {
      windowManager?.removeView(view)
    } catch (e: IllegalArgumentException) {
      // 已經移除了。
    }
    bubble = null
  }

  // ---------- 工具 ----------

  private fun readScreenSize() {
    val wm = windowManager ?: return
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
      val bounds = wm.maximumWindowMetrics.bounds
      screenWidth = bounds.width()
      screenHeight = bounds.height()
    } else {
      val metrics = resources.displayMetrics
      screenWidth = metrics.widthPixels
      screenHeight = metrics.heightPixels
    }
  }

  private fun buildNotification(): android.app.Notification {
    val manager = getSystemService(NotificationManager::class.java)
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
      manager.createNotificationChannel(
        NotificationChannel(CHANNEL_ID, "螢幕擷取", NotificationManager.IMPORTANCE_LOW)
      )
    }
    val stopIntent = PendingIntent.getService(
      this,
      0,
      Intent(this, CaptureService::class.java).setAction(ACTION_STOP),
      PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
    )
    return NotificationCompat.Builder(this, CHANNEL_ID)
      .setSmallIcon(applicationInfo.icon)
      .setContentTitle("皮克敏飾品小幫手")
      .setContentText("懸浮泡泡已開啟，只讀取畫面，不會操作遊戲")
      .setOngoing(true)
      .addAction(0, "關閉", stopIntent)
      .build()
  }

  private fun dp(value: Int): Int =
    TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, value.toFloat(), resources.displayMetrics).toInt()
}
