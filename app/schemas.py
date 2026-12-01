"""API 的 Request／Response 結構：欄位名稱與 docs/03-openapi.yaml 一致（camelCase）。"""
import uuid
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_serializer
from pydantic.alias_generators import to_camel

PikminColor = Literal["red", "yellow", "blue", "purple", "white", "rock", "winged", "ice"]
ScanStatusValue = Literal["processing", "needs_review", "completed", "failed"]
ReviewStatusValue = Literal["auto_accepted", "pending", "confirmed", "rejected"]


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class DecorTypeOut(ApiModel):
    decor_type_id: str
    name: str
    location_category: str
    is_protected: bool


class DetectionOut(ApiModel):
    detection_id: uuid.UUID
    order: int
    color: PikminColor
    decor_type: DecorTypeOut | None
    confidence: float
    review_status: ReviewStatusValue


class ScanOut(ApiModel):
    scan_id: uuid.UUID
    status: ScanStatusValue
    screenshot_count: int
    pending_count: int
    created_at: datetime

    @field_serializer("created_at")
    def _with_timezone(self, value: datetime) -> str:
        # SQLite 不保存時區；資料一律以 UTC 寫入，輸出時補上時區。
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.isoformat()


class ScanDetailOut(ScanOut):
    detections: list[DetectionOut]


class ReviewDetectionRequest(ApiModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")
    review_status: Literal["confirmed", "rejected"]


class ReleaseCandidateOut(ApiModel):
    detection_id: uuid.UUID
    order: int
    color: PikminColor
    decor_type: DecorTypeOut
    kept_order: int
    reason: str


class FeedPriorityItemOut(ApiModel):
    rank: int
    detection_id: uuid.UUID
    order: int
    color: PikminColor
    missing_decor_count: int
    reason: str


class ProtectedItemOut(ApiModel):
    detection_id: uuid.UUID
    order: int
    color: PikminColor
    decor_type: DecorTypeOut
    reason: str


class AdviceOut(ApiModel):
    scan_id: uuid.UUID
    total_decor_types: int
    release_candidates: list[ReleaseCandidateOut]
    feed_priority: list[FeedPriorityItemOut]
    protected_items: list[ProtectedItemOut]
