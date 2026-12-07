/**
 * Six boxes for the SMS code, like the design (filled boxes light green, the next one outlined).
 * One hidden text box underneath does the typing, so paste and "fill code from SMS" still work.
 */
import { useRef, type ComponentRef } from 'react';
import { Pressable, StyleSheet, TextInput, View } from 'react-native';

import { AppText } from './AppText';
import { colors, spacing } from './theme';

const LENGTH = 6;

type Props = {
  value: string;
  onChange: (code: string) => void;
  accessibilityLabel: string;
  hasError?: boolean;
};

export function OtpBoxes({ value, onChange, accessibilityLabel, hasError = false }: Props) {
  const input = useRef<ComponentRef<typeof TextInput>>(null);
  const digits = value.split('');

  return (
    <Pressable accessible={false} onPress={() => input.current?.focus()} style={styles.row}>
      {Array.from({ length: LENGTH }, (_, index) => {
        const digit = digits[index];
        const isNext = index === digits.length;
        return (
          <View
            key={index}
            style={[
              styles.box,
              digit ? styles.filled : null,
              isNext ? styles.next : null,
              hasError ? { borderColor: colors.error } : null,
            ]}>
            <AppText variant="heading">{digit ?? ''}</AppText>
          </View>
        );
      })}
      <TextInput
        ref={input}
        accessibilityLabel={accessibilityLabel}
        value={value}
        onChangeText={(text) => onChange(text.replace(/\D/g, '').slice(0, LENGTH))}
        keyboardType="number-pad"
        textContentType="oneTimeCode"
        autoComplete="sms-otp"
        maxLength={LENGTH}
        autoFocus
        caretHidden
        style={styles.hiddenInput}
      />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', gap: spacing.sm },
  box: {
    flex: 1,
    height: 56,
    borderRadius: 11,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    alignItems: 'center',
    justifyContent: 'center',
  },
  filled: { backgroundColor: colors.codeBox, borderColor: colors.codeBoxBorder },
  next: { borderWidth: 2, borderColor: colors.primary },
  // Covers the boxes so a tap anywhere focuses it, but cannot be seen.
  hiddenInput: { ...StyleSheet.absoluteFill, opacity: 0.01, color: 'transparent' },
});
