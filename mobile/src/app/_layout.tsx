import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';

import { colors } from '@/lib/theme';
import { useCaptureUpload } from '@/lib/useCaptureUpload';

export default function RootLayout() {
  const [upload, clearError] = useCaptureUpload();

  return (
    <>
      <StatusBar style="dark" />
      <Stack
        screenOptions={{
          headerStyle: { backgroundColor: colors.bg },
          headerTintColor: colors.text,
          contentStyle: { backgroundColor: colors.bg },
        }}
      >
        <Stack.Screen name="index" options={{ title: '皮克敏飾品小幫手' }} />
        <Stack.Screen name="scans/[scanId]/index" options={{ title: '辨識結果' }} />
        <Stack.Screen name="scans/[scanId]/advice" options={{ title: '整理建議' }} />
      </Stack>

      {upload.uploadingCount > 0 && (
        <View style={styles.scrim}>
          <View style={styles.box}>
            <ActivityIndicator color={colors.leaf} />
            <Text style={styles.boxText}>正在上傳 {upload.uploadingCount} 張畫面…</Text>
          </View>
        </View>
      )}

      {upload.error && (
        <Pressable style={styles.toast} onPress={clearError}>
          <Text style={styles.toastText}>{upload.error}</Text>
          <Text style={styles.toastHint}>點一下關閉</Text>
        </Pressable>
      )}
    </>
  );
}

const styles = StyleSheet.create({
  scrim: {
    ...StyleSheet.absoluteFill,
    backgroundColor: 'rgba(0,0,0,0.35)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  box: {
    backgroundColor: colors.surface,
    borderRadius: 14,
    paddingHorizontal: 24,
    paddingVertical: 20,
    alignItems: 'center',
    gap: 10,
  },
  boxText: { fontSize: 15, color: colors.text },
  toast: {
    position: 'absolute',
    left: 16,
    right: 16,
    bottom: 32,
    backgroundColor: colors.danger,
    borderRadius: 12,
    padding: 14,
    gap: 2,
  },
  toastText: { color: '#fff', fontSize: 14, lineHeight: 20 },
  toastHint: { color: '#FFD9D5', fontSize: 12 },
});
