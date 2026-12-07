/**
 * The month view of the Crop Calendar (UC17, ShowCalendar): the season bands for the month, then a
 * grid of days. Today is highlighted. Each day shows the marks of its first 3 events and "+N more".
 * Tapping a day selects it (its events are listed under the calendar).
 */
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';

import { eventsOnDay, isExpected, type CalendarEvent, type SeasonPeriod } from '@/lib/cropCalendar';
import { fromIsoDate, toIsoDate, type IsoDate } from '@/lib/dates';

import { AppText } from './AppText';
import { CalendarMarker } from './CalendarMarker';
import { colors, minTouchSize, radii, spacing } from './theme';

export const MAX_MARKS_PER_DAY = 3;

/** Light band colors for the seasons. */
export const SEASON_COLORS = { rainy: '#DCEBF7', dry: '#F6E7C8', cool: '#E6E2F4' } as const;

type Props = {
  year: number;
  month: number; // 0-11
  today: IsoDate;
  selected: IsoDate | null;
  events: CalendarEvent[];
  seasons: SeasonPeriod[]; // the periods that touch this month
  onMove: (step: number) => void;
  onSelect: (day: IsoDate) => void;
};

export function CropCalendarMonth({ year, month, today, selected, events, seasons, onMove, onSelect }: Props) {
  const { t } = useTranslation();
  const monthName = `${t(`months.${month}`)} ${year}`;
  const weekdays = t('weekdaysShort', { returnObjects: true }) as string[];

  // Blank cells before the 1st, then each day of the month (weeks start on Sunday).
  const firstWeekday = new Date(year, month, 1).getDay();
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const cells: (IsoDate | null)[] = [
    ...Array.from({ length: firstWeekday }, () => null),
    ...Array.from({ length: daysInMonth }, (_, i) => toIsoDate(new Date(year, month, i + 1))),
  ];
  while (cells.length % 7 !== 0) cells.push(null);

  return (
    <View style={{ gap: spacing.sm }}>
      <View style={styles.header}>
        <Pressable accessibilityRole="button" accessibilityLabel={t('calendar.previousMonth')} onPress={() => onMove(-1)} style={styles.arrow}>
          <AppText variant="heading">‹</AppText>
        </Pressable>
        <AppText variant="heading" accessibilityRole="header">
          {monthName}
        </AppText>
        <Pressable accessibilityRole="button" accessibilityLabel={t('calendar.nextMonth')} onPress={() => onMove(1)} style={styles.arrow}>
          <AppText variant="heading">›</AppText>
        </Pressable>
      </View>

      {seasons.length > 0 ? (
        <View style={{ gap: spacing.xs }}>
          {seasons.map((period) => (
            <View key={`${period.season_type}${period.start_date}`} style={[styles.band, { backgroundColor: SEASON_COLORS[period.season_type] }]}>
              <AppText variant="small" style={{ fontWeight: '700', flexShrink: 1 }}>
                {t(`season.${period.season_type}`)}
              </AppText>
              <AppText variant="small" muted style={{ flexShrink: 1, textAlign: 'right' }}>
                {isExpected(period, today)
                  ? t('season.expected')
                  : `${t(`monthsShort.${fromIsoDate(period.start_date).getMonth()}`)} – ${t(`monthsShort.${fromIsoDate(period.end_date).getMonth()}`)}`}
              </AppText>
            </View>
          ))}
        </View>
      ) : null}

      <View style={styles.row}>
        {weekdays.map((day, index) => (
          <View key={index} style={styles.weekday}>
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
            const dayEvents = eventsOnDay(events, day);
            const shown = dayEvents.slice(0, MAX_MARKS_PER_DAY);
            const more = dayEvents.length - shown.length;
            const isToday = day === today;
            const isSelected = day === selected;
            const dayNumber = fromIsoDate(day).getDate();
            return (
              <Pressable
                key={day}
                accessibilityRole="button"
                accessibilityLabel={`${dayNumber} ${monthName}${isToday ? `, ${t('common.today')}` : ''}, ${t('calendar.eventCount', { count: dayEvents.length })}`}
                accessibilityState={{ selected: isSelected }}
                onPress={() => onSelect(day)}
                style={[styles.cell, isSelected && styles.cellSelected]}>
                <View style={[styles.dayNumber, isToday && styles.today]}>
                  <AppText variant="small" style={[{ fontWeight: '700' }, isToday && { color: colors.onPrimary }]}>
                    {dayNumber}
                  </AppText>
                </View>
                <View style={styles.marks}>
                  {shown.map((event) => (
                    <CalendarMarker key={event.id} eventType={event.eventType} color={event.color} size={8} />
                  ))}
                </View>
                {more > 0 ? (
                  <AppText variant="small" numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.5} style={styles.more}>
                    {t('common.moreCount', { count: more })}
                  </AppText>
                ) : null}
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
  band: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    gap: spacing.sm,
    paddingHorizontal: spacing.sm,
    paddingVertical: spacing.xs,
    borderRadius: radii.checkbox,
  },
  row: { flexDirection: 'row' },
  weekday: { flex: 1, alignItems: 'center' },
  cell: {
    flex: 1,
    minHeight: 60,
    alignItems: 'center',
    paddingVertical: 2,
    gap: 2,
    borderRadius: radii.checkbox,
    borderWidth: 2,
    borderColor: 'transparent',
  },
  cellSelected: { borderColor: colors.primary },
  dayNumber: { width: 28, height: 28, borderRadius: 14, alignItems: 'center', justifyContent: 'center' },
  today: { backgroundColor: colors.primary },
  marks: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', alignItems: 'center', gap: 2, minHeight: 10 },
  more: { fontSize: 10, lineHeight: 12, color: colors.textMuted },
});
