/**
 * The weather box on the home screen (wireframe wf_02, Figma draft "02 Home"): the farm location,
 * the temperature now, rain and wind this hour, and the next four days.
 * (The draft also shows words like "Partly cloudy" and weather pictures; SAKA does not save
 * that information yet, so rain and wind are shown as numbers.)
 */
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import type { HomeWeather } from '@/lib/weatherCheck';

import { AppText } from './AppText';
import { ForecastNote } from './ForecastNote';
import { colors, headerGradient, radii, spacing } from './theme';

export function HomeWeatherCard({ weather }: { weather: HomeWeather }) {
  const { t } = useTranslation();
  const { location, now } = weather;
  const place = [location.city_municipality, location.province].filter(Boolean).join(', ');

  return (
    <View style={{ gap: spacing.xs }}>
      <View style={styles.card} accessible accessibilityLabel={t('home.weatherSummary', { place, temp: now.temperature, rain: now.rain, wind: now.wind })}>
        <AppText variant="small" style={styles.light}>
          {t('home.placeToday', { place })}
        </AppText>
        <View style={styles.nowRow}>
          <AppText style={styles.bigTemp}>{now.temperature !== null ? `${now.temperature}°` : '–'}</AppText>
          <AppText style={styles.light}>{t('home.rainWind', { rain: now.rain ?? 0, wind: now.wind ?? 0 })}</AppText>
        </View>
        <View style={styles.days}>
          {weather.days.map((day) => {
            const date = new Date(`${day.date}T00:00:00`);
            return (
              <View key={day.date} style={styles.day}>
                <AppText variant="small" style={styles.light}>
                  {t(`weekdaysMid.${date.getDay()}`)}
                </AppText>
                <AppText style={[styles.light, { fontWeight: '700' }]}>{`${day.temp_max}°`}</AppText>
                <AppText variant="small" style={styles.light}>
                  {t('home.rainMm', { mm: day.rain_total })}
                </AppText>
              </View>
            );
          })}
        </View>
      </View>
      <ForecastNote forecastDate={weather.forecast_date} outdated={weather.outdated} />
    </View>
  );
}

const styles = StyleSheet.create({
  card: { backgroundImage: headerGradient, borderRadius: radii.card, padding: spacing.md, gap: spacing.sm },
  light: { color: colors.onPrimary },
  nowRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, flexWrap: 'wrap' },
  bigTemp: { color: colors.onPrimary, fontSize: 52, lineHeight: 60, fontWeight: '700' },
  days: { flexDirection: 'row', gap: spacing.sm },
  day: {
    flex: 1,
    alignItems: 'center',
    paddingVertical: spacing.sm,
    borderRadius: radii.input,
    backgroundColor: 'rgba(255,255,255,0.14)',
    gap: 2,
  },
});
