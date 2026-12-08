/**
 * Crop usage statistics (UC16), read from the backend (backend/business/statistics.py).
 * Only Active admins and the Master Admin may open them. Totals only; a count from 1 to 4
 * comes back as the text "fewer than 5" (the screen shows t('stats.fewerThan5') for it).
 */
import { Linking } from 'react-native';

import { apiGet, apiPost, backendUrl } from './api';

export type Period = 'week' | 'month' | 'year' | 'all';
export type Count = number | 'fewer than 5';
export type ReportFormat = 'PDF' | 'CSV';

/** The columns of the crop table, in the order of the lab's activity diagram (Figure 16.2.2). */
export const CROP_COUNTS = [
  'views',
  'saved_now',
  'my_crops_now',
  'planted',
  'harvested',
  'removed',
  'auto_cleared',
  'weather_checks',
  'plans',
] as const;
export type CountName = (typeof CROP_COUNTS)[number];

export type CropLabel = { crop_id: number; name_english: string; name_cebuano: string };
export type CropStats = CropLabel & Record<CountName, Count>;

export type Statistics = {
  period: string;
  psgc_code: string | null;
  updated_at: string | null;
  has_data: boolean;
  message: string | null;
  summary: Record<CountName, Count>;
  most_viewed: (CropLabel & { count: Count })[];
  most_planted: (CropLabel & { count: Count })[];
  not_found: { search_text: string; count: Count }[];
  locations: { psgc_code: string; city_municipality: string; farmers: Count; sms_subscribers: Count }[];
  crops: CropStats[];
  places: { psgc_code: string; city_municipality: string }[];
};

function query(period: Period, psgcCode: string | null) {
  return `period=${period}${psgcCode ? `&psgc_code=${encodeURIComponent(psgcCode)}` : ''}`;
}

/** viewStatistics(period) + filterByLocation(psgcCode). */
export function loadStatistics(period: Period, psgcCode: string | null): Promise<Statistics> {
  return apiGet<Statistics>(`/statistics?${query(period, psgcCode)}`);
}

/** getCropDetails(cropId). */
export function loadCropStatistics(cropId: number, period: Period, psgcCode: string | null) {
  return apiGet<{ period: string; updated_at: string | null; crop: CropStats }>(
    `/statistics/crops/${cropId}?${query(period, psgcCode)}`,
  );
}

/**
 * Download report: the backend makes a one-time link (5 minutes); the phone's browser opens it and
 * downloads the PDF or CSV file.
 */
export async function downloadReport(period: Period, psgcCode: string | null, fileFormat: ReportFormat) {
  const { path } = await apiPost<{ path: string }>('/statistics/report', {
    period,
    psgc_code: psgcCode,
    file_format: fileFormat,
  });
  await Linking.openURL(`${backendUrl()}${path}`);
}

/** The largest plain number in a list (for the bars); "fewer than 5" counts as 4 at most. */
export function barMax(counts: Count[]): number {
  return Math.max(1, ...counts.map((count) => (typeof count === 'number' ? count : 4)));
}
