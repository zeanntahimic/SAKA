/**
 * Planting date (wireframe wf_17, Figma draft "17 Planting Date"), used to add a crop to My Crops
 * and to edit a planting date. Shows the estimated harvest window and the reminder schedule.
 */
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import type { Crop } from '@/lib/cropSearch';
import { cropName, otherNames } from '@/lib/cropText';
import { addDays, todayIso, type IsoDate } from '@/lib/dates';
import { formatDay } from '@/lib/formatDay';
import { previewHarvestDates } from '@/lib/myCropStage';
import { useSettings } from '@/state/settings';

import { AppText } from './AppText';
import { BackHeader } from './BackHeader';
import { BigButton } from './BigButton';
import { Card } from './Card';
import { ChoiceChips } from './ChoiceChips';
import { ErrorText } from './ErrorText';
import { MonthCalendar } from './MonthCalendar';
import { Screen } from './Screen';
import { colors, radii, spacing } from './theme';

type Props = {
  crop: Crop;
  initialDate?: IsoDate;
  submitLabel: string;
  /** Saves the date. Returns an error message to show, or null when it worked. */
  onSubmit: (plantingDate: IsoDate) => Promise<string | null>;
};

export function PlantingDateForm({ crop, initialDate, submitLabel, onSubmit }: Props) {
  const { t } = useTranslation();
  const { language } = useSettings();
  const today = todayIso();
  const yesterday = addDays(today, -1);
  const [date, setDate] = useState<IsoDate>(initialDate ?? today);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const { harvest, earlyStart } = previewHarvestDates(date, crop.days_to_harvest);
  const alreadyReady = harvest < today;
  const quickPick = date === today ? 'today' : date === yesterday ? 'yesterday' : 'other';

  async function submit() {
    setBusy(true);
    setError(null);
    const problem = await onSubmit(date);
    if (problem) setError(problem);
    setBusy(false);
  }

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <Screen>
        <BackHeader title={t('myCrops.plantingDate')} />

        <Card style={{ gap: spacing.xs }}>
          <AppText variant="heading">{cropName(crop, language)}</AppText>
          <AppText variant="small" muted>
            {[...otherNames(crop, language), t('myCrops.daysToHarvest', { count: crop.days_to_harvest })].join(' · ')}
          </AppText>
        </Card>

        <AppText variant="heading">{t('myCrops.whenPlanted')}</AppText>
        <ChoiceChips
          accessibilityLabel={t('myCrops.whenPlanted')}
          options={[
            { value: 'today', label: t('common.today') },
            { value: 'yesterday', label: t('myCrops.yesterday') },
          ]}
          selected={quickPick}
          onChange={(pick) => setDate(pick === 'today' ? today : yesterday)}
        />

        <Card>
          <MonthCalendar key={date.slice(0, 7)} value={date} onChange={setDate} maxDate={today} />
        </Card>

        <View
          accessible
          style={{
            padding: spacing.md,
            gap: spacing.xs,
            borderRadius: radii.card,
            borderWidth: 1,
            borderColor: colors.codeBoxBorder,
            backgroundColor: colors.codeBox,
          }}>
          <AppText variant="small" muted>
            {t('myCrops.estimatedHarvestLabel')}
          </AppText>
          <AppText variant="heading">
            {t('myCrops.harvestWindow', { from: formatDay(earlyStart, t), to: formatDay(harvest, t) })}
          </AppText>
          {alreadyReady ? (
            <AppText style={{ fontWeight: '700', color: colors.primaryDark }}>{t('myCrops.alreadyReady')}</AppText>
          ) : (
            <AppText variant="small" muted>
              {t('myCrops.reminderNote')}
            </AppText>
          )}
        </View>

        {error ? <ErrorText text={error} /> : null}
      </Screen>

      <SafeAreaView edges={['bottom']} style={{ padding: spacing.md, backgroundColor: colors.surface }}>
        <BigButton label={busy ? t('auth.pleaseWait') : submitLabel} onPress={submit} disabled={busy} />
      </SafeAreaView>
    </View>
  );
}
