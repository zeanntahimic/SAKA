/**
 * Some texts are picked from a value that comes from the database or the backend
 * (crop type, harvest time group, weather result, crop advice). These maps give the
 * matching key in en.json / ceb.json, whose key names come from the team's translation files.
 */
import type { CropType, HarvestTime } from '@/lib/cropSearch';

export const cropTypeKey: Record<CropType, string> = {
  Cereals: 'cropType.cereals',
  Vegetables: 'cropType.vegetables',
  'Root crops': 'cropType.rootCrops',
  Fruits: 'cropType.fruits',
};

export const harvestTimeKey: Record<HarvestTime, string> = {
  '1 week': 'harvestTime.1w',
  '2 weeks': 'harvestTime.2w',
  '3 weeks': 'harvestTime.3w',
  '1 month': 'harvestTime.1m',
  'more than 1 month': 'harvestTime.more',
};

/** Weather check results, as the backend sends them (backend/services/weather_rules.py). */
export const weatherResultKey: Record<string, string> = {
  Recommended: 'weather.result.recommended',
  'Moderately Recommended': 'weather.result.moderate',
  'Not Recommended': 'weather.result.notRecommended',
  'Not Recommended yet': 'weather.result.notYet',
};

/** Crop advice during a storm, as the backend sends it. */
export const adviceKey: Record<string, string> = {
  'Harvest early if mature': 'weather.advice.harvestEarly',
  'Protect your crop': 'weather.advice.protect',
};
