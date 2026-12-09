/**
 * Whether to keep a saved or planted crop on the phone, following Settings > offline_setting
 * (CLAUDE.md "Saved Crops" / "My Crops"). Returns null if the farmer cancelled.
 *
 * Not enough storage (UC3 / UC4 exception, added 9 Dec 2026): the crop is still saved or added,
 * without offline access, and the farmer is told. A crop's offline copy is only a few kilobytes, so
 * "not enough" means the phone is nearly full: less than MIN_FREE_BYTES left (expo-file-system).
 * If the phone does not tell its free space, offline access is allowed.
 */
import type { TFunction } from 'i18next';
import { Alert } from 'react-native';

import { freeBytes } from '@/lib/phoneStorage';
import type { OfflineSetting } from '@/state/session';

/** Below this much free space, crops are not kept offline (the phone needs room to work). */
export const MIN_FREE_BYTES = 10 * 1024 * 1024;

export function hasRoomOffline(free: number | null = freeBytes()): boolean {
  return free === null || free >= MIN_FREE_BYTES;
}

/** kind: what is being done, for the "not enough storage" message. */
export async function chooseOfflineAccess(
  setting: OfflineSetting,
  t: TFunction,
  kind: 'save' | 'plant' = 'save',
): Promise<boolean | null> {
  const wanted = await askOfflineAccess(setting, t);
  if (wanted && !hasRoomOffline()) {
    Alert.alert(t(kind === 'save' ? 'saved.savedNoOffline' : 'myCrops.addedNoOffline'));
    return false;
  }
  return wanted;
}

function askOfflineAccess(setting: OfflineSetting, t: TFunction): Promise<boolean | null> {
  if (setting === 'Always save offline') return Promise.resolve(true);
  if (setting === 'Never save offline') return Promise.resolve(false);
  return new Promise((resolve) => {
    Alert.alert(
      t('saved.askOfflineTitle'),
      t('saved.askOfflineBody'),
      [
        { text: t('common.cancel'), style: 'cancel', onPress: () => resolve(null) },
        { text: t('saved.notOffline'), onPress: () => resolve(false) },
        { text: t('saved.keepOffline'), onPress: () => resolve(true) },
      ],
      { cancelable: true, onDismiss: () => resolve(null) },
    );
  });
}
