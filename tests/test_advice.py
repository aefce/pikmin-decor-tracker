"""FR-04：取得收集建議。資料為 Requirements 第 9 節的模擬資料。"""
import uuid

from app.database import SessionLocal
from app.domain import ScanStatus
from app.recognition import MockScenario
from app.repositories import ScanRepository
from tests.conftest import by_order


def _confirm(client, scan: dict, order: int, value: str = "confirmed") -> None:
    url = f"/scans/{scan['scanId']}/detections/{by_order(scan, order)['detectionId']}"
    assert client.patch(url, json={"reviewStatus": value}).status_code == 200


def _advice(client, scan: dict):
    return client.get(f"/scans/{scan['scanId']}/advice")


def test_ac_04_1_pending_blocks_advice(client, create_scan):
    scan = create_scan(MockScenario.WITH_PENDING)
    res = _advice(client, scan)
    assert res.status_code == 409
    assert res.json()["code"] == "PENDING_DETECTIONS"
    assert res.json()["details"] == [{"field": "pendingCount", "issue": "1"}]


def test_ac_04_2_release_keeps_first_occurrence(client, create_scan):
    scan = create_scan(MockScenario.WITH_PENDING)
    _confirm(client, scan, 7)
    advice = _advice(client, scan).json()
    release = advice["releaseCandidates"]
    assert [c["order"] for c in release] == [2, 3]
    assert all(c["keptOrder"] == 1 for c in release)
    assert release[0]["reason"] == "咖啡杯·紅色共 3 隻，保留最先出現的 order 1。"


def test_ac_04_3_rejected_detection_is_ignored(client, create_scan):
    scan = create_scan(MockScenario.WITH_PENDING)
    _confirm(client, scan, 7, "rejected")
    advice = _advice(client, scan).json()
    orders = [c["order"] for c in advice["releaseCandidates"]] + [f["order"] for f in advice["feedPriority"]]
    assert 7 not in orders
    # order 7（藍色·咖啡杯）被排除後，藍色一種飾品都沒有，缺 5 種，排到最前面。
    assert advice["feedPriority"][0]["order"] == 6
    assert advice["feedPriority"][0]["missingDecorCount"] == 5


def test_ac_04_4_undecorated_pikmin_are_never_released(client, create_scan):
    scan = create_scan(MockScenario.ALL_ACCEPTED)
    advice = _advice(client, scan).json()
    undecorated = {5, 6, 8}
    assert undecorated.isdisjoint(c["order"] for c in advice["releaseCandidates"])
    assert {f["order"] for f in advice["feedPriority"]} == undecorated


def test_ac_04_5_feed_priority_order_and_reasons(client, create_scan):
    scan = create_scan(MockScenario.WITH_PENDING)
    _confirm(client, scan, 7)
    advice = _advice(client, scan).json()
    assert advice["totalDecorTypes"] == 5
    feed = [(f["rank"], f["order"], f["color"], f["missingDecorCount"]) for f in advice["feedPriority"]]
    assert feed == [(1, 5, "red", 4), (2, 6, "blue", 4), (3, 8, "yellow", 3)]
    assert advice["feedPriority"][0]["reason"] == "紅色還缺 4 種飾品。"
    assert advice["feedPriority"][1]["reason"] == "藍色還缺 4 種飾品（與紅色同數，order 較小者在前）。"


def test_ac_04_6_failed_or_processing_scan_is_not_ready(client, create_scan):
    failed = create_scan(MockScenario.FAILED)
    res = _advice(client, failed)
    assert res.status_code == 409
    assert res.json()["code"] == "SCAN_NOT_READY"
    assert res.json()["details"] == [{"field": "status", "issue": "failed"}]

    # TestClient 會立即跑完背景辨識，所以直接建立一筆 processing 的掃描。
    with SessionLocal() as db:
        processing = ScanRepository(db).add(ScanStatus.PROCESSING, 1)
    res = client.get(f"/scans/{processing.scan_id}/advice")
    assert res.status_code == 409
    assert res.json()["details"] == [{"field": "status", "issue": "processing"}]


def test_br_12_protected_decor_is_never_released(client, create_scan):
    scan = create_scan(MockScenario.WITH_PROTECTED)
    advice = _advice(client, scan).json()
    # 兩隻紅色活動貼紙重複，但受保護，不列入放生，也不影響其他規則。
    assert [c["order"] for c in advice["releaseCandidates"]] == [2, 3]
    assert [p["order"] for p in advice["protectedItems"]] == [10, 11]
    assert advice["protectedItems"][0]["reason"] == "活動貼紙：活動限定飾品，之後很難再取得，不建議放生。"
    # 受保護飾品不算進可收集的種類，紅色仍然缺 4 種。
    assert advice["totalDecorTypes"] == 5
    assert advice["feedPriority"][0] == {**advice["feedPriority"][0], "order": 5, "missingDecorCount": 4}


def test_unknown_scan_advice_returns_404(client):
    res = client.get(f"/scans/{uuid.uuid4()}/advice")
    assert res.status_code == 404
    assert res.json()["code"] == "SCAN_NOT_FOUND"
