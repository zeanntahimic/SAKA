/**
 * One crop filter as a dropdown, like "Season ▾" (UC2). Only one value per filter can be chosen,
 * so the choices stay hidden until the button is tapped; they open in a small sheet from the bottom.
 * The first choice, "Any", turns the filter off (CLAUDE.md: filters can be combined, with or without a name).
 * When a value is chosen, the button shows it and turns green.
 */
import { Image } from 'expo-image';
import { useState } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useTranslation } from 'react-i18next';

import { AppText } from './AppText';
import { BigButton } from './BigButton';
import { colors, minTouchSize, radii, spacing } from './theme';

type Props<T extends string> = {
  title: string;
  options: { value: T; label: string }[];
  selected: T | null;
  onChange: (value: T | null) => void;
};

export function FilterDropdown<T extends string>({ title, options, selected, onChange }: Props<T>) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const current = options.find((option) => option.value === selected);
  const isOn = current !== undefined;
  const choices: { value: T | null; label: string }[] = [{ value: null, label: t('crops.filterAny') }, ...options];

  function choose(value: T | null) {
    onChange(value);
    setOpen(false);
  }

  return (
    <>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`${title}: ${current?.label ?? t('crops.filterAny')}`}
        accessibilityHint={t('crops.filterHint')}
        onPress={() => setOpen(true)}
        style={[styles.button, isOn && styles.buttonOn]}>
        <AppText
          variant="small"
          numberOfLines={1}
          adjustsFontSizeToFit
          minimumFontScale={0.6}
          style={[{ flexShrink: 1, fontWeight: '700' }, isOn && { color: colors.onPrimary }]}>
          {current?.label ?? title}
        </AppText>
        <Image
          source={require('../../assets/icons/chevron-right.svg')}
          style={styles.chevron}
          tintColor={isOn ? colors.onPrimary : colors.text}
          contentFit="contain"
        />
      </Pressable>

      <Modal visible={open} transparent animationType="fade" onRequestClose={() => setOpen(false)}>
        <View style={styles.backdrop}>
          {/* Tapping outside the sheet closes it, like Cancel. */}
          <Pressable
            style={StyleSheet.absoluteFill}
            accessibilityRole="button"
            accessibilityLabel={t('common.cancel')}
            onPress={() => setOpen(false)}
          />
          <SafeAreaView edges={['bottom']} style={styles.sheet}>
            <AppText variant="heading" accessibilityRole="header">
              {title}
            </AppText>
            <ScrollView contentContainerStyle={{ gap: spacing.sm }}>
              {choices.map((choice) => {
                const isSelected = choice.value === (current ? selected : null);
                return (
                  <Pressable
                    key={choice.value ?? 'any'}
                    accessibilityRole="radio"
                    accessibilityState={{ selected: isSelected }}
                    onPress={() => choose(choice.value)}
                    style={[styles.option, isSelected && styles.optionSelected]}>
                    <AppText style={[{ flex: 1 }, isSelected && { fontWeight: '700', color: colors.primaryDark }]}>
                      {choice.label}
                    </AppText>
                    {isSelected ? (
                      <Image
                        source={require('../../assets/icons/check.svg')}
                        style={styles.check}
                        tintColor={colors.primaryDark}
                        contentFit="contain"
                      />
                    ) : null}
                  </Pressable>
                );
              })}
            </ScrollView>
            <BigButton variant="secondary" label={t('common.cancel')} onPress={() => setOpen(false)} />
          </SafeAreaView>
        </View>
      </Modal>
    </>
  );
}

/**
 * Puts the filter buttons side by side in one row, each the same width.
 * A label too long for its button (Large text, long Cebuano words) gets a smaller font so it shows in full.
 */
export function FilterRow({ children }: { children: React.ReactNode }) {
  return <View style={styles.row}>{children}</View>;
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', gap: spacing.xs },
  button: {
    flex: 1,
    minWidth: 0,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.xs,
    minHeight: minTouchSize,
    paddingHorizontal: spacing.sm,
    borderRadius: radii.chip,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  buttonOn: { borderColor: colors.primary, backgroundColor: colors.primary },
  chevron: { width: 12, height: 12, transform: [{ rotate: '90deg' }] }, // chevron-right turned to point down
  backdrop: { flex: 1, justifyContent: 'flex-end', backgroundColor: 'rgba(0,0,0,0.35)' },
  sheet: {
    maxHeight: '80%',
    gap: spacing.md,
    padding: spacing.md,
    borderTopLeftRadius: radii.card,
    borderTopRightRadius: radii.card,
    backgroundColor: colors.background,
  },
  option: {
    flexDirection: 'row',
    alignItems: 'center',
    minHeight: minTouchSize,
    paddingHorizontal: spacing.md,
    borderRadius: radii.input,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  optionSelected: { borderColor: colors.primary, borderWidth: 2, backgroundColor: colors.primarySoft },
  check: { width: 18, height: 18 },
});
