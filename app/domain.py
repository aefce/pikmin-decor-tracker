"""業務規則用到的常數，集中在一處，避免散落在各層。"""

# BR-03：信心值 ≥ 0.90 自動採用，否則待確認。
CONFIDENCE_THRESHOLD = 0.90

# BR-02：上傳限制。
MIN_SCREENSHOTS = 1
MAX_SCREENSHOTS = 20
MAX_SCREENSHOT_BYTES = 5 * 1024 * 1024

PIKMIN_COLORS = ("red", "yellow", "blue", "purple", "white", "rock", "winged", "ice")
COLOR_LABELS = {
    "red": "紅色",
    "yellow": "黃色",
    "blue": "藍色",
    "purple": "紫色",
    "white": "白色",
    "rock": "岩石",
    "winged": "羽翼",
    "ice": "冰",
}


class ScanStatus:
    PROCESSING = "processing"
    NEEDS_REVIEW = "needs_review"
    COMPLETED = "completed"
    FAILED = "failed"


class ReviewStatus:
    AUTO_ACCEPTED = "auto_accepted"
    PENDING = "pending"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


# BR-06：只有這兩種狀態參與建議計算。
EFFECTIVE_REVIEW_STATUSES = (ReviewStatus.AUTO_ACCEPTED, ReviewStatus.CONFIRMED)

# 系統內建的飾品種類（模擬資料）：(id, 名稱, 地點類別, 是否受保護, 保護理由)。
# D01–D05 與 Requirements 第 9 節相同；D06 示範 BR-12 受保護飾品（活動限定）。
DECOR_TYPE_SEED = (
    ("D01", "咖啡杯", "咖啡廳", False, None),
    ("D02", "郵票", "郵局", False, None),
    ("D03", "四葉草", "公園", False, None),
    ("D04", "車票", "車站", False, None),
    ("D05", "壽司", "餐廳", False, None),
    ("D06", "活動貼紙", "活動限定", True, "活動限定飾品，之後很難再取得"),
)
