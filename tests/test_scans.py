"""FR-01、FR-02：建立與查詢掃描。"""
import uuid

from app.domain import MAX_SCREENSHOT_BYTES
from app.recognition import MockScenario
from tests.conftest import JPEG, PNG, by_order, screenshot_files


def test_ac_01_1_create_scan_returns_202_processing_with_location(client, use_scenario):
    use_scenario(MockScenario.WITH_PENDING)
    res = client.post("/scans", files=screenshot_files(4))
    assert res.status_code == 202
    body = res.json()
    assert body["status"] == "processing"
    assert body["screenshotCount"] == 4
    assert res.headers["Location"] == f"/scans/{body['scanId']}"


def test_jpeg_screenshots_are_accepted(client):
    files = [("screenshots", ("a.jpg", JPEG, "image/jpeg"))]
    assert client.post("/scans", files=files).status_code == 202


def test_ac_01_2_rejects_zero_or_more_than_20_screenshots(client):
    none = client.post("/scans", data={"note": "no files"})
    assert none.status_code == 400
    assert none.json()["code"] == "INVALID_SCREENSHOT_COUNT"

    too_many = client.post("/scans", files=screenshot_files(21))
    assert too_many.status_code == 400
    assert too_many.json()["details"] == [{"field": "screenshots", "issue": "21"}]


def test_ac_01_3_rejects_non_image_and_points_to_the_file(client):
    files = screenshot_files(1) + [("screenshots", ("report.pdf", b"%PDF-1.7 ...", "application/pdf"))]
    res = client.post("/scans", files=files)
    assert res.status_code == 415
    assert res.json()["code"] == "UNSUPPORTED_SCREENSHOT_TYPE"
    assert res.json()["details"][0]["field"] == "screenshots[1]"


def test_ac_01_3_rejects_file_over_5mb_and_points_to_the_file(client):
    big = PNG + b"\x00" * MAX_SCREENSHOT_BYTES
    files = screenshot_files(2) + [("screenshots", ("big.png", big, "image/png"))]
    res = client.post("/scans", files=files)
    assert res.status_code == 413
    assert res.json()["code"] == "SCREENSHOT_TOO_LARGE"
    assert res.json()["details"][0]["field"] == "screenshots[2]"


def test_ac_02_1_get_scan_lists_detections_in_order(create_scan):
    scan = create_scan(MockScenario.WITH_PENDING)
    assert scan["status"] == "needs_review"
    assert [d["order"] for d in scan["detections"]] == list(range(1, 10))
    first = by_order(scan, 1)
    assert first["color"] == "red"
    assert first["decorType"] == {
        "decorTypeId": "D01",
        "name": "咖啡杯",
        "locationCategory": "咖啡廳",
        "isProtected": False,
    }
    assert first["reviewStatus"] == "auto_accepted"
    assert by_order(scan, 5)["decorType"] is None


def test_ac_02_2_low_confidence_is_pending(create_scan):
    scan = create_scan(MockScenario.WITH_PENDING)
    seventh = by_order(scan, 7)
    assert seventh["confidence"] == 0.72
    assert seventh["reviewStatus"] == "pending"
    assert scan["pendingCount"] == 1


def test_all_accepted_scan_is_completed_immediately(create_scan):
    scan = create_scan(MockScenario.ALL_ACCEPTED)
    assert scan["status"] == "completed"
    assert scan["pendingCount"] == 0


def test_ac_02_3_unknown_scan_returns_404(client):
    for scan_id in (uuid.uuid4(), "not-a-uuid"):
        res = client.get(f"/scans/{scan_id}")
        assert res.status_code == 404
        assert res.json()["code"] == "SCAN_NOT_FOUND"


def test_ac_02_4_failed_scan_has_no_detections(create_scan):
    scan = create_scan(MockScenario.FAILED)
    assert scan["status"] == "failed"
    assert scan["detections"] == []


def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "database": "reachable"}
