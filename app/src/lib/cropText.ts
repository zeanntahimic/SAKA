/**
 * How a crop's names are shown: the main name follows the user's language
 * (CLAUDE.md: every crop name follows the user's language), the other names below it.
 */
import type { Language } from '@/i18n';

import type { Crop } from './cropSearch';

export function cropName(crop: Crop, language: Language): string {
  return language === 'Cebu-Bisaya' ? crop.name_cebuano : crop.name_english;
}

/** The two names that are not the main one, e.g. "Talong · Talong". */
export function otherNames(crop: Crop, language: Language): string[] {
  return language === 'Cebu-Bisaya'
    ? [crop.name_english, crop.name_filipino]
    : [crop.name_filipino, crop.name_cebuano];
}
