/**
 * Under every weather result: when the forecast was made. If Open-Meteo could not be reached,
 * the backend used the last saved forecast, and this says so with its date (CLAUDE.md "Forecasts").
 */
import { useTranslation } from 'react-i18next';

import { formatDateTime } from '@/lib/weatherCheck';

import { AppText } from './AppText';
import { OfflineBanner } from './OfflineBanner';

export function ForecastNote({ forecastDate, outdated }: { forecastDate: string; outdated: boolean }) {
  const { t } = useTranslation();
  const date = formatDateTime(forecastDate, t);
  if (outdated) return <OfflineBanner text={t('weather.lastSavedForecast', { date })} />;
  return (
    <AppText variant="small" muted>
      {t('weather.forecastFrom', { date })}
    </AppText>
  );
}
