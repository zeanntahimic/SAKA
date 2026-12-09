/**
 * The weather box on the home screen (wireframe wf_02, Figma draft "02 Home"): the farm location,
 * the temperature now, rain and wind this hour, and the next four days.
 * Each has a word and a picture like the draft ("Partly cloudy", C37), from Open-Meteo's weather code.
 * Pictures are symbols, not emoji (CLAUDE.md section 12); the word is always shown next to them.
 * Words are kept to everyday ones farmers use ("Light rain", not "Drizzle"). After dark (6 PM to 6 AM)
 * "now" says "Clear night" or "Some clouds" with a moon instead of "Sunny".
 */
import { SymbolView, type SymbolViewProps } from 'expo-symbols';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import type { HomeWeather, WeatherDescription } from '@/lib/weatherCheck';

import { AppText } from './AppText';
import { ForecastNote } from './ForecastNote';
import { colors, headerGradient, radii, spacing } from './theme';

type ShownWeather = WeatherDescription | 'clear_night' | 'cloudy_night';

/** Picture for each description: SF Symbol on iPhone, Material Symbol on Android and web. */
const WEATHER_SYMBOLS: Record<ShownWeather, { ios: SymbolViewProps['name']; android: string }> = {
  clear_night: { ios: 'moon.stars.fill', android: 'bedtime' },
  cloudy_night: { ios: 'cloud.moon.fill', android: 'nights_stay' },
  clear: { ios: 'sun.max.fill', android: 'sunny' },
  mostly_clear: { ios: 'sun.max.fill', android: 'sunny' },
  partly_cloudy: { ios: 'cloud.sun.fill', android: 'partly_cloudy_day' },
  cloudy: { ios: 'cloud.fill', android: 'cloud' },
  fog: { ios: 'cloud.fog.fill', android: 'foggy' },
  windy: { ios: 'wind', android: 'air' },
  drizzle: { ios: 'cloud.drizzle.fill', android: 'rainy_light' },
  light_rain: { ios: 'cloud.drizzle.fill', android: 'rainy_light' },
  showers: { ios: 'cloud.sun.rain.fill', android: 'rainy' },
  rain: { ios: 'cloud.rain.fill', android: 'rainy' },
  heavy_rain: { ios: 'cloud.heavyrain.fill', android: 'rainy_heavy' },
  thunderstorm: { ios: 'cloud.bolt.rain.fill', android: 'thunderstorm' },
};

/** The words for "now": night versions of the sunny ones after dark. */
function nowWeather(description: WeatherDescription | null, hour: number): ShownWeather | null {
  const night = hour < 6 || hour >= 18;
  if (!night || !description) return description;
  if (description === 'clear' || description === 'mostly_clear') return 'clear_night';
  if (description === 'partly_cloudy') return 'cloudy_night';
  return description;
}

function WeatherSymbol({ description, size }: { description: ShownWeather | null; size: number }) {
  if (!description) return null;
  const symbol = WEATHER_SYMBOLS[description];
  return (
    <SymbolView
      name={{ ios: symbol.ios, android: symbol.android, web: symbol.android } as SymbolViewProps['name']}
      size={size}
      tintColor={colors.onPrimary}
      accessible={false}
    />
  );
}

export function HomeWeatherCard({ weather }: { weather: HomeWeather }) {
  const { t } = useTranslation();
  const { location, now } = weather;
  const place = [location.city_municipality, location.province].filter(Boolean).join(', ');
  const nowShown = nowWeather(now.description, new Date().getHours());
  const nowWords = nowShown ? t(`weatherDesc.${nowShown}`) : null;

  return (
    <View style={{ gap: spacing.xs }}>
      <View
        style={styles.card}
        accessible
        accessibilityLabel={[nowWords, t('home.weatherSummary', { place, temp: now.temperature, rain: now.rain, wind: now.wind })]
          .filter(Boolean)
          .join('. ')}>
        <AppText variant="small" style={styles.light}>
          {t('home.placeToday', { place })}
        </AppText>
        <View style={styles.nowRow}>
          <AppText style={styles.bigTemp}>{now.temperature !== null ? `${now.temperature}°` : '–'}</AppText>
          <View style={{ flexShrink: 1, gap: 2 }}>
            {nowWords ? (
              <View style={styles.wordsRow}>
                <WeatherSymbol description={nowShown} size={26} />
                <AppText style={[styles.light, { fontWeight: '700' }]}>{nowWords}</AppText>
              </View>
            ) : null}
            <AppText style={styles.light}>{t('home.rainWind', { rain: now.rain ?? 0, wind: now.wind ?? 0 })}</AppText>
          </View>
        </View>
        <View style={styles.days}>
          {weather.days.map((day) => {
            const date = new Date(`${day.date}T00:00:00`);
            return (
              <View key={day.date} style={styles.day}>
                <AppText variant="small" style={styles.light}>
                  {t(`weekdaysMid.${date.getDay()}`)}
                </AppText>
                <WeatherSymbol description={day.description} size={24} />
                <AppText style={[styles.light, { fontWeight: '700' }]}>{`${day.temp_max}°`}</AppText>
                {day.description ? (
                  <AppText variant="small" style={[styles.light, { textAlign: 'center' }]}>
                    {t(`weatherDesc.${day.description}`)}
                  </AppText>
                ) : null}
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
  wordsRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.xs },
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
