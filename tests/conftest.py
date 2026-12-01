"""pytest 使用獨立的暫存 SQLite，不碰任何正式資料庫。"""
import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Windows 上 SQLite 檔案可能仍被連線池持有，清理失敗時忽略即可。
_TEMP = tempfile.TemporaryDirectory(prefix="pikmin_pytest_", ignore_cleanup_errors=True)
os.environ["APP_ENV"] = "test"
os.environ.pop("DATABASE_URL", None)
os.environ["SQLITE_DB_PATH"] = str(Path(_TEMP.name) / "test.db")

from app.main import app  # noqa: E402
from app.recognition import MockRecognitionClient, MockScenario, get_recognition_client  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64


def pytest_sessionfinish(session, exitstatus):
    from app.database import engine

    engine.dispose()


def screenshot_files(n: int, content: bytes = PNG) -> list[tuple]:
    return [("screenshots", (f"shot{i + 1}.png", content, "image/png")) for i in range(n)]


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def use_scenario():
    """切換模擬辨識情境：with_pending、all_accepted、failed。"""

    def _use(scenario: str) -> None:
        app.dependency_overrides[get_recognition_client] = lambda: MockRecognitionClient(scenario)

    return _use


@pytest.fixture
def create_scan(client, use_scenario):
    """建立一次掃描並回傳查詢結果（TestClient 會在回應後同步執行背景辨識）。"""

    def _create(scenario: str = MockScenario.WITH_PENDING) -> dict:
        use_scenario(scenario)
        res = client.post("/scans", files=screenshot_files(4))
        assert res.status_code == 202, res.text
        return client.get(f"/scans/{res.json()['scanId']}").json()

    return _create


def by_order(scan: dict, order: int) -> dict:
    return next(d for d in scan["detections"] if d["order"] == order)
