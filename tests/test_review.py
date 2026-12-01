"""FR-03：確認辨識結果。"""
import uuid

from app.recognition import MockScenario
from tests.conftest import by_order


def _url(scan: dict, order: int) -> str:
    return f"/scans/{scan['scanId']}/detections/{by_order(scan, order)['detectionId']}"


def test_ac_03_1_confirm_pending(client, create_scan):
    scan = create_scan(MockScenario.WITH_PENDING)
    res = client.patch(_url(scan, 7), json={"reviewStatus": "confirmed"})
    assert res.status_code == 200
    assert res.json()["reviewStatus"] == "confirmed"
    assert res.json()["order"] == 7


def test_ac_03_2_cannot_review_auto_accepted(client, create_scan):
    scan = create_scan(MockScenario.WITH_PENDING)
    res = client.patch(_url(scan, 1), json={"reviewStatus": "rejected"})
    assert res.status_code == 409
    assert res.json()["code"] == "DETECTION_ALREADY_REVIEWED"
    assert res.json()["details"] == [{"field": "reviewStatus", "issue": "auto_accepted"}]


def test_ac_03_2_cannot_review_twice(client, create_scan):
    scan = create_scan(MockScenario.WITH_PENDING)
    assert client.patch(_url(scan, 7), json={"reviewStatus": "confirmed"}).status_code == 200
    again = client.patch(_url(scan, 7), json={"reviewStatus": "rejected"})
    assert again.status_code == 409
    assert again.json()["code"] == "DETECTION_ALREADY_REVIEWED"


def test_ac_03_3_invalid_review_status_returns_400(client, create_scan):
    scan = create_scan(MockScenario.WITH_PENDING)
    for body in ({"reviewStatus": "maybe"}, {}, {"reviewStatus": "auto_accepted"}, {"reviewStatus": "confirmed", "x": 1}):
        res = client.patch(_url(scan, 7), json=body)
        assert res.status_code == 400, body
        assert res.json()["code"] == "INVALID_REVIEW_STATUS"
    assert by_order(client.get(f"/scans/{scan['scanId']}").json(), 7)["reviewStatus"] == "pending"


def test_ac_03_4_last_pending_confirmed_completes_scan(client, create_scan):
    scan = create_scan(MockScenario.WITH_PENDING)
    client.patch(_url(scan, 7), json={"reviewStatus": "confirmed"})
    after = client.get(f"/scans/{scan['scanId']}").json()
    assert after["status"] == "completed"
    assert after["pendingCount"] == 0


def test_unknown_detection_or_scan_returns_404(client, create_scan):
    scan = create_scan(MockScenario.WITH_PENDING)
    other = create_scan(MockScenario.WITH_PENDING)
    # 另一次掃描的辨識結果，不屬於這次掃描。
    foreign = f"/scans/{scan['scanId']}/detections/{by_order(other, 7)['detectionId']}"
    cases = {
        foreign: "DETECTION_NOT_FOUND",
        f"/scans/{scan['scanId']}/detections/{uuid.uuid4()}": "DETECTION_NOT_FOUND",
        f"/scans/{uuid.uuid4()}/detections/{by_order(scan, 7)['detectionId']}": "SCAN_NOT_FOUND",
    }
    for url, code in cases.items():
        res = client.patch(url, json={"reviewStatus": "confirmed"})
        assert res.status_code == 404
        assert res.json()["code"] == code
