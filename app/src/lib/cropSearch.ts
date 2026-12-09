/**
 * Crop Search and Filter Function (UC2, CLAUDE.md section 5 "Search").
 * Plain functions with no screens, so they work the same online and offline.
 *
 *  - Search by English, Filipino, Cebu-Bisaya or local names, ignoring capitals ("kamatis" finds tomato).
 *  - Filters: season (a "Both" crop appears in Rainy and in Dry), crop type, harvest time.
 *  - Results sorted from the quickest harvest to the longest.
 *  - Hidden crops never appear.
 */

export type Season = 'Rainy' | 'Dry' | 'Both';
export type CropType = 'Cereals' | 'Vegetables' | 'Root crops' | 'Fruits';
export type HarvestTime = '1 week' | '2 weeks' | '3 weeks' | '1 month' | 'more than 1 month';

/** One row of the crops table (D3). */
export type Crop = {
  crop_id: number;
  name_english: string;
  name_filipino: string;
  name_cebuano: string;
  local_names: string[];
  description_english: string | null; // added 9 Dec 2026 (not in the ERD)
  description_cebuano: string | null;
  crop_type: CropType;
  best_season: Season;
  planting_season_start: number; // month 1-12
  days_to_harvest: number;
  ideal_temp_min: number | null;
  ideal_temp_max: number | null;
  max_rainfall: number | null;
  photo: string | null;
  photo_source: string | null;
  is_hidden: boolean;
  last_updated: string;
};

export const CROP_TYPES: CropType[] = ['Cereals', 'Vegetables', 'Root crops', 'Fruits'];
export const HARVEST_TIMES: HarvestTime[] = ['1 week', '2 weeks', '3 weeks', '1 month', 'more than 1 month'];

export type CropFilters = {
  season: 'Rainy' | 'Dry' | null;
  cropType: CropType | null;
  harvestTime: HarvestTime | null;
};

export const NO_FILTERS: CropFilters = { season: null, cropType: null, harvestTime: null };

/** "  Pétsay " -> "petsay": no capitals, no accents, no extra spaces. */
export function normalize(text: string): string {
  return text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().trim().replace(/\s+/g, ' ');
}

/** Every name of a crop, in every language. */
export function allNames(crop: Crop): string[] {
  return [crop.name_english, crop.name_filipino, crop.name_cebuano, ...(crop.local_names ?? [])];
}

export function matchesName(crop: Crop, text: string): boolean {
  const wanted = normalize(text);
  if (!wanted) return true;
  return allNames(crop).some((name) => normalize(name).includes(wanted));
}

/**
 * Harvest time group from days_to_harvest.
 * TODO(team): CLAUDE.md lists the groups but not their exact edges. Used here:
 * up to 7 days = 1 week, 8-14 = 2 weeks, 15-21 = 3 weeks, 22-30 = 1 month, over 30 = more than 1 month.
 */
export function harvestTimeOf(daysToHarvest: number): HarvestTime {
  if (daysToHarvest <= 7) return '1 week';
  if (daysToHarvest <= 14) return '2 weeks';
  if (daysToHarvest <= 21) return '3 weeks';
  if (daysToHarvest <= 30) return '1 month';
  return 'more than 1 month';
}

export function matchesFilters(crop: Crop, filters: CropFilters): boolean {
  if (filters.season && crop.best_season !== filters.season && crop.best_season !== 'Both') return false;
  if (filters.cropType && crop.crop_type !== filters.cropType) return false;
  if (filters.harvestTime && harvestTimeOf(crop.days_to_harvest) !== filters.harvestTime) return false;
  return true;
}

/** The crop list for a search: visible crops that match, quickest harvest first. */
export function searchCrops(crops: Crop[], text: string, filters: CropFilters): Crop[] {
  return crops
    .filter((crop) => !crop.is_hidden && matchesName(crop, text) && matchesFilters(crop, filters))
    .sort((a, b) => a.days_to_harvest - b.days_to_harvest || a.name_english.localeCompare(b.name_english));
}

/** Name suggestions while typing: names that contain the text (up to `limit`), not the text itself. */
export function nameSuggestions(crops: Crop[], text: string, limit = 4): string[] {
  const wanted = normalize(text);
  if (!wanted) return [];
  const found = new Map<string, string>(); // normalized -> as written
  for (const crop of crops) {
    if (crop.is_hidden) continue;
    for (const name of allNames(crop)) {
      const key = normalize(name);
      if (key.includes(wanted) && key !== wanted && !found.has(key)) found.set(key, name);
    }
  }
  return [...found.values()].sort((a, b) => a.localeCompare(b)).slice(0, limit);
}
