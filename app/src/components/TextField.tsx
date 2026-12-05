/** A labelled text box with large text, like "Mobile number" in the wireframes. */
import { StyleSheet, TextInput, View, type TextInputProps } from 'react-native';

import { useSettings } from '@/state/settings';

import { AppText } from './AppText';
import { ErrorText } from './ErrorText';
import { colors, fontSizes, minTouchSize, radius, spacing, textScale } from './theme';

type Props = TextInputProps & {
  label: string;
  /** Fixed text shown before the box, like "+63". */
  prefix?: string;
  error?: string | null;
};

export function TextField({ label, prefix, error, style, ...rest }: Props) {
  const { textSize } = useSettings();
  return (
    <View style={{ gap: spacing.xs }}>
      <AppText variant="small" muted>
        {label}
      </AppText>
      <View style={[styles.box, error ? styles.boxError : null]}>
        {prefix ? <AppText style={styles.prefix}>{prefix}</AppText> : null}
        <TextInput
          accessibilityLabel={label}
          placeholderTextColor={colors.textMuted}
          style={[styles.input, { fontSize: fontSizes.body * textScale[textSize] }, style]}
          {...rest}
        />
      </View>
      {error ? <ErrorText text={error} /> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  box: {
    minHeight: minTouchSize,
    borderWidth: 1.5,
    borderColor: colors.border,
    borderRadius: radius,
    backgroundColor: colors.surface,
    paddingHorizontal: spacing.md,
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
  },
  boxError: { borderColor: colors.error },
  prefix: { fontWeight: '700' },
  input: { flex: 1, color: colors.text, paddingVertical: spacing.sm },
});
