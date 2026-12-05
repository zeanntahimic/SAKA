/**
 * Where a My Crops entry is in its life (My Crop Entry state diagram, CLAUDE.md section 7),
 * worked out from its saved dates so it also works offline:
 *
 *   growing -> early window (last 15%) -> ready (harvest date reached) -> auto-clear warning (23 days after)
 *
 * The backend saves the dates (backend/business/my_crops.py); this file only reads them.
 */
import { addDays, daysBetween, type IsoDate } from './dates';

export const WARNING_DAYS_AFTER_HARVEST = 23;

export type MyCropStage = 'growing' | 'early window' | 'ready' | 'auto-clear warning';

export type MyCropDates = {
  planting_date: IsoDate;
  estimated_harvest_date: IsoDate;
  early_harvest_start: IsoDate | null;
  auto_clear_date: IsoDate | null;
};

export function stageOf(entry: MyCropDates, today: IsoDate): MyCropStage {
  if (today >= addDays(entry.estimated_harvest_date, WARNING_DAYS_AFTER_HARVEST)) return 'auto-clear warning';
  if (today >= entry.estimated_harvest_date) return 'ready';
  if (entry.early_harvest_start && today >= entry.early_harvest_start) return 'early window';
  return 'growing';
}

/** How much of the growing time has passed, 0-100 (shown as "55% grown"). */
export function percentGrown(entry: MyCropDates, today: IsoDate): number {
  const total = daysBetween(entry.planting_date, entry.estimated_harvest_date);
  if (total <= 0) return 100;
  const passed = daysBetween(entry.planting_date, today);
  return Math.max(0, Math.min(100, Math.round((passed / total) * 100)));
}

/** Days until the entry is removed by auto-clear (0 = today). */
export function daysUntilCleared(entry: MyCropDates, today: IsoDate): number | null {
  return entry.auto_clear_date ? Math.max(0, daysBetween(today, entry.auto_clear_date)) : null;
}

/**
 * Preview on the planting date screen, before saving. Same formula as the backend
 * (harvest_dates in backend/business/my_crops.py); the backend's saved dates are the real ones.
 */
export function previewHarvestDates(plantingDate: IsoDate, daysToHarvest: number, earlyShare = 0.15) {
  const harvest = addDays(plantingDate, daysToHarvest);
  return { harvest, earlyStart: addDays(harvest, -Math.ceil(daysToHarvest * earlyShare)) };
}
