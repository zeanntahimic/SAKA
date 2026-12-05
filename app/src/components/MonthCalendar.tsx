/**
 * A month calendar for picking a day (planting date screen, wireframe wf_17).
 * Days after `maxDate` cannot be picked (a planting date cannot be in the future).
 * Give it key={value.slice(0, 7)} so it jumps to the right month when the date is changed elsewhere.
 */
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';

import { fromIsoDate, toIsoDate, type IsoDate } from '@/lib/dates';

import { AppText } from './AppText';
import { colors, minTouchSize, spacing } from './theme';

type Props = {
  value: IsoDate;
  onChange: (day: IsoDate) => void;
  maxDate: IsoDate;
};

export function MonthCalendar({ value, onChange, maxDate }: Props) {
  const { t } = useTranslation();
  const start = fromIsoDate(value);
  const [shown, setShown] = useState({ year: start.getFullYear(), month: start.getMonth() });

  const max = fromIsoDate(maxDate);
  const canGoNext = shown.year < max.getFullYear() || (shown.year === max.getFullYear() && shown.month < max.getMonth());

  function move(step: number) {
    const date = new Date(shown.year, shown.month + step, 1);
    setShown({ year: date.getFullYear(), month: date.getMonth() });
  }

  // Blank cells before the 1st, then each day of the month.
  const firstWeekday = new Date(shown.year, shown.month, 1).getDay();
  const daysInMonth = new Date(shown.year, shown.month + 1, 0).getDate();
  const cells: (IsoDate | null)[] = [
    ...Array.from({ length: firstWeekday }, () => null),
    ...Array.from({ length: daysInMonth }, (_, i) => toIsoDate(new Date(shown.year, shown.month, i + 1))),
  ];
  while (cells.length % 7 !== 0) cells.push(null);

  const monthName = `${t(`months.${shown.month}`)} ${shown.year}`;
  const weekdays = t('weekdaysShort', { returnObjects: true }) as string[];

  return (
    <View style={{ gap: spacing.xs }}>
      <View style={styles.header}>
        <Pressable accessibilityRole="button" accessibilityLabel={t('calendar.previousMonth')} onPress={() => move(-1)} style={styles.arrow}>
          <AppText variant="heading">‹</AppText>
        </Pressable>
        <AppText variant="heading" accessibilityRole="header">
          {monthName}
        </AppText>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={t('calendar.nextMonth')}
          accessibilityState={{ disabled: !canGoNext }}
          disabled={!canGoNext}
          onPress={() => move(1)}
          style={[styles.arrow, !canGoNext && { opacity: 0.3 }]}>
          <AppText variant="heading">›</AppText>
        </Pressable>
      </View>

      <View style={styles.row}>
        {weekdays.map((day, index) => (
          <View key={index} style={styles.cell}>
            <AppText variant="small" muted>
              {day}
            </AppText>
          </View>
        ))}
      </View>

      {Array.from({ length: cells.length / 7 }, (_, week) => (
        <View key={week} style={styles.row}>
          {cells.slice(week * 7, week * 7 + 7).map((day, index) => {
            if (!day) return <View key={index} style={styles.cell} />;
            const disabled = day > maxDate;
            const selected = day === value;
            return (
              <Pressable
                key={day}
                accessibilityRole="button"
                accessibilityLabel={`${fromIsoDate(day).getDate()} ${monthName}`}
                accessibilityState={{ selected, disabled }}
                disabled={disabled}
                onPress={() => onChange(day)}
                style={styles.cell}>
                <View style={[styles.day, selected && styles.daySelected]}>
                  <AppText
                    style={[
                      selected && { color: colors.onPrimary, fontWeight: '700' },
                      disabled && { color: colors.border },
                    ]}>
                    {fromIsoDate(day).getDate()}
                  </AppText>
                </View>
              </Pressable>
            );
          })}
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  arrow: { minWidth: minTouchSize, minHeight: minTouchSize, alignItems: 'center', justifyContent: 'center' },
  row: { flexDirection: 'row' },
  cell: { flex: 1, minHeight: 44, alignItems: 'center', justifyContent: 'center' },
  day: { width: 40, height: 40, borderRadius: 20, alignItems: 'center', justifyContent: 'center' },
  daySelected: { backgroundColor: colors.primary },
});
