/**
 * The building blocks of the Settings screen (UC13, wireframe wf_09): a small grey section label,
 * a row that opens another page (with a ›), and a row with an on/off switch. Each row is at least
 * 52 px tall (CLAUDE.md: large buttons and toggles).
 */
import { Image } from 'expo-image';
import type { ReactNode } from 'react';
import { Pressable, StyleSheet, Switch, View } from 'react-native';

import { AppText } from './AppText';
import { colors, minTouchSize, radii, spacing } from './theme';

export function SectionLabel({ text }: { text: string }) {
  return (
    <AppText variant="small" muted style={styles.sectionLabel} accessibilityRole="header">
      {text}
    </AppText>
  );
}

/** A white box that holds several rows, with thin lines between them. */
export function RowGroup({ children }: { children: ReactNode }) {
  return <View style={styles.group}>{children}</View>;
}

export function NavRow({
  label,
  detail,
  onPress,
  disabled = false,
  danger = false,
}: {
  label: string;
  detail?: string;
  onPress: () => void;
  disabled?: boolean;
  danger?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={[styles.row, disabled && { opacity: 0.5 }]}>
      <View style={{ flex: 1, gap: 2 }}>
        <AppText style={[{ fontWeight: '600' }, danger && { color: colors.error }]}>{label}</AppText>
        {detail ? (
          <AppText variant="small" muted>
            {detail}
          </AppText>
        ) : null}
      </View>
      {disabled ? null : (
        <Image source={require('../../assets/icons/chevron-right.svg')} style={styles.chevron} tintColor={colors.textMuted} />
      )}
    </Pressable>
  );
}

export function ToggleRow({
  label,
  detail,
  value,
  onChange,
  disabled = false,
}: {
  label: string;
  detail?: string;
  value: boolean;
  onChange: (value: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <View style={styles.row}>
      <View style={{ flex: 1, gap: 2 }}>
        <AppText style={{ fontWeight: '600' }}>{label}</AppText>
        {detail ? (
          <AppText variant="small" muted>
            {detail}
          </AppText>
        ) : null}
      </View>
      <Switch
        accessibilityLabel={label}
        value={value}
        onValueChange={onChange}
        disabled={disabled}
        trackColor={{ true: colors.primary, false: colors.border }}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  sectionLabel: { fontWeight: '700', textTransform: 'uppercase', marginTop: spacing.sm },
  group: { borderRadius: radii.card, backgroundColor: colors.surface, overflow: 'hidden' },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    minHeight: minTouchSize,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm + 4,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: colors.border,
  },
  chevron: { width: 14, height: 14 },
});
