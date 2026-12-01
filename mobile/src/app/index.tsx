/** 首頁：開啟懸浮泡泡（主要流程），或從相簿選截圖上傳（備用流程）（FR-01）。 */
import * as ImagePicker from 'expo-image-picker';
import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { ActivityIndicator, AppState, Image, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';

import {
  canDrawOverlays,
  isOverlaySupported,
  isRunning,
  openOverlaySettings,
  startOverlay,
  stopOverlay,
} from '../../modules/pikmin-overlay';
import { ApiError, createScan, getBaseUrl, setBaseUrl } from '@/lib/api';
import { colors, ui } from '@/lib/theme';

const MAX_SCREENSHOTS = 20;

export default function HomeScreen() {
  const [serverUrl, setServerUrl] = useState(getBaseUrl());

  return (
    <ScrollView style={ui.screen} contentContainerStyle={ui.content} keyboardShouldPersistTaps="handled">
      {isOverlaySupported ? <OverlayCard onBeforeStart={() => setBaseUrl(serverUrl)} /> : <OverlayUnavailable />}
      <GalleryCard onBeforeUpload={() => setBaseUrl(serverUrl)} />

      <View style={ui.card}>
        <Text style={ui.muted}>伺服器網址（電腦上執行後端時，填電腦的區網 IP）</Text>
        <TextInput
          style={styles.input}
          value={serverUrl}
          onChangeText={setServerUrl}
          onEndEditing={() => setBaseUrl(serverUrl)}
          autoCapitalize="none"
          autoCorrect={false}
          keyboardType="url"
          placeholder="http://192.168.0.10:8000"
        />
      </View>

      <Text style={styles.disclaimer}>
        粉絲自製工具，與 Nintendo、Niantic 無關。只讀取畫面，不連線遊戲、不代替你操作。
      </Text>
    </ScrollView>
  );
}

/** 主要流程：懸浮泡泡＋自動擷取（Android 開發版才有）。 */
function OverlayCard({ onBeforeStart }: { onBeforeStart: () => void }) {
  const [permitted, setPermitted] = useState(canDrawOverlays());
  const [running, setRunning] = useState(isRunning());
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // 從系統設定或遊戲回來時，重新讀取權限與泡泡狀態。
  useEffect(() => {
    const sub = AppState.addEventListener('change', (state) => {
      if (state === 'active') {
        setPermitted(canDrawOverlays());
        setRunning(isRunning());
      }
    });
    return () => sub.remove();
  }, []);

  async function start() {
    setError(null);
    setStarting(true);
    try {
      onBeforeStart();
      await startOverlay();
      setRunning(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : '無法開啟懸浮泡泡。');
    } finally {
      setStarting(false);
    }
  }

  function stop() {
    stopOverlay();
    setRunning(false);
  }

  return (
    <View style={[ui.card, styles.overlayCard]}>
      <Text style={ui.title}>懸浮泡泡</Text>
      <Text style={ui.body}>泡泡會浮在遊戲上。打開皮克敏清單，點泡泡後慢慢往下捲，不用自己截圖。</Text>

      {!permitted ? (
        <>
          <Text style={ui.muted}>第一次使用需要允許「顯示在其他應用程式上層」。</Text>
          <Pressable style={ui.button} onPress={openOverlaySettings}>
            <Text style={ui.buttonText}>前往允許</Text>
          </Pressable>
        </>
      ) : running ? (
        <>
          <Steps />
          <Pressable style={ui.buttonSecondary} onPress={stop}>
            <Text style={ui.buttonSecondaryText}>關閉懸浮泡泡</Text>
          </Pressable>
        </>
      ) : (
        <>
          <Pressable style={[ui.button, starting && ui.disabled]} onPress={start} disabled={starting}>
            {starting ? <ActivityIndicator color="#fff" /> : <Text style={ui.buttonText}>開啟懸浮泡泡</Text>}
          </Pressable>
          <Text style={ui.muted}>接著系統會詢問是否允許擷取螢幕，請選「整個螢幕」。</Text>
        </>
      )}
      {error && <Text style={ui.error}>{error}</Text>}
    </View>
  );
}

function Steps() {
  const steps = ['切換到皮克敏 Bloom，打開皮克敏清單', '點泡泡的「整理」開始擷取', '慢慢往下捲到清單底部', '點泡泡的「完成」，自動回到這裡看建議'];
  return (
    <View style={styles.steps}>
      {steps.map((s, i) => (
        <View key={s} style={styles.stepRow}>
          <Text style={styles.stepNo}>{i + 1}</Text>
          <Text style={[ui.body, styles.flex]}>{s}</Text>
        </View>
      ))}
    </View>
  );
}

function OverlayUnavailable() {
  return (
    <View style={ui.card}>
      <Text style={ui.title}>懸浮泡泡</Text>
      <Text style={ui.muted}>
        目前的 App 沒有懸浮泡泡功能（例如在 Expo Go 執行）。請安裝 Android 開發版，或先用下方的相簿上傳。
      </Text>
    </View>
  );
}

/** 備用流程：從相簿選截圖上傳。 */
function GalleryCard({ onBeforeUpload }: { onBeforeUpload: () => void }) {
  const [images, setImages] = useState<ImagePicker.ImagePickerAsset[]>([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function pickScreenshots() {
    setError(null);
    const result = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ['images'],
      allowsMultipleSelection: true,
      orderedSelection: true,
      selectionLimit: MAX_SCREENSHOTS,
      quality: 1,
    });
    if (!result.canceled) {
      setImages(result.assets.slice(0, MAX_SCREENSHOTS));
    }
  }

  async function upload() {
    setError(null);
    setUploading(true);
    try {
      onBeforeUpload();
      const scan = await createScan(images.map((a) => a.uri));
      setImages([]);
      router.push({ pathname: '/scans/[scanId]', params: { scanId: scan.scanId } });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : '上傳失敗，請再試一次。');
    } finally {
      setUploading(false);
    }
  }

  return (
    <View style={ui.card}>
      <Text style={ui.title}>從相簿上傳</Text>
      <Text style={ui.muted}>已經截好圖的話，依捲動順序選取（最多 {MAX_SCREENSHOTS} 張）。</Text>
      <Pressable style={ui.buttonSecondary} onPress={pickScreenshots} disabled={uploading}>
        <Text style={ui.buttonSecondaryText}>{images.length ? '重新選擇截圖' : '從相簿選擇截圖'}</Text>
      </Pressable>
      {images.length > 0 && (
        <>
          <ScrollView horizontal contentContainerStyle={styles.thumbs}>
            {images.map((a, i) => (
              <View key={a.uri}>
                <Image source={{ uri: a.uri }} style={styles.thumb} />
                <Text style={styles.thumbIndex}>{i + 1}</Text>
              </View>
            ))}
          </ScrollView>
          <Pressable style={[ui.button, uploading && ui.disabled]} onPress={upload} disabled={uploading}>
            {uploading ? <ActivityIndicator color="#fff" /> : <Text style={ui.buttonText}>上傳 {images.length} 張截圖</Text>}
          </Pressable>
        </>
      )}
      {error && <Text style={ui.error}>{error}</Text>}
    </View>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  overlayCard: { borderColor: colors.leaf, borderWidth: 1 },
  steps: { gap: 8 },
  stepRow: { flexDirection: 'row', alignItems: 'flex-start', gap: 10 },
  stepNo: {
    width: 22,
    height: 22,
    borderRadius: 11,
    backgroundColor: colors.leafSoft,
    color: colors.leaf,
    textAlign: 'center',
    lineHeight: 22,
    fontWeight: '700',
    overflow: 'hidden',
  },
  thumbs: { gap: 8 },
  thumb: { width: 72, height: 128, borderRadius: 6, backgroundColor: colors.line },
  thumbIndex: {
    position: 'absolute',
    top: 4,
    left: 4,
    backgroundColor: colors.leaf,
    color: '#fff',
    fontSize: 12,
    fontWeight: '700',
    paddingHorizontal: 6,
    borderRadius: 8,
    overflow: 'hidden',
  },
  input: {
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: 8,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 15,
    color: colors.text,
    backgroundColor: colors.bg,
  },
  disclaimer: { fontSize: 12, lineHeight: 18, color: colors.muted, textAlign: 'center' },
});
