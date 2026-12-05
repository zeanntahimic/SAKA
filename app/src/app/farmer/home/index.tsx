/**
 * Farmer home (wireframe wf_02, Figma draft "02 Home"): greeting, weather for the farm location with the
 * next four days, a storm warning (SAKA's own thresholds, next 3 days), a short list of My Crops with
 * days left to harvest, and crops whose planting season starts this month.
 * "Alerts" at the top right opens the notifications list (wf_07, UC5).
 * Not here yet (their features come later): "Suggest a crop" (UC7),
 * and the farmer's name (farmers do not enter a name at sign-up).
 */
import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, ScrollView, StyleSheet, View } from 'react-native';

import { AppText } from '@/components/AppText';
import { BigButton } from '@/components/BigButton';
import { Card } from '@/components/Card';
import { HomeWeatherCard } from '@/components/HomeWeatherCard';
import { ProgressBar } from '@/components/ProgressBar';
import { Screen } from '@/components/Screen';
import { Tag } from '@/components/Tag';
import { cardShadow, colors, minTouchSize, radii, spacing } from '@/components/theme';
import { ApiError } from '@/lib/api';
import { useCropLibrary } from '@/lib/cropLibrary';
import { cropName } from '@/lib/cropText';
import { daysBetween, todayIso } from '@/lib/dates';
import { percentGrown } from '@/lib/myCropStage';
import { getHomeWeather, weekdayName, type HomeWeather, type WeatherLevel } from '@/lib/weatherCheck';
import { useMyCrops } from '@/state/myCrops';
import { useSettings } from '@/state/settings';

/** Same advice words as the seasonal planting alerts (CLAUDE.md "Seasonal planting alerts"). */
const plantingAdvice: Record<WeatherLevel, { key: string; tone: 'green' | 'orange' | 'red' }> = {
  Clear: { key: 'weather.planting.good', tone: 'green' },
  Caution: { key: 'weather.planting.care', tone: 'orange' },
  Storm: { key: 'weather.planting.wait', tone: 'red' },
};

const MY_CROPS_SHOWN = 3;

export default function FarmerHomeScreen() {
  const { t } = useTranslation();
  const { language } = useSettings();
  const myCrops = useMyCrops();
  const library = useCropLibrary();
  const [weather, setWeather] = useState<HomeWeather | null>(null);
  const [weatherError, setWeatherError] = useState<string | null>(null);
  const today = todayIso();

  const loadWeather = useCallback(() => {
    getHomeWeather()
      .then((result) => {
        setWeather(result);
        setWeatherError(null);
      })
      .catch((problem) =>
        setWeatherError(
          problem instanceof ApiError && problem.code !== 'network' ? problem.message : t('common.needsInternet'),
        ),
      );
  }, [t]);

  // Fresh weather each time Home is opened (the backend reuses a forecast for 3 hours, so this is cheap).
  useFocusEffect(loadWeather);

  const hour = new Date().getHours();
  const greeting = hour < 12 ? t('home.goodMorning') : hour < 18 ? t('home.goodAfternoon') : t('home.goodEvening');
  const month = new Date().getMonth() + 1;
  const inSeason = library.crops.filter((crop) => crop.planting_season_start === month);
  const advice = weather ? plantingAdvice[weather.planting_level] : null;

  return (
    <Screen>
      <AppText variant="title" accessibilityRole="header">
        {greeting}
      </AppText>
      {/* Calendar and Alerts side by side, the same size, under the greeting. */}
      <View style={styles.headerButtons}>
        <Pressable
          accessibilityRole="button"
          onPress={() => router.push('/farmer/home/calendar')}
          style={styles.alertsButton}>
          <AppText numberOfLines={1} style={{ color: colors.primary, fontWeight: '700' }}>
            {t('nav.calendar')}
          </AppText>
        </Pressable>
        <Pressable
          accessibilityRole="button"
          onPress={() => router.push('/farmer/home/alerts')}
          style={styles.alertsButton}>
          <AppText numberOfLines={1} style={{ color: colors.primary, fontWeight: '700' }}>
            {t('alerts.title')}
          </AppText>
        </Pressable>
      </View>

      {weather ? (
        <HomeWeatherCard weather={weather} />
      ) : weatherError ? (
        <Card>
          <AppText>{weatherError}</AppText>
          <BigButton variant="secondary" label={t('common.tryAgain')} onPress={loadWeather} />
        </Card>
      ) : (
        <AppText muted>{t('weather.checking')}</AppText>
      )}

      {weather && weather.storm_level !== 'Clear' ? (
        <Pressable
          accessibilityRole="button"
          accessibilityHint={t('home.openMyCrops')}
          onPress={() => router.navigate('/farmer/my-crops')}
          style={[styles.alert, weather.storm_level === 'Storm' ? styles.storm : styles.caution]}>
          <AppText variant="heading">
            {weather.storm_level === 'Storm' && weather.storm_expected
              ? t('weather.stormExpected', { day: weekdayName(weather.storm_expected, t) })
              : t('home.cautionTitle')}
          </AppText>
          <AppText>{weather.storm_level === 'Storm' ? t('home.stormBody') : t('home.cautionBody')}</AppText>
        </Pressable>
      ) : null}

      <SectionTitle
        title={t('nav.myCrops')}
        action={t('home.seeAll')}
        onAction={() => router.navigate('/farmer/my-crops')}
      />
      {myCrops.items.length === 0 ? (
        <Card>
          <AppText muted>{t('home.noCropsYet')}</AppText>
        </Card>
      ) : (
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.sm, padding: 2 }}>
          {myCrops.items.slice(0, MY_CROPS_SHOWN).map((entry) => {
            const name = entry.crop ? cropName(entry.crop, language) : t('myCrops.unknownCrop');
            const daysLeft = daysBetween(today, entry.estimated_harvest_date);
            return (
              <Pressable
                key={entry.entry_id}
                accessibilityRole="button"
                onPress={() => router.navigate('/farmer/my-crops')}
                style={styles.cropTile}>
                <Letter name={name} />
                <AppText style={{ fontWeight: '700' }} numberOfLines={1}>
                  {name}
                </AppText>
                <ProgressBar percent={percentGrown(entry, today)} color={daysLeft <= 3 ? colors.warning : colors.primary} />
                <AppText variant="small" muted>
                  {daysLeft > 0 ? t('home.harvestIn', { count: daysLeft }) : t('myCrops.stage.ready')}
                </AppText>
              </Pressable>
            );
          })}
        </ScrollView>
      )}

      <SectionTitle title={t('home.inSeason')} action={t('home.browse')} onAction={() => router.navigate('/farmer/crops')} />
      {inSeason.length === 0 ? (
        <Card>
          <AppText muted>{t('home.nothingInSeason')}</AppText>
        </Card>
      ) : (
        inSeason.map((crop) => {
          const name = cropName(crop, language);
          return (
            <Pressable
              key={crop.crop_id}
              accessibilityRole="button"
              onPress={() => router.push({ pathname: '/farmer/crops/[id]', params: { id: String(crop.crop_id) } })}
              style={styles.seasonRow}>
              <Letter name={name} />
              {/* The advice tag sits under the name: in Cebuano it is too long to fit beside it. */}
              <View style={{ flex: 1, gap: spacing.xs }}>
                <AppText style={{ fontWeight: '700' }}>{name}</AppText>
                <AppText variant="small" muted>
                  {t('home.seasonStartsNow')}
                </AppText>
                {advice ? <Tag label={t(advice.key)} tone={advice.tone} /> : null}
              </View>
            </Pressable>
          );
        })
      )}
    </Screen>
  );
}

/** First letter of the crop in a green square (no crop photos yet). */
function Letter({ name }: { name: string }) {
  return (
    <View style={styles.letter}>
      <AppText style={{ color: colors.onPrimary, fontWeight: '700' }}>{name.charAt(0).toUpperCase()}</AppText>
    </View>
  );
}

function SectionTitle({ title, action, onAction }: { title: string; action: string; onAction: () => void }) {
  return (
    <View style={styles.sectionTitle}>
      <AppText variant="heading" accessibilityRole="header" style={{ flexShrink: 1 }}>
        {title}
      </AppText>
      <Pressable accessibilityRole="button" onPress={onAction} style={styles.sectionAction}>
        <AppText style={{ color: colors.primary, fontWeight: '700' }}>{action}</AppText>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  alert: { padding: spacing.md, gap: spacing.xs, borderRadius: radii.card, borderWidth: 1 },
  storm: { backgroundColor: colors.dangerSoft, borderColor: colors.error },
  caution: { backgroundColor: colors.warningSoft, borderColor: colors.warning },
  sectionTitle: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: spacing.sm },
  headerButtons: { flexDirection: 'row', gap: spacing.sm },
  alertsButton: {
    flex: 1,
    minHeight: minTouchSize,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: spacing.md,
    borderRadius: radii.chip,
    backgroundColor: colors.surface,
    boxShadow: cardShadow,
  },
  sectionAction: { minHeight: minTouchSize, justifyContent: 'center', paddingLeft: spacing.md },
  cropTile: {
    width: 150,
    padding: spacing.sm + 4,
    gap: spacing.xs,
    borderRadius: radii.card,
    backgroundColor: colors.surface,
    boxShadow: cardShadow,
  },
  seasonRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    padding: spacing.md,
    minHeight: minTouchSize,
    borderRadius: radii.card,
    backgroundColor: colors.surface,
    boxShadow: cardShadow,
  },
  letter: {
    width: 40,
    height: 40,
    borderRadius: radii.input,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
