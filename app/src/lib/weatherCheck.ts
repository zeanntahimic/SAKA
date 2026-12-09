/**
 * Weather-Based Recommendation, app side (UC9). The backend (backend/business/weather_recommendation.py)
 * gets the forecast, runs the fixed rules and records the check; the app only shows the answer.
 * Needs internet: the forecast is not kept on the phone.
 */
import type { TFunction } from 'i18next';

import { apiGet, apiPost } from './api';

export type WeatherResult = 'Recommended' | 'Moderately Recommended' | 'Not Recommended' | 'Not Recommended yet';
export type WeatherLevel = 'Clear' | 'Caution' | 'Storm';

type ForecastInfo = {
  /** When the forecast was retrieved (ISO date and time). */
  forecast_date: string;
  /** True when Open-Meteo could not be reached and the last saved forecast was used. */
  outdated: boolean;
};

export type PlantingCheck =
  | { available: false; message: string }
  | ({
      available: true;
      result: WeatherResult;
      level: WeatherLevel;
      days: number;
      days_not_ideal: number;
      temp_min: number | null;
      temp_max: number | null;
      rain_total: number;
    } & ForecastInfo);

export type HarvestCheck = {
  result: WeatherResult;
  /** When the first storm hour in the next 3 days is, or null. */
  storm_expected: string | null;
  advice: 'Harvest early if mature' | 'Protect your crop' | null;
} & ForecastInfo;

export function checkPlanting(cropId: number): Promise<PlantingCheck> {
  return apiPost<PlantingCheck>('/weather/planting-check', { crop_id: cropId });
}

export function checkHarvest(entryId: number): Promise<HarvestCheck> {
  return apiPost<HarvestCheck>('/weather/harvest-check', { entry_id: entryId });
}

/** The home screen weather (wireframe wf_02). Not recorded as a weather check. */
/** One word for the weather (C37), from Open-Meteo's weather code; null when not known. */
export type WeatherDescription =
  | 'clear'
  | 'mostly_clear'
  | 'partly_cloudy'
  | 'cloudy'
  | 'fog'
  | 'windy'
  | 'drizzle'
  | 'light_rain'
  | 'showers'
  | 'rain'
  | 'heavy_rain'
  | 'thunderstorm';

export type HomeWeather = {
  location: { city_municipality: string | null; province: string | null };
  now: { temperature: number | null; rain: number | null; wind: number | null; description: WeatherDescription | null };
  days: { date: string; temp_max: number; temp_min: number; rain_total: number; description: WeatherDescription | null }[];
  /** Level for the next 3 days, and when the first storm hour is (null when no storm). */
  storm_level: WeatherLevel;
  storm_expected: string | null;
  /** Level for the next 7 days: the advice next to "In season this month" crops. */
  planting_level: WeatherLevel;
} & ForecastInfo;

export function getHomeWeather(): Promise<HomeWeather> {
  return apiGet<HomeWeather>('/weather/home');
}

/** Tag color for each result. */
export const resultTone: Record<WeatherResult, 'green' | 'orange' | 'red' | 'beige'> = {
  Recommended: 'green',
  'Moderately Recommended': 'orange',
  'Not Recommended': 'red',
  'Not Recommended yet': 'beige',
};

/** "Dec 5, 9:30 AM" in the user's language. */
export function formatDateTime(iso: string, t: TFunction): string {
  const date = new Date(iso);
  const day = t('dayShort', { month: t(`monthsShort.${date.getMonth()}`), day: date.getDate() });
  const hour = date.getHours() % 12 || 12;
  const minutes = String(date.getMinutes()).padStart(2, '0');
  return t('weather.dateTime', { day, time: `${hour}:${minutes}`, half: date.getHours() < 12 ? 'AM' : 'PM' });
}

/** "Saturday" in the user's language. */
export function weekdayName(iso: string, t: TFunction): string {
  return t(`weekdays.${new Date(iso).getDay()}`);
}
