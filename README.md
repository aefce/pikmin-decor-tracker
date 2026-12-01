# 皮克敏飾品收集小幫手（Pikmin Decor Tracker）

> **設計狀態：Design Only（尚未實作）**
> 這個 Repository 只有規劃與設計文件，沒有程式碼、資料庫或測試。
>
> 本專案是課程作業中的粉絲自製輔助工具，與 Nintendo、Niantic 無關。系統只辨識玩家自己截下的畫面，不連線遊戲、不讀取或修改遊戲資料，也不代替玩家操作。

## 一句話價值
截幾張皮克敏清單的畫面上傳，系統自動辨識並列出「可以放生的重複飾品皮克敏」和「優先培養的無飾品皮克敏」，完全不用手動輸入。

## 使用者與問題
- **使用者**：皮克敏格子快滿、又想補齊飾品圖鑑的玩家。
- **問題**：
  - 格子滿了必須放生，但要一隻隻翻看「這種飾品、這個顏色我是不是已經有了」，很花時間，也容易放錯。
  - 沒有飾品的皮克敏很多，不知道先培養哪幾隻最划算。
  - 現有的整理方式都要自己記錄或打字，數量一多就放棄。

## 主要使用情境
小明的皮克敏格子剩 2 格。他在遊戲裡打開皮克敏清單，點畫面邊緣的浮動截圖按鈕，一邊捲動一邊截了 4 張畫面。小幫手辨識完，提示有 1 隻認不太準，小明點一下「對」。接著他看到 2 隻可以放生的皮克敏，每一隻都附上理由。他在遊戲裡放生後，再掃描一次，建議清單就更新成最新狀態。

## 系統亮點
**截圖就能整理，一次拿到「放生建議」與「培養建議」，每一筆都附上理由。**

- 例如：「咖啡杯·紅色共 3 隻，保留清單中最先出現的那隻，其餘 2 隻可放生」。
- 只要還有辨識信心不足、尚未確認的皮克敏，系統就**不提供任何建議**；玩家點一下確認完，才會產生建議，避免依不確定的資料放錯。
- 每次掃描都是一份完整快照，放生後重掃即可，不需要手動刪除紀錄。

## 核心使用流程
1. 截圖：Android 點浮動截圖按鈕；iPhone 用系統截圖後「分享」到小幫手。
2. 上傳：同一批截圖建立一次掃描（Scan），系統在背景辨識。
3. 確認：辨識信心不足的皮克敏，玩家點「對」或「不對」。
4. 查看建議：取得「可放生清單」與「優先培養清單」，每筆附理由。
5. 在遊戲裡手動放生，下次再掃描一次取得最新狀態。

## 本次不做什麼（Out of Scope）
- 不連線遊戲、不攔截網路流量、不修改 App，也不自動點擊或代替玩家操作。放生一定由玩家自己在遊戲裡完成。
- 不做即時錄影辨識，只處理玩家上傳的截圖。
- 不做帳號登入與多人分享，資料只屬於單一玩家。
- 不做地圖、定位或散步路線。
- 不使用遊戲的圖片、圖示等素材；飾品種類只以名稱與地點類別記錄。
- 不設計辨識模型本身。辨識視為外部元件，本設計只定義它的輸入、輸出與信心門檻；設計與驗證時以**模擬辨識元件**回傳固定結果，不依賴任何付費 API 或辨識服務。
- 不實作程式、資料庫或測試。本次只交設計文件。

## 文件與閱讀順序
| 順序 | 文件 | 內容 | 狀態 |
|---|---|---|---|
| 1 | [docs/01-requirements.md](docs/01-requirements.md) | 問題、情境、範圍、FR、Business Rules、Acceptance Criteria | 完成 |
| 2 | [docs/02-api-design.md](docs/02-api-design.md) | Resource、Method、Path、Status Code、需求對應 | 完成 |
| 3 | [docs/03-openapi.yaml](docs/03-openapi.yaml) | OpenAPI 3.1.0 契約 | 完成（已通過語法驗證） |
| 4 | [docs/04-architecture-data-model.md](docs/04-architecture-data-model.md) | 分層架構、Request Flow、Data Model、追蹤例子 | 完成 |
| 5 | [docs/05-ai-collaboration.md](docs/05-ai-collaboration.md) | AI 協作與修正紀錄 | 完成 |

## 實作（implementation 分支）
> `main` 分支只有設計文件，是作業繳交的版本。這一節與程式碼只存在於 `implementation` 分支。

依設計文件實作的後端第一版：FastAPI + SQLAlchemy，辨識使用模擬辨識元件（`MockRecognitionClient`）。

| 層 | 檔案 |
|---|---|
| Router | `app/routers.py` |
| Service（BR-02～BR-11） | `app/services.py` |
| Repository | `app/repositories.py` |
| 資料表 | `app/models.py` |
| 辨識元件介面與模擬實作 | `app/recognition.py` |
| 錯誤格式 | `app/errors.py` |

### 本機執行
```bash
python -m venv .venv
.venv\Scripts\activate        # macOS／Linux：source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --reload
```
開啟 http://127.0.0.1:8000/docs 可以看到 Swagger UI。預設使用 SQLite（`pikmin_demo.db`）；設定 `DATABASE_URL` 可改用 PostgreSQL。

模擬辨識情境用環境變數 `MOCK_RECOGNITION_SCENARIO` 切換：`with_pending`（預設）、`all_accepted`、`failed`。

### 測試
```bash
python -m pytest -q
```
- `tests/test_scans.py`、`test_review.py`、`test_advice.py`：每條 Acceptance Criteria 至少一個測試，測試名稱標示 AC 編號。
- `tests/test_contract.py`：實際回應必須符合 `docs/03-openapi.yaml` 的 Schema，且實作的路徑與契約完全一致。

### 與設計文件的差異
- **新增 BR-12 受保護飾品**（依遊戲研究加入）：活動限定、稀有等難以再取得的飾品，即使重複也不列入放生；也不算進 `totalDecorTypes`。`DecorType` 多了 `isProtected`，`Advice` 多了 `protectedItems`（`docs/03-openapi.yaml` 已在本分支更新）。模擬情境 `with_protected` 示範這條規則。
- 新增 `GET /health`，供部署檢查使用，不在 API 契約中。
- 上傳同時有多種錯誤時，設計未定義順序；實作採「張數 → 格式 → 大小」。
- 檔案格式以檔案開頭的位元組判斷是否為 PNG／JPEG，而不是相信 Client 宣告的類型。
