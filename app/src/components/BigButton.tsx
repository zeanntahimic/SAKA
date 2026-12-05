/**
 * The large buttons from the wireframes ("Send code", "Create account", "+ Add to My Crops").
 *   primary   = the main action on a screen (filled)
 *   secondary = other actions (outlined)
 *   link      = small text action ("Continue as Guest")
 */
import { Pressable, StyleSheet } from 'react-native';

import { AppText } from './AppText';
import { colors, minTouchSize, radius, spacing } from './theme';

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
        variant === 'primary' && styles.primary,
        variant === 'secondary' && styles.secondary,
        variant === 'link' && styles.link,
        (pressed || disabled) && { opacity: disabled ? 0.4 : 0.7 },
      ]}>
      <AppText
        style={[
          styles.label,
          variant === 'primary' && { color: colors.onPrimary },
          variant === 'link' && styles.linkLabel,
        ]}>
        {label}
      </AppText>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    minHeight: minTouchSize,
    borderRadius: radius,
    paddingHorizontal: spacing.md,
    alignItems: 'center',
    justifyContent: 'center',
  },
  primary: { backgroundColor: colors.primary },
  secondary: { borderWidth: 1.5, borderColor: colors.border, backgroundColor: colors.background },
  link: { backgroundColor: 'transparent' },
  label: { fontWeight: '700', textAlign: 'center' },
  linkLabel: { textDecorationLine: 'underline' },
});
