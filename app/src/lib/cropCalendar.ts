/**
 * Crop Calendar Function, the rules (UC17, Lucid page 92: ShowCalendar and ViewUpcoming).
 *
 * The events are worked out from the My Crops and Saved Crops lists kept on the phone, so the
 * calendar also works offline (CLAUDE.md "Crop Calendar"):
 *   My Crops entry -> planting date, early-harvest window (early_harvest_start to the day before harvest),
 *                     estimated harvest date. Each entry has its own color.
 *   Saved crop     -> planting season start (the 1st of its planting_season_start month, every year).
 * Season bands (rainy, dry, cool) come from season_periods (Season Check Service).
 * Nothing here sends notifications: the calendar has none of its own.
 */
import type { Crop } from './cropSearch';
import { addDays, daysBetween, fromIsoDate, toIsoDate, type IsoDate } from './dates';
import type { MyCropEntry } from './myCropsCopy';
import type { SavedCrop } from './savedCropsCopy';

/** The event types of table D9 calendar_events. */
export type EventType = 'planting date' | 'early-harvest window' | 'estimated harvest date' | 'planting season start';
export const EVENT_TYPES: EventType[] = ['planting date', 'early-harvest window', 'estimated harvest date', 'planting season start'];

export type SeasonType = 'rainy' | 'dry' | 'cool';
export const SEASON_TYPES: SeasonType[] = ['rainy', 'dry', 'cool'];

export type SeasonPeriod = { season_type: SeasonType; start_date: IsoDate; end_date: IsoDate };

export type CalendarEvent = {
  id: string;
  eventType: EventType;
  crop: Crop;
  entryId: number | null; // My Crops events open the entry; Saved Crops events open the crop
  start: IsoDate;
  end: IsoDate; // the same as start, except for the early-harvest window
  color: string;
};

/** One color per My Crops entry, easy to tell apart on a white calendar. */
export const CROP_COLORS = ['#2F7D3E', '#C0582B', '#2D6FB0', '#8E44AD', '#B8860B', '#00838F', '#C2185B', '#5D4037'];
/** Saved Crops (planting season starts) share one color; the marker shape tells them apart. */
export const SAVED_CROP_COLOR = '#7C8C7F';

export function myCropEvents(entries: MyCropEntry[]): CalendarEvent[] {
  const events: CalendarEvent[] = [];
  entries.forEach((entry, index) => {
    if (!entry.crop) return;
    const color = CROP_COLORS[index % CROP_COLORS.length];
    const base = { crop: entry.crop, entryId: entry.entry_id, color };
    events.push({ ...base, id: `p${entry.entry_id}`, eventType: 'planting date', start: entry.planting_date, end: entry.planting_date });
    if (entry.early_harvest_start && entry.early_harvest_start < entry.estimated_harvest_date) {
      events.push({
        ...base,
        id: `w${entry.entry_id}`,
        eventType: 'early-harvest window',
        start: entry.early_harvest_start,
        end: addDays(entry.estimated_harvest_date, -1),
      });
    }
    events.push({
      ...base,
      id: `h${entry.entry_id}`,
      eventType: 'estimated harvest date',
      start: entry.estimated_harvest_date,
      end: entry.estimated_harvest_date,
    });
  });
  return events;
}

/** Planting season starts of Saved Crops between `from` and `to` (hidden or deleted crops are left out). */
export function savedCropEvents(saved: SavedCrop[], from: IsoDate, to: IsoDate): CalendarEvent[] {
  const events: CalendarEvent[] = [];
  const firstYear = fromIsoDate(from).getFullYear();
  const lastYear = fromIsoDate(to).getFullYear();
  for (const item of saved) {
    const crop = item.crop;
    if (!crop || crop.is_hidden) continue;
    for (let year = firstYear; year <= lastYear; year += 1) {
      const day = toIsoDate(new Date(year, crop.planting_season_start - 1, 1));
      if (day >= from && day <= to) {
        events.push({
          id: `s${crop.crop_id}-${day}`,
          eventType: 'planting season start',
          crop,
          entryId: null,
          start: day,
          end: day,
          color: SAVED_CROP_COLOR,
        });
      }
    }
  }
  return events;
}

/** The first and last day of a month (month is 0-11). */
export function monthRange(year: number, month: number): { from: IsoDate; to: IsoDate } {
  return { from: toIsoDate(new Date(year, month, 1)), to: toIsoDate(new Date(year, month + 1, 0)) };
}

export function isOnDay(event: CalendarEvent, day: IsoDate): boolean {
  return event.start <= day && day <= event.end;
}

/** getEventsOnDate(day). */
export function eventsOnDay(events: CalendarEvent[], day: IsoDate): CalendarEvent[] {
  return events.filter((event) => isOnDay(event, day));
}

/** The season periods that cover a day ("isActive(day)"). */
export function seasonsOnDay(periods: SeasonPeriod[], day: IsoDate): SeasonPeriod[] {
  return periods.filter((period) => period.start_date <= day && day <= period.end_date);
}

/** Season periods that touch the month, in a fixed order (rainy, dry, cool). */
export function seasonsInRange(periods: SeasonPeriod[], from: IsoDate, to: IsoDate): SeasonPeriod[] {
  return periods
    .filter((period) => period.start_date <= to && period.end_date >= from)
    .sort((a, b) => SEASON_TYPES.indexOf(a.season_type) - SEASON_TYPES.indexOf(b.season_type));
}

/** "Expected": the season's start month has not been reached yet. */
export function isExpected(period: SeasonPeriod, today: IsoDate): boolean {
  return period.start_date > today;
}

export type Filters = { cropId: number | null; eventType: EventType | null; season: SeasonType | null };
export const NO_FILTERS: Filters = { cropId: null, eventType: null, season: null };

export function hasFilters(filters: Filters): boolean {
  return filters.cropId !== null || filters.eventType !== null || filters.season !== null;
}

/** applyFilters(filters). The season filter keeps events that fall (at least partly) in that season. */
export function applyFilters(events: CalendarEvent[], filters: Filters, periods: SeasonPeriod[]): CalendarEvent[] {
  return events.filter((event) => {
    if (filters.cropId !== null && event.crop.crop_id !== filters.cropId) return false;
    if (filters.eventType !== null && event.eventType !== filters.eventType) return false;
    if (filters.season !== null) {
      const inSeason = periods.some(
        (period) => period.season_type === filters.season && period.start_date <= event.end && period.end_date >= event.start,
      );
      if (!inSeason) return false;
    }
    return true;
  });
}

// ---------------------------------------------------------------------------
// Upcoming list (ViewUpcoming): the next 30 days, grouped This Week / Next Week / Later.
// ---------------------------------------------------------------------------

export const UPCOMING_DAYS = 30;

export type UpcomingGroup = 'thisWeek' | 'nextWeek' | 'later';
export type UpcomingItem = { event: CalendarEvent; date: IsoDate; daysLeft: number };

/** Weeks start on Sunday, like the month grid. */
function endOfWeek(day: IsoDate): IsoDate {
  return addDays(day, 6 - fromIsoDate(day).getDay());
}

export function upcoming(events: CalendarEvent[], today: IsoDate): { group: UpcomingGroup; items: UpcomingItem[] }[] {
  const last = addDays(today, UPCOMING_DAYS);
  const thisWeekEnds = endOfWeek(today);
  const nextWeekEnds = addDays(thisWeekEnds, 7);
  const items = events
    .filter((event) => event.start >= today && event.start <= last)
    .map((event) => ({ event, date: event.start, daysLeft: daysBetween(today, event.start) }))
    .sort((a, b) => a.date.localeCompare(b.date) || EVENT_TYPES.indexOf(a.event.eventType) - EVENT_TYPES.indexOf(b.event.eventType));

  const groups: { group: UpcomingGroup; items: UpcomingItem[] }[] = [
    { group: 'thisWeek', items: items.filter((item) => item.date <= thisWeekEnds) },
    { group: 'nextWeek', items: items.filter((item) => item.date > thisWeekEnds && item.date <= nextWeekEnds) },
    { group: 'later', items: items.filter((item) => item.date > nextWeekEnds) },
  ];
  return groups.filter((group) => group.items.length > 0);
}

/** For "3 crops ready to harvest this week": harvest dates from today to the end of this week. */
export function readyThisWeek(events: CalendarEvent[], today: IsoDate): number {
  const thisWeekEnds = endOfWeek(today);
  return events.filter((event) => event.eventType === 'estimated harvest date' && event.start >= today && event.start <= thisWeekEnds).length;
}
