/**
 * A field that opens a list to pick from, like "Cebu ›" and "Talisay City ›" in the design
 * (farm location: province, then city or municipality).
 */
import { Image } from 'expo-image';
import { useState } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { AppText } from './AppText';
import { BigButton } from './BigButton';
import { fieldStyles } from './TextField';
import { colors, minTouchSize, radii, spacing } from './theme';

type Props<T extends string> = {
  /** Read out by screen readers and shown as the list's title. */
  label: string;
  placeholder: string;
  options: { value: T; label: string }[];
  selected: T | null;
  onChange: (value: T) => void;
  disabled?: boolean;
  cancelLabel: string;
};

export function SelectField<T extends string>({
  label,
  placeholder,
  options,
  selected,
  onChange,
  disabled = false,
  cancelLabel,
}: Props<T>) {
  const [open, setOpen] = useState(false);
  const current = options.find((option) => option.value === selected);

  return (
    <>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`${label}: ${current?.label ?? placeholder}`}
        accessibilityState={{ disabled }}
        disabled={disabled}
        onPress={() => setOpen(true)}
        style={[fieldStyles.box, styles.field, disabled && { opacity: 0.5 }]}>
        <AppText numberOfLines={1} style={{ flex: 1, color: current ? colors.text : colors.placeholder }}>
          {current?.label ?? placeholder}
        </AppText>
        <Image source={require('../../assets/icons/chevron-right.svg')} style={styles.chevron} contentFit="contain" />
      </Pressable>

      <Modal visible={open} animationType="slide" presentationStyle="pageSheet" onRequestClose={() => setOpen(false)}>
        <SafeAreaView style={styles.sheet} edges={['top', 'bottom']}>
          <AppText variant="heading" accessibilityRole="header">
            {label}
          </AppText>
          <ScrollView contentContainerStyle={{ gap: spacing.sm }}>
            {options.map((option) => {
              const isSelected = option.value === selected;
              return (
                <Pressable
                  key={option.value}
                  accessibilityRole="radio"
                  accessibilityState={{ selected: isSelected }}
                  onPress={() => {
                    onChange(option.value);
                    setOpen(false);
                  }}
                  style={[styles.option, isSelected && styles.optionSelected]}>
                  <AppText style={isSelected && { fontWeight: '700', color: colors.primaryDark }}>{option.label}</AppText>
                </Pressable>
              );
            })}
          </ScrollView>
          <BigButton variant="secondary" label={cancelLabel} onPress={() => setOpen(false)} />
        </SafeAreaView>
      </Modal>
    </>
  );
}

const styles = StyleSheet.create({
  field: { flex: 1 },
  chevron: { width: 14, height: 14 }, // the icon's own size in the design
  sheet: { flex: 1, backgroundColor: colors.background, padding: spacing.md, gap: spacing.md },
  option: {
    minHeight: minTouchSize,
    justifyContent: 'center',
    paddingHorizontal: spacing.md,
    borderRadius: radii.input,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  optionSelected: { borderColor: colors.primary, borderWidth: 2, backgroundColor: colors.primarySoft },
});

