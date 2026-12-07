/** A tick box with a label, like "Send me free SMS alerts". The whole row can be tapped. */
import { Image } from 'expo-image';
import { Pressable, StyleSheet, View } from 'react-native';

import { AppText } from './AppText';
import { colors, minTouchSize, radii, spacing } from './theme';

type Props = {
  label: string;
  hint?: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
};

export function Checkbox({ label, hint, checked, onChange }: Props) {
  return (
    <Pressable
      accessibilityRole="checkbox"
      accessibilityState={{ checked }}
      accessibilityLabel={label}
      accessibilityHint={hint}
      onPress={() => onChange(!checked)}
      style={styles.row}>
      <View style={[styles.box, checked && styles.boxChecked]}>
        {checked ? (
          <Image source={require('../../assets/icons/check.svg')} style={styles.tick} contentFit="contain" />
        ) : null}
      </View>
      <View style={{ flex: 1 }}>
        <AppText style={{ fontWeight: hint ? '700' : '400' }}>{label}</AppText>
        {hint ? (
          <AppText variant="small" muted>
            {hint}
          </AppText>
        ) : null}
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'flex-start', gap: spacing.sm + 2, minHeight: minTouchSize - 8, paddingVertical: spacing.xs },
  box: {
    width: 24,
    height: 24,
    marginTop: 1,
    borderRadius: radii.checkbox,
    borderWidth: 1.5,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    alignItems: 'center',
    justifyContent: 'center',
  },
  boxChecked: { backgroundColor: colors.primary, borderColor: colors.primary },
  tick: { width: 12, height: 12 }, // the icon's own size in the design
});
