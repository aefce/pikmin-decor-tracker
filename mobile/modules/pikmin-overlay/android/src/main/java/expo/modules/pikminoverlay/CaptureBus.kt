package expo.modules.pikminoverlay

/** 一次擷取的結果：依擷取順序排列的截圖檔案 URI。 */
data class CaptureResult(val frames: List<String>, val reachedLimit: Boolean) {
  fun toMap(): Map<String, Any?> = mapOf("frames" to frames, "reachedLimit" to reachedLimit)
}

/**
 * Service 與 JS 模組之間的傳遞站。
 * Service 完成擷取後放入結果；JS 用 consume() 取走，取走後清空，避免同一批截圖被上傳兩次。
 */
object CaptureBus {
  private var last: CaptureResult? = null

  @Volatile
  var listener: ((CaptureResult) -> Unit)? = null

  @Synchronized
  fun publish(result: CaptureResult) {
    last = result
    listener?.invoke(result)
  }

  @Synchronized
  fun consume(): CaptureResult? {
    val result = last
    last = null
    return result
  }
}
