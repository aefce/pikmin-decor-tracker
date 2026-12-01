/**
 * 後端 API 客戶端。型別與 docs/03-openapi.yaml 的 components.schemas 一致。
 */
import { File } from 'expo-file-system';

export type PikminColor = 'red' | 'yellow' | 'blue' | 'purple' | 'white' | 'rock' | 'winged' | 'ice';
export type ScanStatus = 'processing' | 'needs_review' | 'completed' | 'failed';
export type ReviewStatus = 'auto_accepted' | 'pending' | 'confirmed' | 'rejected';

export interface DecorType {
  decorTypeId: string;
  name: string;
  locationCategory: string;
  /** 活動限定、稀有等難以再取得的飾品，一律不建議放生。 */
  isProtected: boolean;
}

export interface Detection {
  detectionId: string;
  order: number;
  color: PikminColor;
  decorType: DecorType | null;
  confidence: number;
  reviewStatus: ReviewStatus;
}

export interface Scan {
  scanId: string;
  status: ScanStatus;
  screenshotCount: number;
  pendingCount: number;
  createdAt: string;
}

export interface ScanDetail extends Scan {
  detections: Detection[];
}

export interface ReleaseCandidate {
  detectionId: string;
  order: number;
  color: PikminColor;
  decorType: DecorType;
  keptOrder: number;
  reason: string;
}

export interface FeedPriorityItem {
  rank: number;
  detectionId: string;
  order: number;
  color: PikminColor;
  missingDecorCount: number;
  reason: string;
}

export interface ProtectedItem {
  detectionId: string;
  order: number;
  color: PikminColor;
  decorType: DecorType;
  reason: string;
}

export interface Advice {
  scanId: string;
  totalDecorTypes: number;
  releaseCandidates: ReleaseCandidate[];
  feedPriority: FeedPriorityItem[];
  protectedItems: ProtectedItem[];
}

interface ErrorBody {
  code: string;
  message: string;
  details: { field: string; issue: string }[];
}

/** 後端回傳的錯誤，message 是可以直接顯示給玩家的說明。 */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details: ErrorBody['details'] = [],
  ) {
    super(message);
  }
}

export const COLOR_LABELS: Record<PikminColor, string> = {
  red: '紅色',
  yellow: '黃色',
  blue: '藍色',
  purple: '紫色',
  white: '白色',
  rock: '岩石',
  winged: '羽翼',
  ice: '冰',
};

const DEFAULT_BASE_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://192.168.0.10:8000';
let baseUrl = DEFAULT_BASE_URL;

export function getBaseUrl(): string {
  return baseUrl;
}

export function setBaseUrl(url: string): void {
  baseUrl = url.trim().replace(/\/+$/, '');
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${baseUrl}${path}`, init);
  } catch {
    throw new ApiError(0, 'NETWORK_ERROR', `連不到伺服器 ${baseUrl}，請確認網址，以及手機和電腦在同一個 Wi-Fi。`);
  }
  if (res.ok) {
    return (await res.json()) as T;
  }
  let body: ErrorBody | undefined;
  try {
    body = (await res.json()) as ErrorBody;
  } catch {
    // 非預期的錯誤格式，下面用通用訊息。
  }
  throw new ApiError(res.status, body?.code ?? 'UNKNOWN', body?.message ?? `伺服器回應 ${res.status}`, body?.details);
}

/** POST /scans：上傳截圖，建立一次掃描（FR-01）。 */
export function createScan(imageUris: string[]): Promise<Scan> {
  const form = new FormData();
  for (const uri of imageUris) {
    form.append('screenshots', new File(uri));
  }
  return request<Scan>('/scans', { method: 'POST', body: form });
}

/** GET /scans/{scanId}（FR-02）。 */
export function getScan(scanId: string): Promise<ScanDetail> {
  return request<ScanDetail>(`/scans/${encodeURIComponent(scanId)}`);
}

/** PATCH /scans/{scanId}/detections/{detectionId}（FR-03）。 */
export function reviewDetection(
  scanId: string,
  detectionId: string,
  reviewStatus: 'confirmed' | 'rejected',
): Promise<Detection> {
  return request<Detection>(`/scans/${encodeURIComponent(scanId)}/detections/${encodeURIComponent(detectionId)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ reviewStatus }),
  });
}

/** GET /scans/{scanId}/advice（FR-04）。 */
export function getAdvice(scanId: string): Promise<Advice> {
  return request<Advice>(`/scans/${encodeURIComponent(scanId)}/advice`);
}

/** 遊戲搜尋欄使用的顏色關鍵字。 */
const COLOR_KEYWORDS: Record<PikminColor, string> = {
  red: 'red',
  yellow: 'yellow',
  blue: 'blue',
  purple: 'purple',
  white: 'white',
  rock: 'rock',
  winged: 'winged',
  ice: 'ice',
};

export interface ReleaseGroup {
  key: string;
  decorType: DecorType;
  color: PikminColor;
  /** 同組總數（含保留的那隻）。 */
  total: number;
  keptOrder: number;
  releaseOrders: number[];
  /** 貼到遊戲搜尋欄的字串；排除最愛，避免誤放生。 */
  searchQuery: string;
}

/** 把放生候選依「飾品 × 顏色」分組，對應結果面板的卡片。 */
export function groupReleaseCandidates(candidates: ReleaseCandidate[]): ReleaseGroup[] {
  const groups = new Map<string, ReleaseGroup>();
  for (const c of candidates) {
    const key = `${c.decorType.decorTypeId}-${c.color}`;
    const group = groups.get(key) ?? {
      key,
      decorType: c.decorType,
      color: c.color,
      total: 1,
      keptOrder: c.keptOrder,
      releaseOrders: [],
      searchQuery: `${c.decorType.name} & ${COLOR_KEYWORDS[c.color]} & !favorite`,
    };
    group.releaseOrders.push(c.order);
    group.total = group.releaseOrders.length + 1;
    groups.set(key, group);
  }
  return [...groups.values()].sort((a, b) => b.releaseOrders.length - a.releaseOrders.length);
}

export function describePikmin(color: PikminColor, decor: DecorType | null): string {
  return decor ? `${decor.name}·${COLOR_LABELS[color]}` : `${COLOR_LABELS[color]}（沒有飾品）`;
}
