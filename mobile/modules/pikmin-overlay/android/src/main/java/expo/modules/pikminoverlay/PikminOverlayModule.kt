package expo.modules.pikminoverlay

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.media.projection.MediaProjectionConfig
import android.media.projection.MediaProjectionManager
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.core.content.ContextCompat
import expo.modules.kotlin.Promise
import expo.modules.kotlin.exception.Exceptions
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition

private const val REQUEST_SCREEN_CAPTURE = 4207

/**
 * JS 介面：
 * - canDrawOverlays / openOverlaySettings：「顯示在其他應用程式上層」權限
 * - start：請使用者同意螢幕擷取，然後啟動懸浮泡泡（CaptureService）
 * - stop / isRunning
 * - consumeLastCapture：取走最近一次擷取的截圖（取走後清空）
 * - 事件 onCaptureFinished：擷取完成時通知
 */
class PikminOverlayModule : Module() {
  private var pendingStart: Promise? = null

  private val context: Context
    get() = appContext.reactContext ?: throw Exceptions.ReactContextLost()

  override fun definition() = ModuleDefinition {
    Name("PikminOverlay")

    Events("onCaptureFinished")

    OnCreate {
      CaptureBus.listener = { result -> sendEvent("onCaptureFinished", result.toMap()) }
    }

    OnDestroy {
      CaptureBus.listener = null
    }

    Function("canDrawOverlays") {
      Settings.canDrawOverlays(context)
    }

    Function("openOverlaySettings") {
      val intent = Intent(
        Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
        Uri.parse("package:${context.packageName}")
      ).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
      context.startActivity(intent)
    }

    Function("isRunning") {
      CaptureService.isRunning
    }

    AsyncFunction("start") { promise: Promise ->
      if (!Settings.canDrawOverlays(context)) {
        promise.reject("ERR_NO_OVERLAY_PERMISSION", "請先允許「顯示在其他應用程式上層」。", null)
        return@AsyncFunction
      }
      if (CaptureService.isRunning) {
        promise.resolve(true)
        return@AsyncFunction
      }
      val activity = appContext.currentActivity
      if (activity == null) {
        promise.reject("ERR_NO_ACTIVITY", "找不到目前的畫面，請回到小幫手再試一次。", null)
        return@AsyncFunction
      }
      val manager = context.getSystemService(MediaProjectionManager::class.java)
      // 擷取整個螢幕（不是單一 App），因為要看到遊戲畫面。
      val captureIntent = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
        manager.createScreenCaptureIntent(MediaProjectionConfig.createConfigForDefaultDisplay())
      } else {
        manager.createScreenCaptureIntent()
      }
      pendingStart = promise
      activity.startActivityForResult(captureIntent, REQUEST_SCREEN_CAPTURE)
    }

    OnActivityResult { _: Activity, payload ->
      if (payload.requestCode != REQUEST_SCREEN_CAPTURE) return@OnActivityResult
      val promise = pendingStart ?: return@OnActivityResult
      pendingStart = null
      val data = payload.data
      if (payload.resultCode != Activity.RESULT_OK || data == null) {
        promise.reject("ERR_CAPTURE_DENIED", "沒有取得螢幕擷取的同意。", null)
        return@OnActivityResult
      }
      // 從前景的 Activity 啟動前景服務，符合 Android 14+ 的規定。
      val serviceIntent = Intent(context, CaptureService::class.java)
        .putExtra(CaptureService.EXTRA_RESULT_CODE, payload.resultCode)
        .putExtra(CaptureService.EXTRA_RESULT_DATA, data)
      ContextCompat.startForegroundService(context, serviceIntent)
      promise.resolve(true)
    }

    Function("stop") {
      val intent = Intent(context, CaptureService::class.java).setAction(CaptureService.ACTION_STOP)
      context.startService(intent)
    }

    Function("consumeLastCapture") {
      CaptureBus.consume()?.toMap()
    }
  }
}
