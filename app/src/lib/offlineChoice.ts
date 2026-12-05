/**
 * Whether to keep a saved or planted crop on the phone, following Settings > offline_setting
 * (CLAUDE.md "Saved Crops" / "My Crops"). Returns null if the farmer cancelled.
 *
 * TODO(team): "not enough storage -> saved without offline access" needs the expo-file-system
 * package to check free space (asked the team). A crop's offline copy is a few kilobytes,
 * so for now offline access is always allowed.
 */
import type { TFunction } from 'i18next';
import { Alert } from 'react-native';

import type { OfflineSetting } from '@/state/session';

export function chooseOfflineAccess(setting: OfflineSetting, t: TFunction): Promise<boolean | null> {
  if (setting === 'Always save offline') return Promise.resolve(true);
  if (setting === 'Never save offline') return Promise.resolve(false);
  return new Promise((resolve) => {
    Alert.alert(
      t('saved.askOfflineTitle'),
      t('saved.askOfflineBody'),
      [
        { text: t('settings.cancel'), style: 'cancel', onPress: () => resolve(null) },
        { text: t('saved.notOffline'), onPress: () => resolve(false) },
        { text: t('saved.keepOffline'), onPress: () => resolve(true) },
      ],
      { cancelable: true, onDismiss: () => resolve(null) },
    );
  });
}
