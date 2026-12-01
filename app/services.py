"""Service 層：所有業務規則（BR-02～BR-11）都在這裡。"""
import uuid
from dataclasses import dataclass
from itertools import groupby

from sqlalchemy.orm import Session

from . import models
from .domain import (
    COLOR_LABELS,
    CONFIDENCE_THRESHOLD,
    MAX_SCREENSHOT_BYTES,
    MAX_SCREENSHOTS,
    MIN_SCREENSHOTS,
    PIKMIN_COLORS,
    ReviewStatus,
    ScanStatus,
)
from .errors import ApiError, scan_not_found
from .recognition import RecognitionClient, RecognitionError
from .repositories import DecorTypeRepository, DetectionRepository, ScanRepository

_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_JPEG_MAGIC = b"\xff\xd8\xff"


@dataclass(frozen=True)
class UploadedScreenshot:
    filename: str
    content: bytes


class ScanService:
    def __init__(self, db: Session):
        self.scans = ScanRepository(db)
        self.detections = DetectionRepository(db)
        self.decor_types = DecorTypeRepository(db)

    @staticmethod
    def validate_screenshots(screenshots: list[UploadedScreenshot]) -> None:
        """BR-02。設計未規定多種錯誤同時發生時的順序；實作採「張數 → 格式 → 大小」。"""
        count = len(screenshots)
        if not MIN_SCREENSHOTS <= count <= MAX_SCREENSHOTS:
            raise ApiError(
                400,
                "INVALID_SCREENSHOT_COUNT",
                f"一次掃描需要 {MIN_SCREENSHOTS}–{MAX_SCREENSHOTS} 張截圖，你上傳了 {count} 張。",
                [{"field": "screenshots", "issue": str(count)}],
            )
        for i, shot in enumerate(screenshots):
            if not (shot.content.startswith(_PNG_MAGIC) or shot.content.startswith(_JPEG_MAGIC)):
                raise ApiError(
                    415,
                    "UNSUPPORTED_SCREENSHOT_TYPE",
                    f"第 {i + 1} 個檔案不是 PNG 或 JPEG，只接受 PNG 或 JPEG 截圖。",
                    [{"field": f"screenshots[{i}]", "issue": shot.filename or "unknown"}],
                )
        for i, shot in enumerate(screenshots):
            if len(shot.content) > MAX_SCREENSHOT_BYTES:
                size_mb = len(shot.content) / (1024 * 1024)
                raise ApiError(
                    413,
                    "SCREENSHOT_TOO_LARGE",
                    f"第 {i + 1} 張截圖超過 5 MB，請重新截圖或壓縮後再上傳。",
                    [{"field": f"screenshots[{i}]", "issue": f"{size_mb:.1f} MB"}],
                )

    def create_scan(self, screenshots: list[UploadedScreenshot]) -> models.Scan:
        self.validate_screenshots(screenshots)
        return self.scans.add(ScanStatus.PROCESSING, len(screenshots))

    def process_scan(self, scan_id: uuid.UUID, screenshots: list[bytes], recognizer: RecognitionClient) -> None:
        """背景執行：呼叫辨識元件，依 BR-03 寫入結果，依 BR-11 更新狀態。截圖不落地（NFR-01）。"""
        scan = self.scans.find_by_id(scan_id)
        if scan is None:
            return
        try:
            results = recognizer.recognize(screenshots)
            known_decor = self.decor_types.ids()
            for r in results:
                if r.color not in PIKMIN_COLORS or (r.decor_type_id is not None and r.decor_type_id not in known_decor):
                    raise RecognitionError(f"辨識結果不符合契約：{r}")
        except RecognitionError:
            self.scans.update_status(scan, ScanStatus.FAILED)
            return

        rows = [
            {
                "order_no": r.order,
                "color": r.color,
                "decor_type_id": r.decor_type_id,
                "confidence": r.confidence,
                "review_status": ReviewStatus.AUTO_ACCEPTED
                if r.confidence >= CONFIDENCE_THRESHOLD
                else ReviewStatus.PENDING,
            }
            for r in results
        ]
        self.detections.add_all(scan.scan_id, rows)
        has_pending = any(row["review_status"] == ReviewStatus.PENDING for row in rows)
        self.scans.update_status(scan, ScanStatus.NEEDS_REVIEW if has_pending else ScanStatus.COMPLETED)

    def get_scan(self, scan_id: uuid.UUID) -> tuple[models.Scan, int, list[models.Detection]]:
        scan = self.scans.find_by_id(scan_id)
        if scan is None:
            raise scan_not_found()
        return scan, self.detections.count_pending(scan_id), self.detections.list_by_scan(scan_id)


class ReviewService:
    def __init__(self, db: Session):
        self.scans = ScanRepository(db)
        self.detections = DetectionRepository(db)

    def review(self, scan_id: uuid.UUID, detection_id: uuid.UUID, review_status: str) -> models.Detection:
        scan = self.scans.find_by_id(scan_id)
        if scan is None:
            raise scan_not_found()
        detection = self.detections.find_in_scan(scan_id, detection_id)
        if detection is None:
            raise ApiError(404, "DETECTION_NOT_FOUND", "這次掃描中找不到這筆辨識結果。")
        # BR-04：只有 pending 可以確認，而且只能一次。
        if detection.review_status != ReviewStatus.PENDING:
            raise ApiError(
                409,
                "DETECTION_ALREADY_REVIEWED",
                f"這筆辨識結果目前是 {detection.review_status}，只有 pending 的結果可以確認。",
                [{"field": "reviewStatus", "issue": detection.review_status}],
            )
        self.detections.update_review_status(detection, review_status)
        # BR-11：最後一筆 pending 被確認後，掃描變成 completed。
        if self.detections.count_pending(scan_id) == 0:
            self.scans.update_status(scan, ScanStatus.COMPLETED)
        return detection


@dataclass(frozen=True)
class ReleaseCandidate:
    detection: models.Detection
    kept_order: int
    reason: str


@dataclass(frozen=True)
class FeedPriorityItem:
    rank: int
    detection: models.Detection
    missing_decor_count: int
    reason: str


@dataclass(frozen=True)
class ProtectedItem:
    detection: models.Detection
    reason: str


@dataclass(frozen=True)
class Advice:
    scan_id: uuid.UUID
    total_decor_types: int
    release_candidates: list[ReleaseCandidate]
    feed_priority: list[FeedPriorityItem]
    protected_items: list[ProtectedItem]


class AdviceService:
    def __init__(self, db: Session):
        self.scans = ScanRepository(db)
        self.detections = DetectionRepository(db)
        self.decor_types = DecorTypeRepository(db)

    def get_advice(self, scan_id: uuid.UUID) -> Advice:
        scan = self.scans.find_by_id(scan_id)
        if scan is None:
            raise scan_not_found()
        # BR-05：掃描必須辨識完成，且沒有 pending。
        if scan.status in (ScanStatus.PROCESSING, ScanStatus.FAILED):
            message = "掃描還在辨識中，請稍後再試。" if scan.status == ScanStatus.PROCESSING else "這次掃描辨識失敗，請重新掃描。"
            raise ApiError(409, "SCAN_NOT_READY", message, [{"field": "status", "issue": scan.status}])
        pending = self.detections.count_pending(scan_id)
        if pending > 0:
            raise ApiError(
                409,
                "PENDING_DETECTIONS",
                f"還有 {pending} 筆辨識結果待確認，請先確認後再取得建議。",
                [{"field": "pendingCount", "issue": str(pending)}],
            )

        effective = self.detections.list_effective(scan_id)  # BR-06，已依 order 排序
        total = self.decor_types.count_collectible()
        protected = [d for d in effective if d.decor_type is not None and d.decor_type.is_protected]
        normal = [d for d in effective if d not in protected]
        return Advice(
            scan_id=scan_id,
            total_decor_types=total,
            release_candidates=self._release_candidates(normal),
            feed_priority=self._feed_priority(normal, total),
            protected_items=[
                ProtectedItem(
                    detection=d,
                    reason=f"{d.decor_type.name}：{d.decor_type.protect_reason or '受保護飾品'}，不建議放生。",
                )
                for d in protected
            ],
        )

    @staticmethod
    def _release_candidates(effective: list[models.Detection]) -> list[ReleaseCandidate]:
        """BR-01 以飾品種類 × 顏色分組；BR-08 保留 order 最小者；BR-09 無飾品不放生。

        傳入的資料已排除受保護飾品（BR-12）。
        """
        decorated = [d for d in effective if d.decor_type_id is not None]
        key = lambda d: (d.decor_type_id, d.color)  # noqa: E731
        candidates: list[ReleaseCandidate] = []
        for _, group in groupby(sorted(decorated, key=lambda d: (key(d), d.order_no)), key=key):
            members = list(group)
            kept, extras = members[0], members[1:]
            for d in extras:
                reason = (
                    f"{d.decor_type.name}·{COLOR_LABELS[d.color]}共 {len(members)} 隻，"
                    f"保留最先出現的 order {kept.order_no}。"
                )
                candidates.append(ReleaseCandidate(detection=d, kept_order=kept.order_no, reason=reason))
        return sorted(candidates, key=lambda c: c.detection.order_no)

    @staticmethod
    def _feed_priority(effective: list[models.Detection], total: int) -> list[FeedPriorityItem]:
        """BR-10：依該顏色尚未收集的飾品種類數由多到少，同數時 order 小的在前。"""
        collected: dict[str, set[str]] = {}
        for d in effective:
            if d.decor_type_id is not None:
                collected.setdefault(d.color, set()).add(d.decor_type_id)

        undecorated = [d for d in effective if d.decor_type_id is None]
        missing = {d.detection_id: total - len(collected.get(d.color, set())) for d in undecorated}
        ordered = sorted(undecorated, key=lambda d: (-missing[d.detection_id], d.order_no))

        items: list[FeedPriorityItem] = []
        for rank, d in enumerate(ordered, start=1):
            count = missing[d.detection_id]
            reason = f"{COLOR_LABELS[d.color]}還缺 {count} 種飾品。"
            if items and items[-1].missing_decor_count == count and items[-1].detection.color != d.color:
                prev = COLOR_LABELS[items[-1].detection.color]
                reason = f"{COLOR_LABELS[d.color]}還缺 {count} 種飾品（與{prev}同數，order 較小者在前）。"
            items.append(FeedPriorityItem(rank=rank, detection=d, missing_decor_count=count, reason=reason))
        return items
