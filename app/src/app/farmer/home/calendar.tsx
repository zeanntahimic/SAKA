/**
 * Crop Calendar (UC17, Lucid page 92; no wireframe, built from CLAUDE.md "Crop Calendar").
 * Opened from Home ("Calendar"). Logged-in farmers only (admins' farmer features come later).
 *
 *  - Month view, today highlighted. My Crops crops each in their own color: planting date,
 *    early-harvest window, harvest date. Saved Crops: planting season starts.
 *  - Season bands (rainy, dry, cool/Amihan) for the user's province; "Expected" if not started yet.
 *  - Legend. More than 3 events on a day: the first 3 and "+N more"; tap the day to see them all.
 *  - Filters by crop, event type and season; they stay until "Clear all".
 *  - Upcoming list: the next 30 days, grouped This Week / Next Week / Later.
 *  - Tapping an event opens My Crops (My Crops events) or the crop's details (Saved Crops events).
 *  - Offline: the dates kept on the phone and the last saved seasons, with the last-updated date.
 * The calendar sends no notifications of its own.
 */
import { router } from 'expo-router';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert, Pressable, StyleSheet, View } from 'react-native';

import { AppText } from '@/components/AppText';
import { BackHeader } from '@/components/BackHeader';
import { CalendarMarker } from '@/components/CalendarMarker';
import { Card } from '@/components/Card';
import { CropCalendarMonth } from '@/components/CropCalendarMonth';
import { FilterDropdown, FilterRow } from '@/components/FilterDropdown';
import { OfflineBanner } from '@/components/OfflineBanner';
import { Screen } from '@/components/Screen';
import { cardShadow, colors, minTouchSize, radii, spacing } from '@/components/theme';
import { savedCrop } from '@/lib/cropLibrary';
import {
  applyFilters,
  EVENT_TYPES,
  hasFilters,
  monthRange,
  myCropEvents,
  NO_FILTERS,
  readyThisWeek,
  SAVED_CROP_COLOR,
  savedCropEvents,
  SEASON_TYPES,
  seasonsInRange,
  upcoming,
  UPCOMING_DAYS,
  eventsOnDay,
  type CalendarEvent,
  type EventType,
  type Filters,
  type SeasonType,
} from '@/lib/cropCalendar';
import { cropName } from '@/lib/cropText';
import { addDays, fromIsoDate, todayIso, toIsoDate, type IsoDate } from '@/lib/dates';
import { formatDay } from '@/lib/formatDay';
import { useSeasonPeriods } from '@/lib/seasonPeriods';
import { useMyCrops } from '@/state/myCrops';
import { useSavedCrops } from '@/state/savedCrops';
import { useSession } from '@/state/session';
import { useSettings } from '@/state/settings';

/** Translation keys of the event types (team keys). */
const eventLabel: Record<EventType, string> = {
  'planting date': 'calendar.plantingDate',
  'early-harvest window': 'calendar.earlyHarvest',
  'estimated harvest date': 'calendar.harvestDate',
  'planting season start': 'calendar.seasonStart',
};

export default function CropCalendarScreen() {
  const { t } = useTranslation();
  const { language } = useSettings();
  const { userId } = useSession();
  const myCrops = useMyCrops();
  const saved = useSavedCrops();
  const seasons = useSeasonPeriods(userId);
  const today = todayIso();
  const [shown, setShown] = useState(() => ({ year: fromIsoDate(today).getFullYear(), month: fromIsoDate(today).getMonth() }));
  const [selected, setSelected] = useState<IsoDate | null>(today);
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);

  const { from, to } = monthRange(shown.year, shown.month);
  const myEvents = useMemo(() => myCropEvents(myCrops.items), [myCrops.items]);
  // Saved Crops season starts for the month shown and for the next 30 days (Upcoming list).
  const monthEvents = useMemo(
    () => applyFilters([...myEvents, ...savedCropEvents(saved.items, from, to)], filters, seasons.periods),
    [myEvents, saved.items, from, to, filters, seasons.periods],
  );
  const upcomingEvents = useMemo(
    () => applyFilters([...myEvents, ...savedCropEvents(saved.items, today, addDays(today, UPCOMING_DAYS))], filters, seasons.periods),
    [myEvents, saved.items, today, filters, seasons.periods],
  );
  const monthSeasons = seasonsInRange(seasons.periods, from, to).filter(
    (period) => filters.season === null || period.season_type === filters.season,
  );

  const hasCrops = myCrops.items.length > 0 || saved.items.some((item) => item.crop && !item.crop.is_hidden);
  const monthHasEvents = monthEvents.some((event) => event.start <= to && event.end >= from);
  const groups = upcoming(upcomingEvents, today);
  const ready = readyThisWeek(upcomingEvents, today);

  // Filter choices: every crop in My Crops or Saved Crops, once.
  const cropOptions = useMemo(() => {
    const seen = new Map<number, string>();
    for (const entry of myCrops.items) if (entry.crop) seen.set(entry.crop.crop_id, cropName(entry.crop, language));
    for (const item of saved.items) if (item.crop && !item.crop.is_hidden) seen.set(item.crop.crop_id, cropName(item.crop, language));
    return [...seen].map(([id, label]) => ({ value: String(id), label })).sort((a, b) => a.label.localeCompare(b.label));
  }, [myCrops.items, saved.items, language]);

  // Legend: one color per My Crops entry (the same crop planted twice has two colors).
  const legendCrops = myEvents
    .filter((event) => event.eventType === 'planting date')
    .map((event) => ({ id: event.id, label: cropName(event.crop, language), color: event.color }));

  const offline = myCrops.offline || seasons.offline;
  const lastUpdated = [myCrops.lastUpdated, seasons.lastUpdated].filter(Boolean).sort((a, b) => a!.getTime() - b!.getTime())[0];

  function move(step: number) {
    const date = new Date(shown.year, shown.month + step, 1);
    setShown({ year: date.getFullYear(), month: date.getMonth() });
    setSelected(null);
  }

  /** openEvent(): My Crops events open My Crops; Saved Crops events open the crop's details. */
  function openEvent(event: CalendarEvent) {
    if (event.entryId !== null) {
      router.navigate('/farmer/my-crops');
      return;
    }
    if (offline && !savedCrop(event.crop.crop_id)) {
      Alert.alert(t('calendar.notOnPhone'));
      return;
    }
    router.push({ pathname: '/farmer/crops/[id]', params: { id: String(event.crop.crop_id) } });
  }

  const dayEvents = selected && selected >= from && selected <= to ? eventsOnDay(monthEvents, selected) : null;

  return (
    <Screen>
      <BackHeader title={t('calendar.title')} />

      {offline && lastUpdated ? (
        <OfflineBanner text={t('calendar.offline', { date: formatDay(toIsoDate(lastUpdated), t) })} />
      ) : null}

      <FilterRow>
        <FilterDropdown
          title={t('calendar.filterCrop')}
          options={cropOptions}
          selected={filters.cropId === null ? null : String(filters.cropId)}
          onChange={(value) => setFilters({ ...filters, cropId: value === null ? null : Number(value) })}
        />
        <FilterDropdown
          title={t('calendar.filterEvent')}
          options={EVENT_TYPES.map((value) => ({ value, label: t(eventLabel[value]) }))}
          selected={filters.eventType}
          onChange={(value) => setFilters({ ...filters, eventType: value })}
        />
        <FilterDropdown
          title={t('calendar.filterSeason')}
          options={SEASON_TYPES.map((value) => ({ value, label: t(`season.${value}`) }))}
          selected={filters.season}
          onChange={(value: SeasonType | null) => setFilters({ ...filters, season: value })}
        />
      </FilterRow>
      {hasFilters(filters) ? (
        <Pressable accessibilityRole="button" onPress={() => setFilters(NO_FILTERS)} style={styles.clearAll}>
          <AppText style={{ color: colors.primary, fontWeight: '700' }}>{t('common.clearAll')}</AppText>
        </Pressable>
      ) : null}

      <Card>
        <CropCalendarMonth
          year={shown.year}
          month={shown.month}
          today={today}
          selected={selected}
          events={monthEvents}
          seasons={monthSeasons}
          onMove={move}
          onSelect={setSelected}
        />

        {!hasCrops ? (
          <AppText muted style={{ textAlign: 'center' }}>
            {t('calendar.noCrops')}
          </AppText>
        ) : hasFilters(filters) && !monthHasEvents ? (
          <AppText muted style={{ textAlign: 'center' }}>
            {t('calendar.noEventsFilter')}
          </AppText>
        ) : null}

        <Legend crops={legendCrops} hasSaved={saved.items.length > 0} />
      </Card>

      {dayEvents ? (
        <View style={{ gap: spacing.sm }}>
          <AppText variant="heading" accessibilityRole="header">
            {selected === today ? t('common.today') : formatDay(selected!, t)}
          </AppText>
          {dayEvents.length === 0 ? (
            <AppText muted>{t('calendar.noEventsDay')}</AppText>
          ) : (
            dayEvents.map((event) => (
              <EventRow key={event.id} event={event} detail={dateText(event, t)} onPress={() => openEvent(event)} />
            ))
          )}
        </View>
      ) : null}

      <View style={{ gap: spacing.sm }}>
        <AppText variant="heading" accessibilityRole="header">
          {t('calendar.upcoming')}
        </AppText>
        {ready > 0 ? (
          <View style={styles.summary}>
            <AppText style={{ fontWeight: '700' }}>{t('calendar.readyThisWeek', { count: ready })}</AppText>
          </View>
        ) : null}
        {groups.length === 0 ? (
          <AppText muted>{t('calendar.nothingUpcoming')}</AppText>
        ) : (
          groups.map((group) => (
            <View key={group.group} style={{ gap: spacing.sm }}>
              <AppText variant="small" muted style={{ fontWeight: '700', textTransform: 'uppercase' }}>
                {t(`calendar.${group.group}`)}
              </AppText>
              {group.items.map((item) => (
                <EventRow
                  key={`${item.event.id}${item.date}`}
                  event={item.event}
                  detail={`${formatDay(item.date, t)} · ${
                    item.daysLeft === 0 ? t('common.today') : t('calendar.inDays', { count: item.daysLeft })
                  }`}
                  onPress={() => openEvent(item.event)}
                />
              ))}
            </View>
          ))
        )}
      </View>
    </Screen>
  );
}

/** "Oct 24", or "Oct 21 – Oct 23" for the early-harvest window. */
function dateText(event: CalendarEvent, t: Parameters<typeof formatDay>[1]): string {
  return event.start === event.end ? formatDay(event.start, t) : `${formatDay(event.start, t)} – ${formatDay(event.end, t)}`;
}

function EventRow({ event, detail, onPress }: { event: CalendarEvent; detail: string; onPress: () => void }) {
  const { t } = useTranslation();
  const { language } = useSettings();
  return (
    <Pressable accessibilityRole="button" onPress={onPress} style={styles.eventRow}>
      <View style={styles.markerBox}>
        <CalendarMarker eventType={event.eventType} color={event.color} size={14} />
      </View>
      <View style={{ flex: 1, gap: 2 }}>
        <AppText style={{ fontWeight: '700' }}>{cropName(event.crop, language)}</AppText>
        <AppText variant="small">{t(eventLabel[event.eventType])}</AppText>
        <AppText variant="small" muted>
          {detail}
        </AppText>
      </View>
    </Pressable>
  );
}

function Legend({ crops, hasSaved }: { crops: { id: string; label: string; color: string }[]; hasSaved: boolean }) {
  const { t } = useTranslation();
  return (
    <View style={{ gap: spacing.sm }}>
      <AppText style={{ fontWeight: '700' }}>{t('calendar.legend')}</AppText>
      <View style={styles.legendWrap}>
        {EVENT_TYPES.map((eventType) => (
          <View key={eventType} style={styles.legendItem}>
            <CalendarMarker eventType={eventType} color={colors.text} size={12} />
            <AppText variant="small">{t(eventLabel[eventType])}</AppText>
          </View>
        ))}
      </View>
      {crops.length > 0 || hasSaved ? (
        <View style={styles.legendWrap}>
          {crops.map((crop) => (
            <View key={crop.id} style={styles.legendItem}>
              <View style={[styles.swatch, { backgroundColor: crop.color }]} />
              <AppText variant="small">{crop.label}</AppText>
            </View>
          ))}
          {hasSaved ? (
            <View style={styles.legendItem}>
              <View style={[styles.swatch, { backgroundColor: SAVED_CROP_COLOR }]} />
              <AppText variant="small">{t('nav.savedCrops')}</AppText>
            </View>
          ) : null}
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  clearAll: { alignSelf: 'flex-end', minHeight: minTouchSize, justifyContent: 'center', paddingHorizontal: spacing.sm },
  summary: { padding: spacing.md, borderRadius: radii.card, backgroundColor: colors.primarySoft },
  eventRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    padding: spacing.md,
    minHeight: minTouchSize,
    borderRadius: radii.card,
    backgroundColor: colors.surface,
    boxShadow: cardShadow,
  },
  markerBox: { width: 24, alignItems: 'center' },
  legendWrap: { flexDirection: 'row', flexWrap: 'wrap', columnGap: spacing.md, rowGap: spacing.xs },
  legendItem: { flexDirection: 'row', alignItems: 'center', gap: spacing.xs },
  swatch: { width: 12, height: 12, borderRadius: 6 },
});
