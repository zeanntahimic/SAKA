/** Two or more side-by-side choices in a light green track, like "Log In | Sign Up" in the design. */
import { Pressable, StyleSheet, View } from 'react-native';

import { AppText } from './AppText';
import { colors, spacing } from './theme';

type Props<T extends string> = {
  options: { value: T; label: string }[];
  selected: T;
  onChange: (value: T) => void;
  accessibilityLabel: string;
};

export function SegmentedControl<T extends string>({ options, selected, onChange, accessibilityLabel }: Props<T>) {
  return (
    <View accessibilityRole="tablist" accessibilityLabel={accessibilityLabel} style={styles.track}>
      {options.map((option) => {
        const isSelected = option.value === selected;
        return (
          <Pressable
            key={option.value}
            accessibilityRole="tab"
            accessibilityState={{ selected: isSelected }}
            onPress={() => onChange(option.value)}
            style={[styles.segment, isSelected && styles.segmentSelected]}>
            <AppText style={[styles.label, { color: isSelected ? colors.primaryDark : colors.textMuted }]}>
              {option.label}
            </AppText>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  track: { flexDirection: 'row', backgroundColor: colors.primarySoft, borderRadius: 14, padding: spacing.xs },
  segment: { flex: 1, minHeight: 44, borderRadius: 11, alignItems: 'center', justifyContent: 'center' },
  segmentSelected: { backgroundColor: colors.surface, boxShadow: '0px 1px 3px rgba(0, 0, 0, 0.08)' },
  label: { fontWeight: '600' },
});
