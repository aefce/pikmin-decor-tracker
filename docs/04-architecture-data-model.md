# 04 Architecture & Data Model｜架構與資料模型

> 狀態：v1.0（Design Only）
> 上一份：[03-openapi.yaml](03-openapi.yaml)｜下一份：[05-ai-collaboration.md](05-ai-collaboration.md)

## 1. 系統架構總覽

```mermaid
flowchart LR
  subgraph Client["Client（手機）"]
    A1["Android：浮動截圖按鈕"]
    A2["iPhone：系統截圖 → 分享"]
  end
  subgraph Service["Pikmin Decor Tracker API"]
    R["Router 層<br/>ScanRouter / AdviceRouter"]
    S["Service 層<br/>ScanService / ReviewService / AdviceService"]
    P["Repository 層<br/>ScanRepository / DetectionRepository / DecorTypeRepository"]
    RC["RecognitionClient<br/>（外部元件介面）"]
  end
  DB[("資料庫<br/>Scan / Detection / DecorType")]
  RE["真實辨識元件<br/>（未來，不在本次範圍）"]
  MK["MockRecognitionClient<br/>回傳固定模擬結果"]
  A1 & A2 -->|HTTPS + JSON / multipart| R
  R --> S
  S --> P
  P --> DB
  S --> RC
  RC -->|設計與驗證階段| MK
  RC -.->|未來替換| RE
```

- Android 和 iPhone 只是取得截圖的方式不同，送到後端都是同一條 `POST /scans`。
- 辨識元件透過 `RecognitionClient` 介面存取。Service 只認得這個介面，日後更換辨識方式不影響其他層。
- 設計與驗證階段使用 `MockRecognitionClient`：不分析截圖，只依設定回傳「有待確認」「全部自動採用」「辨識失敗」三種事先準備好的結果（見 Requirements 第 10.1 節）。因此整個系統不依賴任何付費 API 或辨識服務，也能完整說明與驗證每一條業務規則。
- 截圖只暫存到辨識完成為止，之後刪除，只保留辨識結果（NFR-01）。

## 2. 分層職責
| 層 | 元件 | 負責 | 不負責 |
|---|---|---|---|
| Router | `ScanRouter`：`POST /scans`、`GET /scans/{scanId}`、`PATCH .../detections/{detectionId}`<br/>`AdviceRouter`：`GET /scans/{scanId}/advice` | 解析路徑參數與 Request、檢查格式（例如 reviewStatus 必須是 enum 值）、呼叫 Service、把結果或錯誤轉成 HTTP Status 與 JSON；把框架預設的驗證錯誤（FastAPI 為 422）統一轉成 400 與 `Error` 格式 | 業務規則、存取資料庫 |
| Service | `ScanService` | 檢查張數、大小、格式（BR-02）；建立 Scan；呼叫辨識元件；套用信心門檻（BR-03）；更新 Scan 狀態 | HTTP 細節、SQL |
| Service | `ReviewService` | 只允許確認 pending 一次（BR-04）；最後一筆確認後把 Scan 改成 completed（BR-11） | 計算建議 |
| Service | `AdviceService` | 檢查建議前提（BR-05）；篩選有效資料（BR-06）；依保留規則與培養排序產生建議與理由（BR-08～BR-10） | 儲存建議（建議每次即時計算） |
| Repository | `ScanRepository`、`DetectionRepository`、`DecorTypeRepository` | 新增、查詢、更新資料表；依 order 排序取出結果 | 判斷規則是否成立 |
| 外部介面 | `RecognitionClient` | 把截圖交給辨識元件，取回每隻皮克敏的 order、顏色、飾品、信心值 | 辨識演算法本身 |

**為什麼 BR-08 保留規則放在 AdviceService，而不是 Repository？**
「保留最先出現的那隻」是業務判斷，日後可能改成別的條件。放在 Service，Repository 只負責「依 order 取出資料」，規則改了只需要改一個地方。

## 3. 核心 API 的 Request Flow：GET /scans/{scanId}/advice
這條 API 承載系統亮點，所以用它示範完整流程。

```mermaid
sequenceDiagram
  participant C as Client
  participant R as AdviceRouter
  participant S as AdviceService
  participant SR as ScanRepository
  participant DR as DetectionRepository
  participant TR as DecorTypeRepository
  C->>R: GET /scans/{scanId}/advice
  R->>S: getAdvice(scanId)
  S->>SR: findById(scanId)
  alt 找不到
    S-->>R: ScanNotFound
    R-->>C: 404 SCAN_NOT_FOUND
  end
  S->>DR: countPending(scanId)
  alt 狀態為 processing 或 failed
    R-->>C: 409 SCAN_NOT_READY
  else pending > 0
    R-->>C: 409 PENDING_DETECTIONS
  end
  S->>DR: listEffective(scanId)（只取 auto_accepted、confirmed，依 order 排序）
  S->>TR: countAll()
  S->>S: 計算放生候選與培養清單、產生 reason
  S-->>R: Advice
  R-->>C: 200 Advice JSON
```

**文字說明**
1. **Router** 從路徑取出 `scanId`，確認是 uuid 格式，呼叫 `AdviceService.getAdvice`。
2. **Service** 透過 `ScanRepository` 找掃描；不存在就回報錯誤，Router 轉成 404。
3. **Service** 檢查前提（BR-05）：掃描必須辨識完成，且 pending 數為 0；否則回報錯誤，Router 轉成 409，並附上 pending 筆數。
4. **Service** 透過 `DetectionRepository` 取出有效結果（BR-06），並取得飾品種類總數。
5. **Service** 計算建議：
   - **放生候選**：只看有飾品的結果，依「飾品種類 × 顏色」分組（BR-01）；每組保留 order 最小的那隻，其餘列為候選（BR-08）。沒有飾品的不列入（BR-09）。
   - **培養清單**：先算出每個顏色已收集幾種飾品，`missingDecorCount = 飾品種類總數 − 已收集數`；沒有飾品的皮克敏依 missingDecorCount 由多到少排，同數時 order 小的在前（BR-10）。
   - 每一筆都產生 `reason`，例如「咖啡杯·紅色共 3 隻，保留最先出現的 order 1」。
6. **Router** 把結果轉成 OpenAPI 的 `Advice` schema，回傳 200。

**補充：POST /scans 是非同步流程**
Router 收到截圖 → ScanService 檢查 BR-02 → 建立 `status = processing` 的 Scan → 立即回 202。背景再呼叫 RecognitionClient，取得結果後依 BR-03 寫入 Detection，並把 Scan 改成 `needs_review`（有 pending）、`completed`（沒有 pending）或 `failed`。

## 4. Data Model

### 4.1 ER 圖
```mermaid
erDiagram
  SCAN ||--o{ DETECTION : "包含"
  DECOR_TYPE |o--o{ DETECTION : "被辨識為"
  SCAN {
    uuid scan_id PK
    string status
    int screenshot_count
    datetime created_at
  }
  DETECTION {
    uuid detection_id PK
    uuid scan_id FK
    int order_no
    string color
    string decor_type_id FK "可為 null"
    decimal confidence
    string review_status
  }
  DECOR_TYPE {
    string decor_type_id PK
    string name
    string location_category
  }
```

### 4.2 Entity 說明
**Scan（掃描）**
| 欄位 | 型別 | 限制 | 說明 |
|---|---|---|---|
| scan_id | uuid | PK | 掃描編號 |
| status | string | processing／needs_review／completed／failed | 處理狀態 |
| screenshot_count | int | 1–20 | 上傳張數（BR-02） |
| created_at | datetime | 必填 | 建立時間 |

**Detection（辨識結果）**
| 欄位 | 型別 | 限制 | 說明 |
|---|---|---|---|
| detection_id | uuid | PK | 辨識結果編號 |
| scan_id | uuid | FK → Scan，必填 | 屬於哪次掃描 |
| order_no | int | ≥ 1；(scan_id, order_no) 唯一 | 清單順序（BR-07） |
| color | string | 8 種顏色 enum | 皮克敏顏色 |
| decor_type_id | string | FK → DecorType，**可為 null** | null 代表沒有飾品 |
| confidence | decimal | 0–1 | 辨識信心值 |
| review_status | string | auto_accepted／pending／confirmed／rejected | 確認狀態（BR-03、BR-04） |

**DecorType（飾品種類，唯讀參考資料）**
| 欄位 | 型別 | 限制 | 說明 |
|---|---|---|---|
| decor_type_id | string | PK，格式 `D` + 兩位數 | 例如 D01 |
| name | string | 必填 | 例如 咖啡杯 |
| location_category | string | 必填 | 例如 咖啡廳 |

### 4.3 關係
- **Scan 1 — N Detection**：一次掃描有多筆辨識結果；每筆結果只屬於一次掃描。
- **DecorType 0..1 — N Detection**：一筆結果最多對應一種飾品，沒有飾品時 FK 為 null；同一種飾品可以出現在多筆結果中。

欄位名稱在資料表用 snake_case（`order_no`），在 API 用 camelCase（`order`）。`order` 是 SQL 保留字，所以資料表改叫 `order_no`，由 Repository 負責轉換。

### 4.4 OpenAPI Schema 不等於資料表
| OpenAPI Schema | 對應方式 |
|---|---|
| `Scan` | 對應 Scan 表；其中 `pendingCount` **不儲存**，查詢時由 Detection 計算，避免兩邊數字不一致 |
| `ScanDetail` | Scan 加上該次的 Detection 清單 |
| `Detection` | 對應 Detection 表；資料表存 `decor_type_id`，API 回傳展開後的 `DecorType` 物件 |
| `Advice`、`ReleaseCandidate`、`FeedPriorityItem` | **沒有對應的資料表**，每次由 AdviceService 即時計算 |
| `Error` | 沒有對應的資料表，由 Router 產生 |

**為什麼 Advice 不儲存？** 玩家確認或重掃後，建議就會改變。即時計算能保證建議永遠和目前的辨識結果一致，而且資料量小（一次最多數百隻），計算成本很低。

## 5. 可追蹤性（Traceability）

**範例一：亮點「放生建議」**
| 層級 | 對應項目 |
|---|---|
| Requirement | FR-04 取得收集建議；BR-08 保留最先出現的那隻；AC-04-2 |
| API | `GET /scans/{scanId}/advice` → 200 |
| OpenAPI Schema | `Advice.releaseCandidates[]` → `ReleaseCandidate`（`keptOrder`、`reason`） |
| Component | `AdviceRouter` → `AdviceService`（分組與保留規則）→ `DetectionRepository.listEffective` |
| Entity | `Detection`（`order_no`、`color`、`decor_type_id`、`review_status`）、`DecorType` |

**範例二：確認辨識結果**
| 層級 | 對應項目 |
|---|---|
| Requirement | FR-03 確認辨識結果；BR-04 只能確認 pending 一次；AC-03-2 |
| API | `PATCH /scans/{scanId}/detections/{detectionId}` → 200／409 |
| OpenAPI Schema | `ReviewDetectionRequest` → `Detection`；錯誤為 `Error`（`DETECTION_ALREADY_REVIEWED`） |
| Component | `ScanRouter` → `ReviewService`（檢查狀態、更新 Scan 狀態）→ `DetectionRepository`、`ScanRepository` |
| Entity | `Detection.review_status`、`Scan.status` |

## 6. 實作前仍需確認的事項
- 背景辨識要用哪種機制（工作佇列或背景任務），本次不決定。
- 上傳同時有多種錯誤（例如張數超過且含 PDF）時要先回哪一個，本次不定義，留到實作時決定。
- 舊掃描的保存期限尚未定義（見 Requirements 待確認事項）。
- 辨識元件的實際服務與回應時間，會影響 NFR-02 能否達成。
