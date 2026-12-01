/** 整理建議（FR-04），版面對應 Figma「③ 結果面板」。 */
import * as Clipboard from 'expo-clipboard';
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import {
  Advice,
  ApiError,
  COLOR_LABELS,
  PikminColor,
  ReleaseGroup,
  getAdvice,
  groupReleaseCandidates,
} from '@/lib/api';
import { colors, ui } from '@/lib/theme';

type Tab = 'release' | 'feed' | 'protected';

const SWATCH: Record<PikminColor, string> = {
  red: '#E0533D',
  yellow: '#F2C230',
  blue: '#3C79D8',
  purple: '#7A4BB5',
  white: '#D9DBDF',
  rock: '#7C8087',
  winged: '#E58BC0',
  ice: '#8FD3E8',
};

export default function AdviceScreen() {
  const { scanId } = useLocalSearchParams<{ scanId: string }>();
  const [advice, setAdvice] = useState<Advice | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>('release');

  useEffect(() => {
    getAdvice(scanId)
      .then(setAdvice)
      .catch((e) => setError(e instanceof ApiError ? e.message : '讀取建議失敗，請再試一次。'));
  }, [scanId]);

  const groups = useMemo(() => (advice ? groupReleaseCandidates(advice.releaseCandidates) : []), [advice]);

  if (!advice) {
    return (
      <View style={[ui.screen, styles.center]}>
        {error ? <Text style={ui.error}>{error}</Text> : <ActivityIndicator color={colors.leaf} />}
      </View>
    );
  }

  return (
    <ScrollView style={ui.screen} contentContainerStyle={ui.content}>
      <View style={styles.stats}>
        <Stat value={advice.releaseCandidates.length} label="可放生" fg={colors.release} bg={colors.releaseSoft} />
        <Stat value={advice.feedPriority.length} label="優先培養" fg={colors.leaf} bg={colors.leafSoft} />
        <Stat value={advice.protectedItems.length} label="受保護" fg="#5A606B" bg="#ECEDEF" />
      </View>

      <View style={styles.tabs}>
        {(
          [
            ['release', '放生'],
            ['feed', '培養'],
            ['protected', '保護'],
          ] as const
        ).map(([key, label]) => (
          <Pressable key={key} style={[styles.tab, tab === key && styles.tabActive]} onPress={() => setTab(key)}>
            <Text style={[styles.tabText, tab === key && styles.tabTextActive]}>{label}</Text>
          </Pressable>
        ))}
      </View>

      {tab === 'release' && <ReleaseList groups={groups} />}
      {tab === 'feed' && <FeedList advice={advice} />}
      {tab === 'protected' && <ProtectedList advice={advice} />}

      <Pressable style={ui.buttonSecondary} onPress={() => router.dismissAll()}>
        <Text style={ui.buttonSecondaryText}>放生後重新掃描</Text>
      </Pressable>
    </ScrollView>
  );
}

function Stat({ value, label, fg, bg }: { value: number; label: string; fg: string; bg: string }) {
  return (
    <View style={[styles.stat, { backgroundColor: bg }]}>
      <Text style={[styles.statValue, { color: fg }]}>{value}</Text>
      <Text style={[styles.statLabel, { color: fg }]}>{label}</Text>
    </View>
  );
}

function ReleaseList({ groups }: { groups: ReleaseGroup[] }) {
  if (groups.length === 0) return <Empty text="沒有重複的飾品皮克敏。" />;
  return (
    <View style={styles.list}>
      <Text style={ui.muted}>
        每組保留最早取得的 1 隻，圖鑑紀錄放生後仍會保留。複製搜尋字貼到遊戲的搜尋欄，依日期排序後，長按多選第 2 隻之後的放生。
      </Text>
      {groups.map((g) => (
        <ReleaseGroupCard key={g.key} group={g} />
      ))}
    </View>
  );
}

function ReleaseGroupCard({ group }: { group: ReleaseGroup }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    await Clipboard.setStringAsync(group.searchQuery);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  return (
    <View style={styles.card}>
      <View style={styles.cardHead}>
        <View style={[styles.swatch, { backgroundColor: SWATCH[group.color] }]} />
        <Text style={[styles.cardTitle, styles.flex]}>
          {group.decorType.name} · {COLOR_LABELS[group.color]}
        </Text>
        <Text style={styles.cardCount}>
          {group.total} 隻 → 放生 {group.releaseOrders.length}
        </Text>
      </View>
      <Text style={ui.muted}>保留清單第 {group.keptOrder} 隻；建議放生第 {group.releaseOrders.join('、')} 隻</Text>
      <View style={styles.query}>
        <Text style={[styles.queryText, styles.flex]} selectable>
          {group.searchQuery}
        </Text>
        <Pressable style={styles.copy} onPress={copy}>
          <Text style={styles.copyText}>{copied ? '已複製' : '複製搜尋字'}</Text>
        </Pressable>
      </View>
    </View>
  );
}

function FeedList({ advice }: { advice: Advice }) {
  if (advice.feedPriority.length === 0) return <Empty text="每隻皮克敏都已經有飾品了。" />;
  return (
    <View style={styles.list}>
      <Text style={ui.muted}>
        還沒有飾品的皮克敏，依該顏色還缺幾種飾品排序（共 {advice.totalDecorTypes} 種）。在遊戲搜尋「!decor」可以找出它們。
      </Text>
      {advice.feedPriority.map((f) => (
        <View key={f.detectionId} style={[styles.card, styles.row]}>
          <Text style={styles.rank}>{f.rank}</Text>
          <View style={[styles.swatch, { backgroundColor: SWATCH[f.color] }]} />
          <View style={styles.flex}>
            <Text style={styles.cardTitle}>
              {COLOR_LABELS[f.color]}（清單第 {f.order} 隻）
            </Text>
            <Text style={ui.muted}>{f.reason}</Text>
          </View>
        </View>
      ))}
    </View>
  );
}

function ProtectedList({ advice }: { advice: Advice }) {
  if (advice.protectedItems.length === 0) return <Empty text="這次沒有掃到受保護的飾品。" />;
  return (
    <View style={styles.list}>
      <Text style={ui.muted}>活動限定、稀有等很難再取得的飾品，即使重複也不建議放生。</Text>
      {advice.protectedItems.map((p) => (
        <View key={p.detectionId} style={[styles.card, styles.row]}>
          <View style={[styles.swatch, { backgroundColor: SWATCH[p.color] }]} />
          <View style={styles.flex}>
            <Text style={styles.cardTitle}>
              {p.decorType.name} · {COLOR_LABELS[p.color]}（清單第 {p.order} 隻）
            </Text>
            <Text style={ui.muted}>{p.reason}</Text>
          </View>
        </View>
      ))}
    </View>
  );
}

function Empty({ text }: { text: string }) {
  return (
    <View style={ui.card}>
      <Text style={ui.body}>{text}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  center: { alignItems: 'center', justifyContent: 'center', padding: 24 },
  flex: { flex: 1 },
  stats: { flexDirection: 'row', gap: 8 },
  stat: { flex: 1, alignItems: 'center', paddingVertical: 10, borderRadius: 12 },
  statValue: { fontSize: 26, fontWeight: '800', fontVariant: ['tabular-nums'] },
  statLabel: { fontSize: 12, fontWeight: '600' },
  tabs: { flexDirection: 'row', backgroundColor: '#EFE8DC', borderRadius: 10, padding: 4, gap: 4 },
  tab: { flex: 1, alignItems: 'center', paddingVertical: 7, borderRadius: 8 },
  tabActive: { backgroundColor: colors.surface },
  tabText: { fontSize: 14, color: '#7A7066', fontWeight: '500' },
  tabTextActive: { color: colors.text, fontWeight: '700' },
  list: { gap: 10 },
  card: {
    backgroundColor: colors.surface,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#E6DCCF',
    padding: 14,
    gap: 8,
  },
  row: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  cardHead: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  cardTitle: { fontSize: 15, fontWeight: '700', color: colors.text },
  cardCount: { fontSize: 13, fontWeight: '700', color: colors.release },
  swatch: { width: 14, height: 14, borderRadius: 7 },
  rank: { width: 20, textAlign: 'center', fontWeight: '800', color: colors.leaf },
  query: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: colors.bg,
    borderRadius: 8,
    paddingLeft: 10,
    paddingRight: 6,
    paddingVertical: 6,
  },
  queryText: { fontSize: 13, color: colors.text },
  copy: { backgroundColor: colors.leaf, borderRadius: 6, paddingHorizontal: 10, paddingVertical: 6 },
  copyText: { color: '#fff', fontSize: 12, fontWeight: '700' },
});
