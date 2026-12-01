# 皮克敏飾品小幫手｜手機 App（Expo）

React Native（Expo SDK 58）＋ Expo Router，加上一個 Android 原生模組（懸浮泡泡與螢幕擷取）。畫面設計見 Figma「皮克敏飾品小幫手 – 懸浮模式 UI」。

| 畫面／模組 | 檔案 | 對應 API |
|---|---|---|
| 首頁：懸浮泡泡、相簿上傳 | `src/app/index.tsx` | `POST /scans` |
| 辨識結果與確認 | `src/app/scans/[scanId]/index.tsx` | `GET /scans/{scanId}`、`PATCH .../detections/{detectionId}` |
| 整理建議（放生／培養／保護） | `src/app/scans/[scanId]/advice.tsx` | `GET /scans/{scanId}/advice` |
| 擷取完成自動上傳 | `src/lib/useCaptureUpload.ts` | `POST /scans` |
| 懸浮泡泡＋螢幕擷取（Kotlin） | `modules/pikmin-overlay/` | — |

## 懸浮泡泡怎麼運作
1. App 裡按「開啟懸浮泡泡」。第一次要允許「顯示在其他應用程式上層」，接著系統詢問是否擷取螢幕，選「整個螢幕」。
2. 切到皮克敏 Bloom 打開皮克敏清單，點泡泡的「整理」。
3. 慢慢往下捲。泡泡每 0.7 秒看一次畫面，畫面有明顯變化才存一張（最多 20 張），泡泡上會顯示張數。
4. 點泡泡的「完成」，自動回到小幫手、上傳截圖、打開辨識結果。

只讀取畫面，不會點擊或操作遊戲。截圖存在 App 的快取資料夾。目前泡泡本身也會出現在截圖裡；辨識仍是模擬元件，暫時不影響。

懸浮泡泡只有 Android **開發版**才有；在 Expo Go 執行時，首頁會改用相簿上傳。

## 建置 Android 開發版（第一次）
需要 Android Studio（使用它內建的 JDK）與 Android SDK 36。在 PowerShell：

```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
$env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
cd "D:\大四上\pikmin-decor-tracker\mobile"
npx expo run:android
```

手機用 USB 連接電腦，並在手機的「開發人員選項」開啟「USB 偵錯」。`npx expo run:android` 會建置、安裝並啟動 App。`android/` 資料夾由 `expo prebuild` 產生，不提交到 Git。

## 測試後端連線
1. 電腦啟動後端，讓同一個 Wi-Fi 的手機連得到（在 repo 根目錄）：
   ```powershell
   .\.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
2. 在 App 最下方填入電腦的區網 IP，例如 `http://10.108.157.79:8000`。

辨識目前是模擬元件，不管上傳什麼都回傳 Requirements 第 9 節的模擬皮克敏。後端設定 `MOCK_RECOGNITION_SCENARIO=with_protected` 可以看到「受保護」分頁的效果。

## 開發指令
```powershell
npx tsc --noEmit   # 型別檢查
npx expo lint      # Lint
npx expo-doctor    # 檢查套件相容性
```

`package.json` 的 `overrides` 把 `react-dom` 固定在 19.3.0，因為 Expo Router 的網頁相依套件會拉進 19.3.1，與 `react@19.3.0` 衝突，導致 `npm install` 失敗。
