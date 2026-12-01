"""Repository 層：只負責存取資料，不判斷業務規則。"""
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models
from .domain import DECOR_TYPE_SEED, EFFECTIVE_REVIEW_STATUSES, ReviewStatus


class ScanRepository:
    def __init__(self, db: Session):
        self.db = db

    def add(self, status: str, screenshot_count: int) -> models.Scan:
        scan = models.Scan(status=status, screenshot_count=screenshot_count)
        self.db.add(scan)
        self.db.commit()
        self.db.refresh(scan)
        return scan

    def find_by_id(self, scan_id: uuid.UUID) -> models.Scan | None:
        return self.db.get(models.Scan, scan_id)

    def update_status(self, scan: models.Scan, status: str) -> None:
        scan.status = status
        self.db.commit()


class DetectionRepository:
    def __init__(self, db: Session):
        self.db = db

    def add_all(self, scan_id: uuid.UUID, rows: list[dict]) -> None:
        self.db.add_all(models.Detection(scan_id=scan_id, **row) for row in rows)
        self.db.commit()

    def list_by_scan(self, scan_id: uuid.UUID) -> list[models.Detection]:
        stmt = select(models.Detection).where(models.Detection.scan_id == scan_id).order_by(models.Detection.order_no)
        return list(self.db.scalars(stmt))

    def list_effective(self, scan_id: uuid.UUID) -> list[models.Detection]:
        stmt = (
            select(models.Detection)
            .where(
                models.Detection.scan_id == scan_id,
                models.Detection.review_status.in_(EFFECTIVE_REVIEW_STATUSES),
            )
            .order_by(models.Detection.order_no)
        )
        return list(self.db.scalars(stmt))

    def find_in_scan(self, scan_id: uuid.UUID, detection_id: uuid.UUID) -> models.Detection | None:
        stmt = select(models.Detection).where(
            models.Detection.scan_id == scan_id, models.Detection.detection_id == detection_id
        )
        return self.db.scalars(stmt).first()

    def count_pending(self, scan_id: uuid.UUID) -> int:
        stmt = select(func.count()).where(
            models.Detection.scan_id == scan_id, models.Detection.review_status == ReviewStatus.PENDING
        )
        return self.db.scalar(stmt) or 0

    def update_review_status(self, detection: models.Detection, review_status: str) -> None:
        detection.review_status = review_status
        self.db.commit()


class DecorTypeRepository:
    def __init__(self, db: Session):
        self.db = db

    def count_collectible(self) -> int:
        """可正常取得的飾品種類數（不含受保護），用來計算 missingDecorCount。"""
        stmt = select(func.count()).select_from(models.DecorType).where(models.DecorType.is_protected.is_(False))
        return self.db.scalar(stmt) or 0

    def ids(self) -> set[str]:
        return set(self.db.scalars(select(models.DecorType.decor_type_id)))

    def ensure_seed(self) -> None:
        existing = self.ids()
        missing = [
            models.DecorType(decor_type_id=i, name=n, location_category=c, is_protected=p, protect_reason=r)
            for i, n, c, p, r in DECOR_TYPE_SEED
            if i not in existing
        ]
        if missing:
            self.db.add_all(missing)
            self.db.commit()
