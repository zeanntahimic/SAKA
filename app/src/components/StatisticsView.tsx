/**
 * The Statistics page (UC16; wireframe wf_13 / Figure 126; activity diagrams 16.2.2 and 16.2.3).
 * Used by Active admins (Stats tab) and the Master Admin (their dashboard): the same page.
 * Real time (C34): the backend adds the totals up again on every load, and while the page is open it
 * loads again every 30 seconds, so a crop planted or harvested a moment ago shows up by itself.
 *   * Period: this week, this month, this year, all time. Place: all of Cebu or one city/municipality.
 *   * No data for the period -> "No data for this period yet."
 *   * Otherwise: totals, most-viewed and most-planted crops, searches with no results, farmers and
 *     SMS subscribers per city/municipality, and a table of crops (tap one for its details).
 *   * Download report: PDF or CSV, opened in the phone's browser.
 * Counts from 1 to 4 come from the backend as "fewer than 5" and are shown that way.
 */
import { router, useFocusEffect, type Href } from 'expo-router';
import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert, Pressable, StyleSheet, View } from 'react-native';

import { ApiError } from '@/lib/api';
import { formatDateTime } from '@/lib/weatherCheck';
import {
  barMax,
  downloadReport,
  loadStatistics,
  type Count,
  type CropLabel,
  type Period,
  type ReportFormat,
  type Statistics,
} from '@/lib/statistics';
import { useSettings } from '@/state/settings';

import { AppText } from './AppText';
import { BigButton } from './BigButton';
import { Card } from './Card';
import { ChoiceChips } from './ChoiceChips';
import { ErrorText } from './ErrorText';
import { OfflineBanner } from './OfflineBanner';
import { ProgressBar } from './ProgressBar';
import { Screen } from './Screen';
import { SelectField } from './SelectField';
import { Tag } from './Tag';
import { colors, minTouchSize, radii, spacing } from './theme';

const ALL_CEBU = 'all';
/** While a statistics page is open it loads again this often (real time, C34). */
export const REFRESH_SECONDS = 30;

/** "fewer than 5" in the user's language; other counts as numbers with commas. */
export function useCountText() {
  const { t } = useTranslation();
  return (count: Count) => (typeof count === 'number' ? count.toLocaleString('en-US') : t('stats.fewerThan5'));
}

export function useCropLabel() {
  const { language } = useSettings();
  return (crop: CropLabel) => (language === 'Cebu-Bisaya' ? crop.name_cebuano : crop.name_english);
}

type Props = {
  badge: string;
  /** Where a tapped crop's details open, e.g. "/admin/stats/crop/4?period=month". */
  cropHref: (cropId: number, period: Period, psgcCode: string | null) => Href;
};

export function StatisticsView({ badge, cropHref }: Props) {
  const { t } = useTranslation();
  const countText = useCountText();
  const cropLabel = useCropLabel();
  const [period, setPeriod] = useState<Period>('month');
  const [place, setPlace] = useState<string>(ALL_CEBU);
  const [stats, setStats] = useState<Statistics | null>(null);
  const [offline, setOffline] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);
  const psgcCode = place === ALL_CEBU ? null : place;

  const load = useCallback(() => {
    setError(null);
    loadStatistics(period, psgcCode)
      .then((result) => {
        setStats(result);
        setOffline(false);
      })
      .catch((caught) => {
        if (caught instanceof ApiError && caught.code !== 'network') setError(t('errors.unknown'));
        else setOffline(true);
      });
  }, [period, psgcCode, t]);
  useFocusEffect(
    useCallback(() => {
      load();
      const timer = setInterval(load, REFRESH_SECONDS * 1000);
      return () => clearInterval(timer);
    }, [load]),
  );

  async function download(fileFormat: ReportFormat) {
    setDownloading(true);
    setError(null);
    try {
      await downloadReport(period, psgcCode, fileFormat);
    } catch (caught) {
      setError(caught instanceof ApiError && caught.code === 'network' ? t('errors.network') : t('errors.unknown'));
    } finally {
      setDownloading(false);
    }
  }

  function askFormat() {
    Alert.alert(t('stats.downloadReport'), t('stats.chooseFormat'), [
      { text: t('common.cancel'), style: 'cancel' },
      { text: t('stats.csv'), onPress: () => void download('CSV') },
      { text: t('stats.pdf'), onPress: () => void download('PDF') },
    ]);
  }

  const shownForPeriod = stats && stats.psgc_code === psgcCode;

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <Screen>
        <Tag label={badge} tone="beige" />
        <AppText variant="title" accessibilityRole="header">
          {t('stats.title')}
        </AppText>

        <ChoiceChips
          accessibilityLabel={t('stats.period')}
          options={[
            { value: 'week', label: t('stats.thisWeek') },
            { value: 'month', label: t('stats.thisMonth') },
            { value: 'year', label: t('stats.thisYear') },
            { value: 'all', label: t('stats.allTime') },
          ]}
          selected={period}
          onChange={setPeriod}
        />
        <SelectField
          label={t('stats.place')}
          placeholder={t('stats.allCebu')}
          cancelLabel={t('common.cancel')}
          options={[
            { value: ALL_CEBU, label: t('stats.allCebu') },
            ...(stats?.places ?? []).map((p) => ({ value: p.psgc_code, label: p.city_municipality })),
          ]}
          selected={place}
          onChange={setPlace}
        />

        {offline ? <OfflineBanner text={t('common.needsInternet')} /> : null}
        {error ? <ErrorText text={error} /> : null}

        {stats === null && !offline && !error ? <AppText muted>{t('common.loading')}</AppText> : null}

        {stats && shownForPeriod ? (
          <>
            {stats.updated_at ? (
              <AppText variant="small" muted>
                {t('stats.updated', { date: formatDateTime(stats.updated_at, t) })}
              </AppText>
            ) : null}

            {!stats.has_data ? (
              <Card>
                <AppText>{t('stats.noData')}</AppText>
              </Card>
            ) : (
              <>
                <View style={styles.tiles}>
                  <Tile label={t('stats.cropViews')} value={countText(stats.summary.views)} />
                  <Tile label={t('stats.inMyCrops')} value={countText(stats.summary.my_crops_now)} />
                  <Tile label={t('stats.plansMade')} value={countText(stats.summary.plans)} />
                  <Tile label={t('stats.weatherChecks')} value={countText(stats.summary.weather_checks)} />
                </View>

                <CropBars title={t('stats.mostViewed')} rows={stats.most_viewed} cropLabel={cropLabel} countText={countText} />
                <CropBars title={t('stats.mostPlanted')} rows={stats.most_planted} cropLabel={cropLabel} countText={countText} />

                <Card>
                  <AppText variant="heading">{t('stats.noResultSearches')}</AppText>
                  {stats.not_found.length === 0 ? (
                    <AppText muted>{t('stats.none')}</AppText>
                  ) : (
                    <>
                      <AppText variant="small" muted>
                        {t('stats.considerAdding')}
                      </AppText>
                      <View style={styles.chips}>
                        {stats.not_found.map((search) => (
                          <View key={search.search_text} style={styles.chip}>
                            <AppText variant="small">
                              {search.search_text} · {countText(search.count)}
                            </AppText>
                          </View>
                        ))}
                      </View>
                    </>
                  )}
                </Card>

                <Card>
                  <AppText variant="heading">{t('stats.farmersPerPlace')}</AppText>
                  {stats.locations.length === 0 ? (
                    <AppText muted>{t('stats.none')}</AppText>
                  ) : (
                    stats.locations.map((p) => (
                      <View key={p.psgc_code} style={styles.placeRow}>
                        <AppText style={{ fontWeight: '700' }}>{p.city_municipality}</AppText>
                        <AppText variant="small" muted>
                          {t('stats.farmers')}: {countText(p.farmers)} · {t('stats.smsSubscribers')}: {countText(p.sms_subscribers)}
                        </AppText>
                      </View>
                    ))
                  )}
                </Card>

                <Card>
                  <AppText variant="heading">{t('stats.cropTable')}</AppText>
                  <AppText variant="small" muted>
                    {t('stats.cropTableHint')}
                  </AppText>
                  {stats.crops.map((crop) => (
                    <Pressable
                      key={crop.crop_id}
                      accessibilityRole="button"
                      accessibilityHint={t('stats.cropDetailsHint')}
                      onPress={() => router.push(cropHref(crop.crop_id, period, psgcCode))}
                      style={({ pressed }) => [styles.cropRow, pressed && { opacity: 0.6 }]}>
                      <View style={{ flex: 1 }}>
                        <AppText style={{ fontWeight: '700' }}>{cropLabel(crop)}</AppText>
                        <AppText variant="small" muted>
                          {t('stats.views')}: {countText(crop.views)} · {t('stats.myCropsNow')}: {countText(crop.my_crops_now)} ·{' '}
                          {t('stats.planted')}: {countText(crop.planted)}
                        </AppText>
                      </View>
                      <AppText muted>›</AppText>
                    </Pressable>
                  ))}
                </Card>
              </>
            )}

            <BigButton label={t('stats.downloadReport')} variant="secondary" onPress={askFormat} disabled={downloading} />
            <AppText variant="small" muted>
              {t('stats.privacyNote')}
            </AppText>
          </>
        ) : null}
      </Screen>
    </View>
  );
}

function Tile({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.tile} accessible accessibilityLabel={`${label}: ${value}`}>
      <AppText variant="small" muted>
        {label}
      </AppText>
      <AppText variant="heading">{value}</AppText>
    </View>
  );
}

function CropBars({
  title,
  rows,
  cropLabel,
  countText,
}: {
  title: string;
  rows: (CropLabel & { count: Count })[];
  cropLabel: (crop: CropLabel) => string;
  countText: (count: Count) => string;
}) {
  const { t } = useTranslation();
  const max = barMax(rows.map((row) => row.count));
  return (
    <Card>
      <AppText variant="heading">{title}</AppText>
      {rows.length === 0 ? (
        <AppText muted>{t('stats.none')}</AppText>
      ) : (
        rows.map((row) => (
          <View key={row.crop_id} style={{ gap: spacing.xs }}>
            <View style={styles.barLabel}>
              <AppText style={{ flex: 1 }}>{cropLabel(row)}</AppText>
              <AppText style={{ fontWeight: '700' }}>{countText(row.count)}</AppText>
            </View>
            <ProgressBar percent={(100 * (typeof row.count === 'number' ? row.count : 4)) / max} />
          </View>
        ))
      )}
    </Card>
  );
}

const styles = StyleSheet.create({
  tiles: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  tile: {
    flexGrow: 1,
    flexBasis: '45%',
    padding: spacing.md,
    borderRadius: radii.card,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.border,
    gap: spacing.xs,
  },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  chip: {
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    borderRadius: radii.chip,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.inputBackground,
  },
  barLabel: { flexDirection: 'row', gap: spacing.sm },
  placeRow: { paddingVertical: spacing.xs, gap: 2 },
  cropRow: {
    minHeight: minTouchSize,
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    paddingVertical: spacing.sm,
    borderTopWidth: 1,
    borderTopColor: colors.border,
  },
});
