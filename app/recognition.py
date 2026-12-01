"""辨識元件介面與模擬實作（見 01-requirements.md 第 10、10.1 節）。

Service 只認得 RecognitionClient 介面；目前使用 MockRecognitionClient，
不分析截圖內容，只依設定回傳事先準備好的結果。日後換成真實辨識時，只要實作同一個介面。
"""
import os
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class RecognizedPikmin:
    """辨識元件的輸出：每隻皮克敏一筆，已合併截圖重疊區域。"""

    order: int
    color: str
    decor_type_id: str | None
    confidence: float


class RecognitionError(Exception):
    """任何一張截圖無法辨識時拋出，整次掃描標為 failed。"""


class RecognitionClient(Protocol):
    def recognize(self, screenshots: list[bytes]) -> list[RecognizedPikmin]: ...


# Requirements 第 9 節的 9 筆模擬結果。
_SAMPLE_RESULTS = (
    RecognizedPikmin(1, "red", "D01", 0.97),
    RecognizedPikmin(2, "red", "D01", 0.95),
    RecognizedPikmin(3, "red", "D01", 0.93),
    RecognizedPikmin(4, "yellow", "D02", 0.96),
    RecognizedPikmin(5, "red", None, 0.98),
    RecognizedPikmin(6, "blue", None, 0.91),
    RecognizedPikmin(7, "blue", "D01", 0.72),
    RecognizedPikmin(8, "yellow", None, 0.94),
    RecognizedPikmin(9, "yellow", "D03", 0.95),
)


# with_protected 情境額外加入的兩隻：帶有受保護飾品（D06 活動貼紙）的紅色皮克敏。
_PROTECTED_EXTRA = (
    RecognizedPikmin(10, "red", "D06", 0.96),
    RecognizedPikmin(11, "red", "D06", 0.95),
)


class MockScenario:
    WITH_PENDING = "with_pending"
    ALL_ACCEPTED = "all_accepted"
    WITH_PROTECTED = "with_protected"
    FAILED = "failed"
    ALL = (WITH_PENDING, ALL_ACCEPTED, WITH_PROTECTED, FAILED)


class MockRecognitionClient:
    def __init__(self, scenario: str = MockScenario.WITH_PENDING):
        if scenario not in MockScenario.ALL:
            raise ValueError(f"Unknown mock scenario: {scenario}")
        self.scenario = scenario

    def recognize(self, screenshots: list[bytes]) -> list[RecognizedPikmin]:
        if self.scenario == MockScenario.FAILED:
            raise RecognitionError("模擬辨識失敗")
        results = list(_SAMPLE_RESULTS)
        if self.scenario in (MockScenario.ALL_ACCEPTED, MockScenario.WITH_PROTECTED):
            results[6] = RecognizedPikmin(7, "blue", "D01", 0.95)
        if self.scenario == MockScenario.WITH_PROTECTED:
            results.extend(_PROTECTED_EXTRA)
        return results


def get_recognition_client() -> RecognitionClient:
    """FastAPI 依賴：依環境變數 MOCK_RECOGNITION_SCENARIO 選擇模擬情境。測試中會被覆寫。"""
    return MockRecognitionClient(os.getenv("MOCK_RECOGNITION_SCENARIO", MockScenario.WITH_PENDING))
