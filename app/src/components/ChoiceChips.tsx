/**
 * A row of rounded choices where one is picked, like "English | Cebuano".
 * tone="onDark" is for chips on the green header (white when picked, outlined otherwise).
 */
import { Pressable, StyleSheet, View } from 'react-native';

import { AppText } from './AppText';
import { colors, radii, spacing } from './theme';

type Option<T extends string> = { value: T; label: string };

type Props<T extends string> = {
  options: Option<T>[];
  selected: T;
  onChange: (value: T) => void;
  accessibilityLabel: string;
  tone?: 'light' | 'onDark';
};

export function ChoiceChips<T extends string>({
  options,
  selected,
  onChange,
  accessibilityLabel,
  tone = 'light',
}: Props<T>) {
  const dark = tone === 'onDark';
  return (
    <View accessibilityRole="radiogroup" accessibilityLabel={accessibilityLabel} style={chipStyles.row}>
      {options.map((option) => {
        const isSelected = option.value === selected;
        return (
          <Pressable
            key={option.value}
            accessibilityRole="radio"
            accessibilityState={{ selected: isSelected }}
            onPress={() => onChange(option.value)}
            style={[
              chipStyles.chip,
              dark ? chipStyles.chipOnDark : null,
              isSelected && (dark ? chipStyles.chipSelectedOnDark : chipStyles.chipSelected),
            ]}>
            <AppText
              variant="small"
              style={[
                dark && { color: colors.onPrimary },
                isSelected && (dark ? chipStyles.labelSelectedOnDark : chipStyles.labelSelected),
              ]}>
              {option.label}
            </AppText>
          </Pressable>
        );
      })}
    </View>
  );
}

/** Shared with FilterChips so both look the same. */
export const chipStyles = StyleSheet.create({
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  chip: {
    minHeight: 44,
    paddingHorizontal: spacing.md,
    borderRadius: radii.chip,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    justifyContent: 'center',
  },
  chipSelected: { borderColor: colors.primary, backgroundColor: colors.primary },
  labelSelected: { fontWeight: '700', color: colors.onPrimary },
  chipOnDark: { backgroundColor: 'transparent', borderColor: colors.onPrimaryFaint },
  chipSelectedOnDark: { backgroundColor: colors.surface, borderColor: colors.surface },
  labelSelectedOnDark: { fontWeight: '700', color: colors.primaryDark },
});
