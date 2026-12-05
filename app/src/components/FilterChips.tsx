/**
 * A filter group like "Season: Rainy | Dry". At most one chip is on; tapping it again turns it off,
 * so "no filter" is always possible (CLAUDE.md: filters can be combined, with or without a name).
 */
import { Pressable, View } from 'react-native';

import { AppText } from './AppText';
import { chipStyles } from './ChoiceChips';
import { spacing } from './theme';

type Props<T extends string> = {
  title: string;
  options: { value: T; label: string }[];
  selected: T | null;
  onChange: (value: T | null) => void;
};

export function FilterChips<T extends string>({ title, options, selected, onChange }: Props<T>) {
  return (
    <View style={{ gap: spacing.xs }}>
      <AppText variant="small" muted style={{ fontWeight: '700', textTransform: 'uppercase' }}>
        {title}
      </AppText>
      <View style={chipStyles.row}>
        {options.map((option) => {
          const isOn = option.value === selected;
          return (
            <Pressable
              key={option.value}
              accessibilityRole="togglebutton"
              accessibilityLabel={`${title}: ${option.label}`}
              accessibilityState={{ checked: isOn }}
              onPress={() => onChange(isOn ? null : option.value)}
              style={[chipStyles.chip, isOn && chipStyles.chipSelected]}>
              <AppText variant="small" style={isOn && chipStyles.labelSelected}>
                {option.label}
              </AppText>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}
