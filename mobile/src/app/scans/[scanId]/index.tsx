/** 畫面二：查看辨識結果，確認認不準的（FR-02、FR-03）。 */
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { ApiError, Detection, ScanDetail, describePikmin, getScan, reviewDetection } from '@/lib/api';
import { colors, ui } from '@/lib/theme';

const POLL_MS = 1000;

export default function ScanScreen() {
  const { scanId } = useLocalSearchParams<{ scanId: string }>();
  const [scan, setScan] = useState<ScanDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  // 讀取掃描；辨識在背景進行，processing 時每秒重新查詢一次。
  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    getScanUntilReady();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };

    async function getScanUntilReady() {
      try {
        const next = await getScan(scanId);
        if (cancelled) return;
        setScan(next);
        setError(null);
        if (next.status === 'processing') timer = setTimeout(getScanUntilReady, POLL_MS);
      } catch (e) {
        if (!cancelled) setError(e instanceof ApiError ? e.message : '讀取失敗，請再試一次。');
      }
    }
  }, [scanId, reloadKey]);

  async function review(d: Detection, value: 'confirmed' | 'rejected') {
    setBusyId(d.detectionId);
    try {
      await reviewDetection(scanId, d.detectionId, value);
      setReloadKey((k) => k + 1);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : '送出失敗，請再試一次。');
    } finally {
      setBusyId(null);
    }
  }

  if (!scan) {
    return (
      <View style={[ui.screen, styles.center]}>
        {error ? <Text style={ui.error}>{error}</Text> : <ActivityIndicator color={colors.leaf} />}
      </View>
    );
  }

  const pending = scan.detections.filter((d) => d.reviewStatus === 'pending');

  return (
    <ScrollView style={ui.screen} contentContainerStyle={ui.content}>
      <StatusCard scan={scan} />
      {error && <Text style={ui.error}>{error}</Text>}

      {pending.length > 0 && (
        <View style={[ui.card, styles.pendingCard]}>
          <Text style={ui.title}>請確認這 {pending.length} 隻</Text>
          <Text style={ui.muted}>系統不太確定，確認完才會產生建議，避免放錯。</Text>
          {pending.map((d) => (
            <View key={d.detectionId} style={styles.pendingRow}>
              <View style={styles.flex}>
                <Text style={ui.body}>
                  第 {d.order} 隻：{describePikmin(d.color, d.decorType)}
                </Text>
                <Text style={ui.muted}>信心值 {Math.round(d.confidence * 100)}%</Text>
              </View>
              <Pressable
                style={[styles.choice, styles.choiceYes]}
                onPress={() => review(d, 'confirmed')}
                disabled={busyId !== null}
              >
                <Text style={styles.choiceYesText}>對</Text>
              </Pressable>
              <Pressable
                style={[styles.choice, styles.choiceNo]}
                onPress={() => review(d, 'rejected')}
                disabled={busyId !== null}
              >
                <Text style={styles.choiceNoText}>不對</Text>
              </Pressable>
            </View>
          ))}
        </View>
      )}

      {scan.status === 'completed' && (
        <Pressable
          style={ui.button}
          onPress={() => router.push({ pathname: '/scans/[scanId]/advice', params: { scanId } })}
        >
          <Text style={ui.buttonText}>查看收集建議</Text>
        </Pressable>
      )}

      {scan.detections.length > 0 && (
        <View style={ui.card}>
          <Text style={ui.title}>辨識到 {scan.detections.length} 隻</Text>
          {scan.detections.map((d) => (
            <View key={d.detectionId} style={styles.row}>
              <Text style={styles.order}>{d.order}</Text>
              <Text style={[ui.body, styles.flex]}>{describePikmin(d.color, d.decorType)}</Text>
              <ReviewBadge status={d.reviewStatus} />
            </View>
          ))}
        </View>
      )}
    </ScrollView>
  );
}

function StatusCard({ scan }: { scan: ScanDetail }) {
  const text = {
    processing: `正在辨識 ${scan.screenshotCount} 張截圖…`,
    needs_review: `辨識完成，還有 ${scan.pendingCount} 隻需要你確認。`,
    completed: '辨識完成，可以查看建議了。',
    failed: '辨識失敗，請重新截圖後再上傳。',
  }[scan.status];
  return (
    <View style={ui.card}>
      <View style={styles.row}>
        {scan.status === 'processing' && <ActivityIndicator color={colors.leaf} />}
        <Text style={[ui.body, scan.status === 'failed' && { color: colors.danger }]}>{text}</Text>
      </View>
    </View>
  );
}

function ReviewBadge({ status }: { status: Detection['reviewStatus'] }) {
  const map = {
    auto_accepted: { label: '已辨識', bg: colors.leafSoft, fg: colors.leaf },
    confirmed: { label: '已確認', bg: colors.leafSoft, fg: colors.leaf },
    pending: { label: '待確認', bg: colors.warnSoft, fg: colors.warn },
    rejected: { label: '不採用', bg: colors.line, fg: colors.muted },
  }[status];
  return <Text style={[styles.badge, { backgroundColor: map.bg, color: map.fg }]}>{map.label}</Text>;
}

const styles = StyleSheet.create({
  center: { alignItems: 'center', justifyContent: 'center', padding: 24 },
  flex: { flex: 1 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  order: { width: 24, textAlign: 'right', color: colors.muted, fontVariant: ['tabular-nums'] },
  badge: { fontSize: 12, fontWeight: '600', paddingHorizontal: 8, paddingVertical: 3, borderRadius: 10, overflow: 'hidden' },
  pendingCard: { borderColor: colors.warn, borderWidth: 1 },
  pendingRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  choice: { paddingHorizontal: 14, paddingVertical: 10, borderRadius: 8, minWidth: 56, alignItems: 'center' },
  choiceYes: { backgroundColor: colors.leaf },
  choiceYesText: { color: '#fff', fontWeight: '700' },
  choiceNo: { borderWidth: 1, borderColor: colors.muted },
  choiceNoText: { color: colors.text, fontWeight: '600' },
});
