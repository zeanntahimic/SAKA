/**
 * A round white icon button, like the bell at the top right of Home (Figma draft "02 Home").
 * Icons come from expo-symbols (already part of the app): SF Symbols on iPhone, Material Symbols on Android.
 * `badge` shows a small red count (e.g. new alerts); 0 hides it, more than 9 shows "9+".
 */
import { SymbolView, type SymbolViewProps } from 'expo-symbols';
import { Pressable, StyleSheet, View } from 'react-native';

import { AppText } from './AppText';
import { cardShadow, colors } from './theme';

type Props = {
  icon: SymbolViewProps['name'];
  label: string; // read out by screen readers
  hint?: string;
  badge?: number;
  onPress: () => void;
};

const SIZE = 48; // a little bigger than the draft's 42, for farmers (at least 44)

export function IconButton({ icon, label, hint, badge = 0, onPress }: Props) {
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={label} accessibilityHint={hint} onPress={onPress} style={styles.button}>
      <SymbolView name={icon} size={24} tintColor={colors.text} />
      {badge > 0 ? (
        <View style={styles.badge} importantForAccessibility="no-hide-descendants">
          <AppText style={styles.badgeText}>{badge > 9 ? '9+' : String(badge)}</AppText>
        </View>
      ) : null}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  button: {
    width: SIZE,
    height: SIZE,
    borderRadius: 14,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.surface,
    boxShadow: cardShadow,
  },
  badge: {
    position: 'absolute',
    top: 4,
    right: 4,
    minWidth: 18,
    height: 18,
    paddingHorizontal: 4,
    borderRadius: 9,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.error,
  },
  badgeText: { color: colors.onPrimary, fontSize: 11, lineHeight: 13, fontWeight: '700' },
});
