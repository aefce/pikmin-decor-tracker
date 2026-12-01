/**
 * 懸浮泡泡擷取完成後，自動上傳截圖並打開辨識結果。
 *
 * 原生服務擷取完會把 App 帶回前景；這裡在 App 回到前景或收到完成事件時，
 * 取走截圖（取走後原生端即清空，不會重複上傳）並呼叫 POST /scans。
 */
import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { AppState } from 'react-native';

import { addCaptureFinishedListener, consumeLastCapture, isOverlaySupported } from '../../modules/pikmin-overlay';
import { ApiError, createScan } from './api';

export interface CaptureUploadState {
  uploadingCount: number;
  error: string | null;
}

export function useCaptureUpload(): [CaptureUploadState, () => void] {
  const [uploadingCount, setUploadingCount] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOverlaySupported) return;
    let busy = false;

    async function uploadPendingCapture() {
      if (busy) return;
      const result = consumeLastCapture();
      if (!result || result.frames.length === 0) return;
      busy = true;
      setError(null);
      setUploadingCount(result.frames.length);
      try {
        const scan = await createScan(result.frames);
        router.push({ pathname: '/scans/[scanId]', params: { scanId: scan.scanId } });
      } catch (e) {
        setError(e instanceof ApiError ? e.message : '上傳截圖失敗，請再試一次。');
      } finally {
        busy = false;
        setUploadingCount(0);
      }
    }

    // App 被原生服務重新啟動時，結果可能早於監聽器註冊，所以啟動後也檢查一次。
    const initial = setTimeout(uploadPendingCapture, 0);
    const appState = AppState.addEventListener('change', (state) => {
      if (state === 'active') uploadPendingCapture();
    });
    const finished = addCaptureFinishedListener(uploadPendingCapture);
    return () => {
      clearTimeout(initial);
      appState.remove();
      finished.remove();
    };
  }, []);

  return [{ uploadingCount, error }, () => setError(null)];
}
