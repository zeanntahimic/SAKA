/**
 * The large buttons from the design ("Send code", "Create Account", "Continue as Guest").
 *   primary   = the main action on a screen (filled green)
 *   secondary = other actions (green outline)
 *   link      = text-only action ("Continue as Guest")
 */
import { Pressable, StyleSheet } from 'react-native';

import { AppText } from './AppText';
import { colors, minTouchSize, radii, spacing } from './theme';

type Props = {
  label: string;
  onPress: () => void;
  variant?: 'primary' | 'secondary' | 'link';
  disabled?: boolean;
};

export function BigButton({ label, onPress, variant = 'primary', disabled = false }: Props) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.base,
        styles[variant],
        (pressed || disabled) && { opacity: disabled ? 0.4 : 0.7 },
      ]}>
      <AppText style={[styles.label, { color: variant === 'primary' ? colors.onPrimary : colors.primary }]}>
        {label}
      </AppText>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    minHeight: minTouchSize,
    borderRadius: radii.button,
    paddingHorizontal: spacing.md,
    alignItems: 'center',
    justifyContent: 'center',
  },
  primary: { backgroundColor: colors.primary },
  secondary: { borderWidth: 1.5, borderColor: colors.primary, backgroundColor: colors.surface },
  link: { backgroundColor: 'transparent' },
  label: { fontWeight: '700', textAlign: 'center' },
});
