/**
 * One crop's statistics in detail (UC16 "Does the admin tap a crop? -> Show that crop's statistics in
 * detail"; Lab 12 getCropDetails(cropId)). Same period and place as the Statistics page it came from.
 * Loads again every 30 seconds while open, like the Statistics page (real time, C34).
 */
import { useFocusEffect, useLocalSearchParams } from 'expo-router';
import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { CROP_COUNTS, loadCropStatistics, type CountName, type CropStats, type Period } from '@/lib/statistics';

import { AppText } from './AppText';
import { BackHeader } from './BackHeader';
import { Card } from './Card';
import { OfflineBanner } from './OfflineBanner';
import { Screen } from './Screen';
import { REFRESH_SECONDS, useCountText, useCropLabel } from './StatisticsView';
import { colors, spacing } from './theme';

const COUNT_KEYS: Record<CountName, string> = {
  views: 'stats.views',
  saved_now: 'stats.savedNow',
  my_crops_now: 'stats.myCropsNow',
  planted: 'stats.planted',
  harvested: 'stats.harvested',
  removed: 'stats.removed',
  auto_cleared: 'stats.autoCleared',
  weather_checks: 'stats.weatherChecks',
  plans: 'stats.plans',
};

const PERIOD_KEYS: Record<Period, string> = {
  week: 'stats.thisWeek',
  month: 'stats.thisMonth',
  year: 'stats.thisYear',
  all: 'stats.allTime',
};

export function CropStatisticsView() {
  const { t } = useTranslation();
  const countText = useCountText();
  const cropLabel = useCropLabel();
  const params = useLocalSearchParams<{ cropId: string; period?: Period; psgc_code?: string }>();
  const period: Period = params.period ?? 'month';
  const psgcCode = params.psgc_code || null;
  const [crop, setCrop] = useState<CropStats | null>(null);
  const [offline, setOffline] = useState(false);

  useFocusEffect(
    useCallback(() => {
      const load = () =>
        loadCropStatistics(Number(params.cropId), period, psgcCode)
          .then((result) => {
            setCrop(result.crop);
            setOffline(false);
          })
          .catch(() => setOffline(true));
      load();
      const timer = setInterval(load, REFRESH_SECONDS * 1000);
      return () => clearInterval(timer);
    }, [params.cropId, period, psgcCode]),
  );

  return (
    <Screen>
      <BackHeader title={t('stats.cropDetails')} />
      {offline ? <OfflineBanner text={t('common.needsInternet')} /> : null}
      {crop === null && !offline ? <AppText muted>{t('common.loading')}</AppText> : null}
      {crop ? (
        <Card>
          <AppText variant="heading">{cropLabel(crop)}</AppText>
          <AppText variant="small" muted>
            {t(PERIOD_KEYS[period])}
          </AppText>
          {CROP_COUNTS.map((name) => (
            <View key={name} style={styles.row} accessible accessibilityLabel={`${t(COUNT_KEYS[name])}: ${countText(crop[name])}`}>
              <AppText style={{ flex: 1 }}>{t(COUNT_KEYS[name])}</AppText>
              <AppText style={{ fontWeight: '700' }}>{countText(crop[name])}</AppText>
            </View>
          ))}
        </Card>
      ) : null}
      <AppText variant="small" muted>
        {t('stats.privacyNote')}
      </AppText>
    </Screen>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: 'row',
    gap: spacing.sm,
    paddingVertical: spacing.sm,
    borderTopWidth: 1,
    borderTopColor: colors.border,
  },
});
