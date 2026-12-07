/** "2026-10-24" -> "Oct 24" in the user's language (month names come from the translation files). */
import type { TFunction } from 'i18next';

import { fromIsoDate, type IsoDate } from './dates';

export function formatDay(iso: IsoDate, t: TFunction): string {
  const date = fromIsoDate(iso);
  return t('dayShort', { month: t(`monthsShort.${date.getMonth()}`), day: date.getDate() });
}
