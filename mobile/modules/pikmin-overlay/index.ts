/**
 * 懸浮泡泡與螢幕擷取（Android 原生模組）的 JS 介面。
 *
 * 在 Expo Go 或 iOS 上沒有這個原生模組，isOverlaySupported 會是 false，
 * App 改用「從相簿選截圖」的流程。
 */
import { NativeModule, Platform, requireOptionalNativeModule } from 'expo';

export interface CaptureResult {
  /** 依擷取順序排列的截圖 file:// URI。 */
  frames: string[];
  /** 是否因為達到 20 張上限而自動結束。 */
  reachedLimit: boolean;
}

type Events = {
  onCaptureFinished: (result: CaptureResult) => void;
};

declare class PikminOverlayNativeModule extends NativeModule<Events> {
  canDrawOverlays(): boolean;
  openOverlaySettings(): void;
  isRunning(): boolean;
  start(): Promise<boolean>;
  stop(): void;
  consumeLastCapture(): CaptureResult | null;
}

const native =
  Platform.OS === 'android' ? requireOptionalNativeModule<PikminOverlayNativeModule>('PikminOverlay') : null;

export const isOverlaySupported = native != null;

export function canDrawOverlays(): boolean {
  return native?.canDrawOverlays() ?? false;
}

export function openOverlaySettings(): void {
  native?.openOverlaySettings();
}

export function isRunning(): boolean {
  return native?.isRunning() ?? false;
}

/** 請使用者同意螢幕擷取，並開啟懸浮泡泡。 */
export async function startOverlay(): Promise<void> {
  if (!native) throw new Error('這個版本的 App 不支援懸浮泡泡。');
  await native.start();
}

export function stopOverlay(): void {
  native?.stop();
}

/** 取走最近一次擷取的截圖；沒有新結果時回傳 null。取走後就清空，不會重複上傳。 */
export function consumeLastCapture(): CaptureResult | null {
  return native?.consumeLastCapture() ?? null;
}

export function addCaptureFinishedListener(listener: () => void): { remove(): void } {
  if (!native) return { remove() {} };
  return native.addListener('onCaptureFinished', () => listener());
}
