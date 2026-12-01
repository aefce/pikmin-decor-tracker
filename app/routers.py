"""Router 層：解析 Request、呼叫 Service、把結果轉成 HTTP 回應。不放業務規則。"""
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, Response, UploadFile, status
from sqlalchemy.orm import Session

from . import models, schemas
from .database import SessionLocal, get_db
from .errors import ApiError, scan_not_found
from .recognition import RecognitionClient, get_recognition_client
from .services import AdviceService, ReviewService, ScanService, UploadedScreenshot

scan_router = APIRouter(tags=["Scans"])
advice_router = APIRouter(tags=["Advice"])


def _parse_uuid(value: str, not_found: ApiError) -> uuid.UUID:
    """路徑參數不是合法 uuid 時，視為找不到（404），而不是格式錯誤。"""
    try:
        return uuid.UUID(value)
    except ValueError:
        raise not_found from None


def _detection_out(d: models.Detection) -> schemas.DetectionOut:
    return schemas.DetectionOut(
        detection_id=d.detection_id,
        order=d.order_no,
        color=d.color,
        decor_type=_decor_out(d.decor_type) if d.decor_type else None,
        confidence=d.confidence,
        review_status=d.review_status,
    )


def _decor_out(t: models.DecorType) -> schemas.DecorTypeOut:
    return schemas.DecorTypeOut(
        decor_type_id=t.decor_type_id,
        name=t.name,
        location_category=t.location_category,
        is_protected=t.is_protected,
    )


def _run_recognition(scan_id: uuid.UUID, screenshots: list[bytes], recognizer: RecognitionClient) -> None:
    """背景工作使用自己的 Session，因為 Request 的 Session 在回應後就關閉了。"""
    with SessionLocal() as db:
        ScanService(db).process_scan(scan_id, screenshots, recognizer)


@scan_router.post(
    "/scans",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=schemas.ScanOut,
    summary="上傳截圖，建立一次掃描（FR-01）",
)
async def create_scan(
    response: Response,
    background_tasks: BackgroundTasks,
    screenshots: list[UploadFile] | None = File(default=None),
    db: Session = Depends(get_db),
    recognizer: RecognitionClient = Depends(get_recognition_client),
):
    uploads = [UploadedScreenshot(f.filename or "", await f.read()) for f in (screenshots or [])]
    scan = ScanService(db).create_scan(uploads)
    background_tasks.add_task(_run_recognition, scan.scan_id, [u.content for u in uploads], recognizer)
    response.headers["Location"] = f"/scans/{scan.scan_id}"
    return schemas.ScanOut(
        scan_id=scan.scan_id,
        status=scan.status,
        screenshot_count=scan.screenshot_count,
        pending_count=0,
        created_at=scan.created_at,
    )


@scan_router.get("/scans/{scanId}", response_model=schemas.ScanDetailOut, summary="查詢掃描狀態與所有辨識結果（FR-02）")
def get_scan(scanId: str, db: Session = Depends(get_db)):
    scan, pending, detections = ScanService(db).get_scan(_parse_uuid(scanId, scan_not_found()))
    return schemas.ScanDetailOut(
        scan_id=scan.scan_id,
        status=scan.status,
        screenshot_count=scan.screenshot_count,
        pending_count=pending,
        created_at=scan.created_at,
        detections=[_detection_out(d) for d in detections],
    )


@scan_router.patch(
    "/scans/{scanId}/detections/{detectionId}",
    response_model=schemas.DetectionOut,
    summary="確認一筆待確認的辨識結果（FR-03）",
)
def review_detection(scanId: str, detectionId: str, payload: schemas.ReviewDetectionRequest, db: Session = Depends(get_db)):
    scan_id = _parse_uuid(scanId, scan_not_found())
    detection_id = _parse_uuid(detectionId, ApiError(404, "DETECTION_NOT_FOUND", "這次掃描中找不到這筆辨識結果。"))
    detection = ReviewService(db).review(scan_id, detection_id, payload.review_status)
    return _detection_out(detection)


@advice_router.get("/scans/{scanId}/advice", response_model=schemas.AdviceOut, summary="取得放生與培養建議（FR-04）")
def get_advice(scanId: str, db: Session = Depends(get_db)):
    advice = AdviceService(db).get_advice(_parse_uuid(scanId, scan_not_found()))
    return schemas.AdviceOut(
        scan_id=advice.scan_id,
        total_decor_types=advice.total_decor_types,
        release_candidates=[
            schemas.ReleaseCandidateOut(
                detection_id=c.detection.detection_id,
                order=c.detection.order_no,
                color=c.detection.color,
                decor_type=_decor_out(c.detection.decor_type),
                kept_order=c.kept_order,
                reason=c.reason,
            )
            for c in advice.release_candidates
        ],
        feed_priority=[
            schemas.FeedPriorityItemOut(
                rank=f.rank,
                detection_id=f.detection.detection_id,
                order=f.detection.order_no,
                color=f.detection.color,
                missing_decor_count=f.missing_decor_count,
                reason=f.reason,
            )
            for f in advice.feed_priority
        ],
        protected_items=[
            schemas.ProtectedItemOut(
                detection_id=p.detection.detection_id,
                order=p.detection.order_no,
                color=p.detection.color,
                decor_type=_decor_out(p.detection.decor_type),
                reason=p.reason,
            )
            for p in advice.protected_items
        ],
    )
