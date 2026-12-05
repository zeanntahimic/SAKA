/**
 * Check harvest (UC9, wireframe wf_18): how close the crop is to harvest, the rule engine's answer
 * (Recommended / Moderately Recommended / Not Recommended yet), and a storm warning if a storm is
 * forecast in the next 3 days. "Mark as harvested" removes it from My Crops; "Not yet" goes back.
 */
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { AppText } from '@/components/AppText';
import { BackHeader } from '@/components/BackHeader';
import { BigButton } from '@/components/BigButton';
import { Card } from '@/components/Card';
import { ErrorText } from '@/components/ErrorText';
import { ForecastNote } from '@/components/ForecastNote';
import { ProgressBar } from '@/components/ProgressBar';
import { Screen } from '@/components/Screen';
import { Tag } from '@/components/Tag';
import { colors, radii, spacing } from '@/components/theme';
import { ApiError } from '@/lib/api';
import { cropName } from '@/lib/cropText';
import { daysBetween, todayIso } from '@/lib/dates';
import { formatDay } from '@/lib/formatDay';
import { problemText } from '@/lib/myCropMessages';
import { percentGrown } from '@/lib/myCropStage';
import { checkHarvest, resultTone, weekdayName, type HarvestCheck } from '@/lib/weatherCheck';
import { useMyCrops } from '@/state/myCrops';
import { useSettings } from '@/state/settings';
import { adviceKey, weatherResultKey } from '@/i18n/keys';

export default function CheckHarvestScreen() {
  const { t } = useTranslation();
  const { language } = useSettings();
  const { entryId } = useLocalSearchParams<{ entryId: string }>();
  const myCrops = useMyCrops();
  const entry = myCrops.items.find((item) => item.entry_id === Number(entryId));
  const [check, setCheck] = useState<HarvestCheck | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // The check runs once when the screen opens (the farmer tapped "Check harvest").
  useEffect(() => {
    checkHarvest(Number(entryId))
      .then(setCheck)
      .catch((problem) =>
        setError(
          problem instanceof ApiError && problem.code === 'network'
            ? t('common.needsInternet')
            : problem instanceof ApiError
              ? problem.message
              : t('errors.unknown'),
        ),
      );
  }, [entryId, t]);

  if (!entry) {
    return (
      <Screen>
        <BackHeader title={t('myCrops.checkHarvest')} />
        <AppText muted>{t('crop.notAvailableNow')}</AppText>
      </Screen>
    );
  }

  const today = todayIso();
  const name = entry.crop ? cropName(entry.crop, language) : t('myCrops.unknownCrop');
  const percent = percentGrown(entry, today);
  const dayNumber = daysBetween(entry.planting_date, today);
  const daysLeft = daysBetween(today, entry.estimated_harvest_date);
  const harvestDay = formatDay(entry.estimated_harvest_date, t);

  async function markHarvested() {
    setBusy(true);
    const problem = problemText(await myCrops.harvested(entry!.entry_id), t);
    setBusy(false);
    if (problem) return Alert.alert(problem);
    router.back();
  }

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <Screen>
        <BackHeader title={t('myCrops.checkHarvest')} />

        <Card style={{ gap: spacing.sm }}>
          <AppText variant="heading">{name}</AppText>
          <AppText variant="small" muted>
            {t('weather.plantedDay', { date: formatDay(entry.planting_date, t), day: dayNumber })}
          </AppText>
          <ProgressBar percent={percent} color={colors.primary} />
          <View style={styles.between}>
            <AppText variant="small" muted>
              {t('myCrops.percentGrown', { percent })}
            </AppText>
            <AppText variant="small" style={{ fontWeight: '700' }}>
              {t('myCrops.estHarvest')} {harvestDay}
            </AppText>
          </View>
        </Card>

        {check === null && !error ? (
          <AppText muted>{t('weather.checking')}</AppText>
        ) : error ? (
          <ErrorText text={error} />
        ) : check ? (
          <>
            <Card style={{ alignItems: 'center', gap: spacing.sm }}>
              <Tag label={t(weatherResultKey[check.result])} tone={resultTone[check.result]} />
              <AppText variant="title" accessibilityLiveRegion="polite" style={{ textAlign: 'center' }}>
                {t(`weather.harvestHeadline.${check.result}`)}
              </AppText>
              <AppText muted style={{ textAlign: 'center' }}>
                {daysLeft > 0
                  ? t('weather.harvestIn', { date: harvestDay, count: daysLeft })
                  : daysLeft === 0
                    ? t('weather.harvestToday')
                    : t('weather.harvestPassed', { date: harvestDay })}
              </AppText>
            </Card>

            {check.storm_expected ? (
              <View accessibilityRole="alert" style={styles.storm}>
                <AppText variant="heading">
                  {t('weather.stormExpected', { day: weekdayName(check.storm_expected, t) })}
                </AppText>
                <AppText>{t('weather.stormBody')}</AppText>
                {check.advice ? (
                  <AppText style={{ fontWeight: '700' }}>{t(adviceKey[check.advice])}</AppText>
                ) : null}
              </View>
            ) : null}

            <ForecastNote forecastDate={check.forecast_date} outdated={check.outdated} />
          </>
        ) : null}

        <AppText variant="small" muted>
          {t('weather.harvestedNote')}
        </AppText>
      </Screen>

      <SafeAreaView edges={['bottom']} style={styles.bottom}>
        <BigButton label={busy ? t('auth.pleaseWait') : t('weather.markHarvested')} onPress={markHarvested} disabled={busy} />
        <BigButton variant="secondary" label={t('weather.notYet')} onPress={() => router.back()} disabled={busy} />
      </SafeAreaView>
    </View>
  );
}

const styles = StyleSheet.create({
  between: { flexDirection: 'row', justifyContent: 'space-between', flexWrap: 'wrap', gap: spacing.xs },
  storm: {
    padding: spacing.md,
    gap: spacing.xs,
    borderRadius: radii.card,
    borderWidth: 1,
    borderColor: colors.warning,
    backgroundColor: colors.warningSoft,
  },
  bottom: { padding: spacing.md, gap: spacing.sm, backgroundColor: colors.surface },
});
