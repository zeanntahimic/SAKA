/** A labelled text box, like "Mobile number" in the design: light box, optional "+63 |" prefix. */
import { StyleSheet, TextInput, View, type TextInputProps } from 'react-native';

import { useSettings } from '@/state/settings';

import { AppText } from './AppText';
import { ErrorText } from './ErrorText';
import { colors, fontSizes, minTouchSize, radii, spacing, textScale } from './theme';

type Props = TextInputProps & {
  label: string;
  /** Fixed text shown before the box, like "+63". */
  prefix?: string;
  error?: string | null;
};

export function TextField({ label, prefix, error, style, ...rest }: Props) {
  const { textSize } = useSettings();
  return (
    <View style={{ gap: spacing.xs + 2 }}>
      <FieldLabel text={label} />
      <View style={[styles.box, error ? styles.boxError : null]}>
        {prefix ? (
          <>
            <AppText style={styles.prefix}>{prefix}</AppText>
            <View style={styles.divider} />
          </>
        ) : null}
        <TextInput
          accessibilityLabel={label}
          placeholderTextColor={colors.placeholder}
          style={[styles.input, { fontSize: fontSizes.body * textScale[textSize] }, style]}
          {...rest}
        />
      </View>
      {error ? <ErrorText text={error} /> : null}
    </View>
  );
}

/** The small bold label above a field ("Mobile number", "Farm location"). */
export function FieldLabel({ text }: { text: string }) {
  return (
    <AppText variant="small" style={{ fontWeight: '700', color: colors.label }}>
      {text}
    </AppText>
  );
}

export const fieldStyles = StyleSheet.create({
  box: {
    minHeight: minTouchSize,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radii.input,
    backgroundColor: colors.inputBackground,
    paddingHorizontal: spacing.md - 2,
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm + 2,
  },
});

const styles = StyleSheet.create({
  box: fieldStyles.box,
  boxError: { borderColor: colors.error, borderWidth: 1.5 },
  prefix: { fontWeight: '600' },
  divider: { width: 1, height: 22, backgroundColor: colors.border },
  input: { flex: 1, color: colors.text, paddingVertical: spacing.sm },
});
