/**
 * My Crops (UC4, wireframes wf_05 and wf_05a): planted crops with growth progress and estimated harvest
 * dates, Edit date, Remove (asks first), Harvested, and the auto-clear notice.
 * "Check harvest" opens the harvest check (UC9, wireframe wf_18).
 */
import { router } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert, View } from 'react-native';

import { AppText } from '@/components/AppText';
import { AutoClearNotice } from '@/components/AutoClearNotice';
import { BigButton } from '@/components/BigButton';
import { MyCropCard } from '@/components/MyCropCard';
import { OfflineBanner } from '@/components/OfflineBanner';
import { Screen } from '@/components/Screen';
import { spacing } from '@/components/theme';
import { cropName } from '@/lib/cropText';
import { todayIso } from '@/lib/dates';
import { problemText } from '@/lib/myCropMessages';
import { daysUntilCleared, stageOf } from '@/lib/myCropStage';
import { useMyCrops, type MyCropResult } from '@/state/myCrops';
import { useSettings } from '@/state/settings';

export default function MyCropsScreen() {
  const { t } = useTranslation();
  const { language } = useSettings();
  const myCrops = useMyCrops();
  const [busyId, setBusyId] = useState<number | null>(null);
  const today = todayIso();

  async function run(entryId: number, action: () => Promise<MyCropResult>) {
    setBusyId(entryId);
    const problem = problemText(await action(), t);
    setBusyId(null);
    if (problem) Alert.alert(problem);
  }

  function confirmRemove(entryId: number) {
    Alert.alert(t('myCrops.removeTitle'), t('myCrops.removeBody'), [
      { text: t('common.cancel'), style: 'cancel' },
      { text: t('common.remove'), style: 'destructive', onPress: () => run(entryId, () => myCrops.remove(entryId)) },
    ]);
  }

  // The auto-clear question, unless the farmer already chose Keep Tracking.
  const warnings = myCrops.items.filter(
    (entry) => stageOf(entry, today) === 'auto-clear warning' && entry.status !== 'Keeping Track',
  );

  return (
    <Screen>
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
        <AppText variant="title" accessibilityRole="header">
          {t('nav.myCrops')}
        </AppText>
        {myCrops.items.length > 0 ? (
          <AppText muted>{t('myCrops.countPlanted', { count: myCrops.items.length })}</AppText>
        ) : null}
      </View>

      {myCrops.offline && myCrops.lastUpdated ? (
        <OfflineBanner text={t('myCrops.offline', { date: myCrops.lastUpdated.toLocaleDateString() })} />
      ) : null}

      {warnings.map((entry) => (
        <AutoClearNotice
          key={`warning-${entry.entry_id}`}
          cropName={entry.crop ? cropName(entry.crop, language) : t('myCrops.unknownCrop')}
          daysLeft={daysUntilCleared(entry, today) ?? 0}
          busy={busyId === entry.entry_id}
          onHarvested={() => run(entry.entry_id, () => myCrops.harvested(entry.entry_id))}
          onKeepTracking={() => run(entry.entry_id, () => myCrops.keepTracking(entry.entry_id))}
        />
      ))}

      {myCrops.loading ? (
        <AppText muted>{t('crops.loading')}</AppText>
      ) : myCrops.items.length === 0 ? (
        <View style={{ gap: spacing.md }}>
          <AppText muted style={{ textAlign: 'center' }}>
            {t('myCrops.emptyWithHint')}
          </AppText>
          <BigButton variant="secondary" label={t('myCrops.findCrops')} onPress={() => router.navigate('/farmer/crops')} />
        </View>
      ) : (
        myCrops.items.map((entry) => (
          <MyCropCard
            key={entry.entry_id}
            entry={entry}
            today={today}
            busy={busyId === entry.entry_id}
            onEditDate={() =>
              router.push({ pathname: '/farmer/my-crops/edit/[entryId]', params: { entryId: String(entry.entry_id) } })
            }
            onCheckHarvest={() =>
              router.push({ pathname: '/farmer/my-crops/harvest/[entryId]', params: { entryId: String(entry.entry_id) } })
            }
            onRemove={() => confirmRemove(entry.entry_id)}
            // Harvested is removed without asking (CLAUDE.md "My Crops").
            onHarvested={() => run(entry.entry_id, () => myCrops.harvested(entry.entry_id))}
          />
        ))
      )}
    </Screen>
  );
}
