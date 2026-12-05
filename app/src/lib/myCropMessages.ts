/** Turn a My Crops result into the words shown to the farmer (null when it worked). */
import type { TFunction } from 'i18next';

import type { MyCropResult } from '@/state/myCrops';

export function problemText(result: MyCropResult, t: TFunction): string | null {
  if (result.ok) return null;
  if (result.code === 'network') return t('common.needsInternet');
  if (result.code === 'invalid_planting_date') return t('myCrops.invalidDate');
  return result.message ?? t('errors.unknown');
}
