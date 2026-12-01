import { StyleSheet } from 'react-native';

export const colors = {
  bg: '#F3F6EF',
  surface: '#FFFFFF',
  text: '#1E2A1F',
  muted: '#5F6E60',
  line: '#D8E0D3',
  leaf: '#2F7D3A',
  leafSoft: '#E1F0DF',
  release: '#B5512A',
  releaseSoft: '#F8E6DD',
  warn: '#9A6A00',
  warnSoft: '#FFF3D1',
  danger: '#B3261E',
};

export const ui = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  content: { padding: 16, gap: 16, paddingBottom: 40 },
  card: {
    backgroundColor: colors.surface,
    borderRadius: 12,
    borderWidth: StyleSheet.hairlineWidth,
    borderColor: colors.line,
    padding: 16,
    gap: 10,
  },
  title: { fontSize: 18, fontWeight: '700', color: colors.text },
  body: { fontSize: 15, lineHeight: 22, color: colors.text },
  muted: { fontSize: 13, lineHeight: 19, color: colors.muted },
  error: { fontSize: 14, lineHeight: 20, color: colors.danger },
  button: {
    backgroundColor: colors.leaf,
    borderRadius: 10,
    paddingVertical: 14,
    alignItems: 'center',
  },
  buttonText: { color: '#FFFFFF', fontSize: 16, fontWeight: '700' },
  buttonSecondary: {
    borderRadius: 10,
    paddingVertical: 12,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: colors.leaf,
  },
  buttonSecondaryText: { color: colors.leaf, fontSize: 15, fontWeight: '600' },
  disabled: { opacity: 0.45 },
});
