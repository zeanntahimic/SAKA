/** A row of rounded choices where one is picked, like "English | Cebuano" or the season filters. */
import { Pressable, StyleSheet, View } from 'react-native';

import { AppText } from './AppText';
import { colors, spacing } from './theme';

type Option<T extends string> = { value: T; label: string };

type Props<T extends string> = {
  options: Option<T>[];
  selected: T;
  onChange: (value: T) => void;
  accessibilityLabel: string;
};

export function ChoiceChips<T extends string>({ options, selected, onChange, accessibilityLabel }: Props<T>) {
  return (
    <View accessibilityRole="radiogroup" accessibilityLabel={accessibilityLabel} style={styles.row}>
      {options.map((option) => {
        const isSelected = option.value === selected;
        return (
          <Pressable
            key={option.value}
            accessibilityRole="radio"
            accessibilityState={{ selected: isSelected }}
            onPress={() => onChange(option.value)}
            style={[styles.chip, isSelected && styles.chipSelected]}>
            <AppText variant="small" style={isSelected && styles.labelSelected}>
              {option.label}
            </AppText>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  chip: {
    minHeight: 44,
    paddingHorizontal: spacing.md,
    borderRadius: 999,
    borderWidth: 1,
    borderColor: colors.borderLight,
    justifyContent: 'center',
  },
  chipSelected: { borderColor: colors.border, borderWidth: 2 },
  labelSelected: { fontWeight: '700' },
});
