# 02 RESTful API Design｜API 設計

> 狀態：v1.0（Design Only）
> 上一份：[01-requirements.md](01-requirements.md)｜下一份：[03-openapi.yaml](03-openapi.yaml)

## 1. 從需求找 Resource
| Resource | 說明 | 來自 |
|---|---|---|
| `Scan`（掃描） | 一次上傳的一批截圖，以及它的處理狀態 | FR-01、FR-02 |
| `Detection`（辨識結果） | 掃描中辨識出的一隻皮克敏，屬於某次 Scan | FR-02、FR-03 |
| `Advice`（收集建議） | 依某次 Scan 計算出的放生與培養建議，屬於某次 Scan | FR-04 |

`DecorType`（飾品種類）是系統內建的唯讀參考資料，MVP 不對外提供 API（見 Requirements 的 Out of Scope）。

## 2. API 總覽
| # | Method | Path | 用途 | 成功 | 對應 FR |
|---|---|---|---|---|---|
| 1 | POST | `/scans` | 上傳截圖，建立一次掃描 | 202 Accepted | FR-01 |
| 2 | GET | `/scans/{scanId}` | 查詢掃描狀態與所有辨識結果 | 200 OK | FR-02 |
| 3 | PATCH | `/scans/{scanId}/detections/{detectionId}` | 確認一筆待確認的辨識結果 | 200 OK | FR-03 |
| 4 | GET | `/scans/{scanId}/advice` | 取得放生與培養建議 | 200 OK | FR-04 |

## 3. 狀態定義
**Scan.status**
| 值 | 意義 |
|---|---|
| `processing` | 辨識中 |
| `needs_review` | 辨識完成，但還有 pending 結果 |
| `completed` | 辨識完成，且沒有 pending 結果，可以取得建議 |
| `failed` | 辨識失敗（辨識元件無法處理其中任一張） |

**Detection.reviewStatus**
| 值 | 意義 | 來源 |
|---|---|---|
| `auto_accepted` | 信心值 ≥ 0.90，自動採用 | 系統（BR-03） |
| `pending` | 信心值 < 0.90，等待玩家確認 | 系統（BR-03） |
| `confirmed` | 玩家點「對」 | 玩家（BR-04） |
| `rejected` | 玩家點「不對」 | 玩家（BR-04） |

狀態轉換（BR-11）：Scan 在最後一筆 pending 被確認後，自動由 `needs_review` 變成 `completed`。

## 4. 各 API 說明

### 4.1 POST /scans｜建立掃描
- **Request**：`multipart/form-data`，欄位 `screenshots`，1–20 個 PNG 或 JPEG 檔案，每個不超過 5 MB。
- **成功**：`202 Accepted`。辨識在背景進行，所以不回 201；回應內容是 `status: processing` 的 Scan，並在 `Location` header 附上 `/scans/{scanId}` 讓 Client 之後查詢。
- **失敗**：
  | Status | 情況 | 規則 |
  |---|---|---|
  | 400 Bad Request | 沒有附檔，或超過 20 張 | BR-02 |
  | 413 Content Too Large | 任一張超過 5 MB，錯誤內容指出是第幾張 | BR-02 |
  | 415 Unsupported Media Type | 任一張不是 PNG 或 JPEG，錯誤內容指出是第幾張 | BR-02 |

### 4.2 GET /scans/{scanId}｜查詢掃描
- **成功**：`200 OK`，回傳 Scan 的狀態、截圖張數、pending 筆數，以及 `detections[]`（依 order 排序）。`processing` 或 `failed` 時 `detections` 為空陣列。
- **失敗**：`404 Not Found`，scanId 不存在。

### 4.3 PATCH /scans/{scanId}/detections/{detectionId}｜確認辨識結果
- **Request**：`{ "reviewStatus": "confirmed" }` 或 `{ "reviewStatus": "rejected" }`。
- **成功**：`200 OK`，回傳更新後的 Detection。
- **失敗**：
  | Status | 情況 | 規則 |
  |---|---|---|
  | 400 Bad Request | reviewStatus 不是 confirmed 或 rejected | FR-03 |
  | 404 Not Found | scanId 或 detectionId 不存在 | FR-03 |
  | 409 Conflict | 這筆結果不是 pending（已自動採用或已確認過） | BR-04 |

### 4.4 GET /scans/{scanId}/advice｜取得收集建議
- **成功**：`200 OK`，回傳：
  - `releaseCandidates[]`：放生候選，每筆有 detectionId、order、顏色、飾品、`keptOrder`（保留的那隻）與 `reason`。
  - `feedPriority[]`：培養清單，每筆有 rank、detectionId、order、顏色、`missingDecorCount` 與 `reason`。
- **失敗**：
  | Status | 情況 | 規則 |
  |---|---|---|
  | 404 Not Found | scanId 不存在 | FR-04 |
  | 409 Conflict | 掃描還在 processing、已 failed，或仍有 pending 結果；錯誤內容附上 pending 筆數 | BR-05 |

建議每次查詢時依目前的辨識結果計算，不另外儲存，所以用 GET 即可，重複呼叫結果相同。

## 5. 錯誤回應格式
所有 4xx 回應使用同一種格式，方便 Client 統一處理。欄位格式錯誤一律回 400，而不是框架預設的 422（實作方式見 [04-architecture-data-model.md](04-architecture-data-model.md) 第 2 節）：

```json
{
  "code": "PENDING_DETECTIONS",
  "message": "還有 1 筆辨識結果待確認，請先確認後再取得建議。",
  "details": [{ "field": "pendingCount", "issue": "1" }]
}
```

| code | Status | 用在 |
|---|---|---|
| `INVALID_SCREENSHOT_COUNT` | 400 | POST /scans |
| `SCREENSHOT_TOO_LARGE` | 413 | POST /scans |
| `UNSUPPORTED_SCREENSHOT_TYPE` | 415 | POST /scans |
| `INVALID_REVIEW_STATUS` | 400 | PATCH detection |
| `SCAN_NOT_FOUND` | 404 | 所有含 scanId 的 API |
| `DETECTION_NOT_FOUND` | 404 | PATCH detection |
| `DETECTION_ALREADY_REVIEWED` | 409 | PATCH detection |
| `SCAN_NOT_READY` | 409 | GET advice（processing 或 failed） |
| `PENDING_DETECTIONS` | 409 | GET advice |

## 6. 設計決策
- **以資源為中心，不用動作路徑**：確認辨識結果用 `PATCH .../detections/{detectionId}` 修改 reviewStatus，而不是 `POST /confirmDetection`；建議用 `GET .../advice` 讀取，而不是 `POST /calculateAdvice`。
- **Detection 與 Advice 放在 Scan 底下**：它們都只屬於某一次掃描，路徑直接表達這個從屬關係。
- **建立掃描回 202，不回 201**：辨識需要時間，回 202 表示「已收下、處理中」，Client 再用 GET 查詢進度。
- **重複確認回 409，而不是默默成功**：BR-04 規定只能確認一次。回 409 讓 Client 知道狀態已經不同，避免玩家以為改得動已確認的結果。
- **沒有 DELETE**：每次掃描都是完整快照，放生後重掃即可，不需要刪除紀錄。

## 7. Requirement–API 對應
| FR | API | 相關 BR | 相關 AC |
|---|---|---|---|
| FR-01 | POST /scans | BR-02 | AC-01-1 ~ AC-01-3 |
| FR-02 | GET /scans/{scanId} | BR-03、BR-07、BR-11 | AC-02-1 ~ AC-02-4 |
| FR-03 | PATCH /scans/{scanId}/detections/{detectionId} | BR-04、BR-11 | AC-03-1 ~ AC-03-4 |
| FR-04 | GET /scans/{scanId}/advice | BR-01、BR-05、BR-06、BR-08、BR-09、BR-10、BR-11 | AC-04-1 ~ AC-04-6 |
