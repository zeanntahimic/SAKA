/**
 * Settings > Offline Library (UC13 "The User Manages the Offline Library", CLAUDE.md "Offline Library"):
 *  - storage SAKA uses on the phone and the free space left,
 *  - what happens when a crop is saved (Ask me each time / Always save offline / Never save offline),
 *  - every Saved Crops and My Crops crop with its size and an "Available offline" switch,
 *  - "Remove all" (asks first): no crop is kept offline; the lists and calendar dates stay.
 * A crop switched off is taken out of the crop copy on the phone (lib/cropLibrary.ts).
 */
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert, View } from 'react-native';

import { apiPatch, apiPost } from '@/lib/api';
import { applyOfflineChoices } from '@/lib/cropLibrary';
import type { Crop } from '@/lib/cropSearch';
import { cropName } from '@/lib/cropText';
import { hasRoomOffline } from '@/lib/offlineChoice';
import { formatBytes, freeBytes, sakaBytesUsed, textBytes } from '@/lib/phoneStorage';
import { useMyCrops } from '@/state/myCrops';
import { useSavedCrops } from '@/state/savedCrops';
import { useSession, type OfflineSetting } from '@/state/session';
import { useSettings } from '@/state/settings';

import { AppText } from '../AppText';
import { BackHeader } from '../BackHeader';
import { BigButton } from '../BigButton';
import { ChoiceChips } from '../ChoiceChips';
import { Screen } from '../Screen';
import { RowGroup, SectionLabel, ToggleRow } from '../SettingsRows';
import { colors, radii, spacing } from '../theme';

const OFFLINE_SETTINGS: [OfflineSetting, string][] = [
  ['Ask me each time', 'settings.offline.askEachTime'],
  ['Always save offline', 'settings.offline.always'],
  ['Never save offline', 'settings.offline.never'],
];

/** About how much one crop's details take on the phone. */
function cropSize(crop: Crop | null): string {
  return formatBytes(crop ? textBytes(JSON.stringify(crop)) : 0);
}

export function OfflineLibrarySettings() {
  const { t } = useTranslation();
  const { language } = useSettings();
  const { offlineSetting, reload } = useSession();
  const saved = useSavedCrops();
  const myCrops = useMyCrops();
  const [busy, setBusy] = useState(false);
  const [, setTick] = useState(0); // redraw the storage numbers after a change

  const free = freeBytes();
  const used = formatBytes(sakaBytesUsed());

  async function run(change: () => Promise<unknown>) {
    setBusy(true);
    try {
      await change();
      await Promise.all([saved.refresh(), myCrops.refresh()]);
      applyOfflineChoices();
      setTick((tick) => tick + 1);
    } catch {
      Alert.alert(t('common.needsInternet'));
    }
    setBusy(false);
  }

  /** One crop's "Available offline" switch. Turning it on needs room on the phone (UC13 exception). */
  function setOffline(path: string, value: boolean) {
    if (value && !hasRoomOffline(free)) return Alert.alert(t('settings.offline.notEnoughStorage'));
    run(() => apiPatch(path, { available_offline: value }));
  }

  function chooseSetting(value: OfflineSetting) {
    run(() => apiPatch('/settings/preferences', { offline_setting: value }).then(reload));
  }

  function confirmRemoveAll() {
    Alert.alert(t('settings.offline.removeAll'), t('settings.offline.removeAllConfirm'), [
      { text: t('common.cancel'), style: 'cancel' },
      { text: t('settings.offline.removeAll'), style: 'destructive', onPress: () => run(() => apiPost('/settings/offline/remove-all')) },
    ]);
  }

  const hasCrops = saved.items.length > 0 || myCrops.items.length > 0;

  return (
    <Screen>
      <BackHeader title={t('settings.offlineLibrary')} />

      <View style={{ padding: spacing.md, borderRadius: radii.card, backgroundColor: colors.surface }}>
        <AppText style={{ fontWeight: '700' }}>
          {t('settings.offline.storageUsed', { used, free: free === null ? '–' : formatBytes(free) })}
        </AppText>
      </View>

      <SectionLabel text={t('settings.offline.whenSaving')} />
      <ChoiceChips
        accessibilityLabel={t('settings.offline.whenSaving')}
        options={OFFLINE_SETTINGS.map(([value, label]) => ({ value, label: t(label) }))}
        selected={offlineSetting}
        onChange={chooseSetting}
      />

      {!hasCrops ? <AppText muted>{t('settings.offline.noCrops')}</AppText> : null}

      {saved.items.length > 0 ? (
        <>
          <SectionLabel text={t('nav.savedCrops')} />
          <RowGroup>
            {saved.items.map((item) => (
              <ToggleRow
                key={`s${item.saved_id}`}
                label={item.crop ? cropName(item.crop, language) : t('crop.notAvailable')}
                detail={`${t('settings.offline.availableOffline')} · ${cropSize(item.crop)}`}
                value={item.available_offline}
                disabled={busy || !item.crop}
                onChange={(value) => setOffline(`/settings/offline/saved/${item.saved_id}`, value)}
              />
            ))}
          </RowGroup>
        </>
      ) : null}

      {myCrops.items.length > 0 ? (
        <>
          <SectionLabel text={t('nav.myCrops')} />
          <RowGroup>
            {myCrops.items.map((entry) => (
              <ToggleRow
                key={`m${entry.entry_id}`}
                label={entry.crop ? cropName(entry.crop, language) : t('crop.notAvailable')}
                detail={`${t('settings.offline.availableOffline')} · ${cropSize(entry.crop)}`}
                value={entry.available_offline}
                disabled={busy}
                onChange={(value) => setOffline(`/settings/offline/my-crops/${entry.entry_id}`, value)}
              />
            ))}
          </RowGroup>
        </>
      ) : null}

      {hasCrops ? (
        <BigButton variant="secondary" label={t('settings.offline.removeAll')} onPress={confirmRemoveAll} disabled={busy} />
      ) : null}
    </Screen>
  );
}
