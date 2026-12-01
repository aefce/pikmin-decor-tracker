"""資料表：對應 docs/04-architecture-data-model.md 第 4 節的 Scan、Detection、DecorType。"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class DecorType(Base):
    """飾品種類（系統內建的唯讀參考資料）。"""

    __tablename__ = "decor_types"

    decor_type_id: Mapped[str] = mapped_column(String(3), primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    location_category: Mapped[str] = mapped_column(String(50), nullable=False)
    # BR-12：活動限定、稀有或難以再取得的飾品，一律不建議放生。
    is_protected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    protect_reason: Mapped[str | None] = mapped_column(String(100), nullable=True)


class Scan(Base):
    __tablename__ = "scans"
    __table_args__ = (CheckConstraint("screenshot_count BETWEEN 1 AND 20", name="ck_scan_screenshot_count"),)

    scan_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    screenshot_count: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    detections: Mapped[list["Detection"]] = relationship(
        back_populates="scan", order_by="Detection.order_no", cascade="all, delete-orphan"
    )


class Detection(Base):
    __tablename__ = "detections"
    __table_args__ = (
        UniqueConstraint("scan_id", "order_no", name="uq_detection_scan_order"),
        CheckConstraint("order_no >= 1", name="ck_detection_order"),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_detection_confidence"),
    )

    detection_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    scan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("scans.scan_id"), nullable=False, index=True)
    # order 是 SQL 保留字，資料表用 order_no；API 上仍叫 order。
    order_no: Mapped[int] = mapped_column(Integer, nullable=False)
    color: Mapped[str] = mapped_column(String(10), nullable=False)
    decor_type_id: Mapped[str | None] = mapped_column(ForeignKey("decor_types.decor_type_id"), nullable=True)
    confidence: Mapped[float] = mapped_column(Numeric(3, 2, asdecimal=False), nullable=False)
    review_status: Mapped[str] = mapped_column(String(20), nullable=False)

    scan: Mapped[Scan] = relationship(back_populates="detections")
    decor_type: Mapped[DecorType | None] = relationship(lazy="joined")
